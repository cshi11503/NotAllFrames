#!/usr/bin/env python3
"""Inspect remote ZIP central-directory metadata via verified HTTP byte ranges.

No archive or member data is saved. A response body is read only after its
status and Content-Range have been checked against the requested metadata span.
"""

from __future__ import annotations

import json
import re
import struct
import sys
from typing import Any

import requests

TARGETS = {"video_7186.mp4", "video_7958.mp4", "video_3569.mp4", "video_10431.mp4"}
MAX_CENTRAL_DIRECTORY = 64 * 1024 * 1024
URLS = {
    "sample": "https://storage.googleapis.com/dm-perception-test/zip_data/sample_videos.zip",
    "validation": "https://storage.googleapis.com/dm-perception-test/zip_data/valid_videos.zip",
}


class AuditError(RuntimeError):
    pass


def checked_range(session: requests.Session, url: str, start: int | None, end: int | None,
                  suffix: int | None = None, if_match: str | None = None) -> tuple[bytes, dict[str, Any]]:
    if suffix is not None:
        requested = f"bytes=-{suffix}"
    else:
        requested = f"bytes={start}-{end}"
    headers = {"Range": requested, "Accept-Encoding": "identity"}
    if if_match:
        headers["If-Match"] = if_match
    response = session.get(
        url,
        headers=headers,
        stream=True,
        allow_redirects=True,
        timeout=(20, 45),
    )
    meta = {
        "requested_range": requested,
        "status": response.status_code,
        "final_url": response.url,
        "content_range": response.headers.get("Content-Range"),
        "content_length": response.headers.get("Content-Length"),
        "accept_ranges": response.headers.get("Accept-Ranges"),
        "etag": response.headers.get("ETag"),
    }
    # Crucial safety gate: on 200 (or any unexpected response), close without
    # consuming even one response-body byte.
    if response.status_code != 206:
        response.close()
        raise AuditError(f"Range was not honored; body not read: {meta}")
    match = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)", meta["content_range"] or "")
    if not match:
        response.close()
        raise AuditError(f"Missing or malformed Content-Range; body not read: {meta}")
    actual_start, actual_end, total = map(int, match.groups())
    if suffix is not None:
        expected_start = max(0, total - suffix)
        expected_end = total - 1
    else:
        expected_start, expected_end = int(start), int(end)
    if (actual_start, actual_end) != (expected_start, expected_end):
        response.close()
        raise AuditError(f"Server returned a different range; body not read: {meta}")
    expected_length = actual_end - actual_start + 1
    if if_match and response.headers.get("ETag") != if_match:
        response.close()
        raise AuditError(f"ETag changed during range request; body not read: {meta}")
    if meta["content_length"] is not None and int(meta["content_length"]) != expected_length:
        response.close()
        raise AuditError(f"Range Content-Length mismatch; body not read: {meta}")
    response.raw.decode_content = False
    payload = response.raw.read(expected_length)
    response.close()
    if len(payload) != expected_length:
        raise AuditError(f"Short ranged metadata response: got {len(payload)}, expected {expected_length}; {meta}")
    meta["bytes_read"] = len(payload)
    meta["total_size"] = total
    return payload, meta


def parse_eocd(data: bytes) -> dict[str, int]:
    if len(data) != 22 or data[:4] != b"PK\x05\x06":
        raise AuditError("The final 22 bytes do not contain a no-comment ZIP EOCD; will not scan backward into member data.")
    (_, disk_no, cd_disk, entries_disk, entries_total, cd_size, cd_offset, comment_len) = struct.unpack(
        "<4s4H2LH", data
    )
    if comment_len != 0:
        raise AuditError("ZIP has an EOCD comment; will not scan backward because that could read member payload bytes.")
    return {
        "disk_number": disk_no,
        "central_directory_disk": cd_disk,
        "entries_on_disk": entries_disk,
        "entries_total": entries_total,
        "central_directory_size_32": cd_size,
        "central_directory_offset_32": cd_offset,
    }


def central_directory_location(session: requests.Session, url: str, tail22: bytes,
                               total_size: int, etag: str | None = None) -> tuple[int, int, list[dict[str, Any]]]:
    eocd = parse_eocd(tail22)
    cd_size = eocd["central_directory_size_32"]
    cd_offset = eocd["central_directory_offset_32"]
    if cd_size == 0xFFFFFFFF or cd_offset == 0xFFFFFFFF or eocd["entries_total"] == 0xFFFF:
        locator_offset = total_size - 22 - 20
        locator, locator_http = checked_range(session, url, locator_offset, locator_offset + 19, if_match=etag)
        if locator[:4] != b"PK\x06\x07":
            raise AuditError("ZIP64 sentinel found but preceding ZIP64 locator is absent.")
        _, zip64_disk, zip64_offset, total_disks = struct.unpack("<4sIQI", locator)
        if total_disks != 1 or zip64_disk != 0:
            raise AuditError("Multi-disk ZIP64 archive is not supported by this metadata-only inspector.")
        zip64_record, zip64_http = checked_range(session, url, zip64_offset, zip64_offset + 55, if_match=etag)
        if zip64_record[:4] != b"PK\x06\x06":
            raise AuditError("ZIP64 end record signature missing.")
        fields = struct.unpack("<4sQ2H2I4Q", zip64_record)
        cd_size, cd_offset = fields[-2], fields[-1]
        if cd_size > MAX_CENTRAL_DIRECTORY:
            raise AuditError(f"Central directory is {cd_size} bytes, above safe metadata cap {MAX_CENTRAL_DIRECTORY}.")
        return cd_offset, cd_size, [locator_http, zip64_http]
    if cd_size > MAX_CENTRAL_DIRECTORY:
        raise AuditError(f"Central directory is {cd_size} bytes, above safe metadata cap {MAX_CENTRAL_DIRECTORY}.")
    return cd_offset, cd_size, []


def parse_zip64_extra(extra: bytes, comp: int, uncomp: int, local_offset: int) -> tuple[int | None, int | None, int | None]:
    cursor = 0
    while cursor + 4 <= len(extra):
        tag, size = struct.unpack_from("<HH", extra, cursor)
        cursor += 4
        field = extra[cursor:cursor + size]
        cursor += size
        if tag != 0x0001:
            continue
        pos = 0
        if uncomp == 0xFFFFFFFF:
            if pos + 8 > len(field): return None, None, None
            uncomp = struct.unpack_from("<Q", field, pos)[0]; pos += 8
        if comp == 0xFFFFFFFF:
            if pos + 8 > len(field): return None, None, None
            comp = struct.unpack_from("<Q", field, pos)[0]; pos += 8
        if local_offset == 0xFFFFFFFF:
            if pos + 8 > len(field): return None, None, None
            local_offset = struct.unpack_from("<Q", field, pos)[0]
        return comp, uncomp, local_offset
    return (None if comp == 0xFFFFFFFF else comp,
            None if uncomp == 0xFFFFFFFF else uncomp,
            None if local_offset == 0xFFFFFFFF else local_offset)


def list_targets(cd: bytes) -> list[dict[str, Any]]:
    result = []
    pos = 0
    while pos < len(cd):
        if pos + 46 > len(cd) or cd[pos:pos + 4] != b"PK\x01\x02":
            raise AuditError(f"Invalid central-directory record at offset {pos}.")
        values = struct.unpack_from("<4s6H3I5H2I", cd, pos)
        comp32, uncomp32 = values[8], values[9]
        name_len, extra_len, comment_len = values[10], values[11], values[12]
        local32 = values[16]
        start = pos + 46
        name_bytes = cd[start:start + name_len]
        extra = cd[start + name_len:start + name_len + extra_len]
        flags = values[3]
        name = name_bytes.decode("utf-8" if flags & 0x0800 else "cp437", errors="replace")
        comp, uncomp, local = parse_zip64_extra(extra, comp32, uncomp32, local32)
        if name.rsplit("/", 1)[-1] in TARGETS:
            result.append({
                "entry_path": name,
                "flags": flags,
                "encrypted": bool(flags & 0x0001),
                "strong_encryption": bool(flags & 0x0040),
                "crc32_hex": f"{values[7]:08x}",
                "compressed_size": comp,
                "uncompressed_size": uncomp,
                "local_header_offset": local,
                "compression_method": values[4],
                "central_name_length": name_len,
                "central_extra_length": extra_len,
            })
        pos = start + name_len + extra_len + comment_len
    return result


def verify_local_headers(session: requests.Session, url: str, etag: str | None,
                         entries: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    reports: list[dict[str, Any]] = []
    all_ranges: list[dict[str, Any]] = []
    for item in entries:
        offset = int(item["local_header_offset"])
        fixed, fixed_http = checked_range(session, url, offset, offset + 29, if_match=etag)
        if len(fixed) != 30 or fixed[:4] != b"PK\x03\x04":
            raise AuditError(f"Invalid local header at {offset} for {item['entry_path']}.")
        vals = struct.unpack("<4s5H3I2H", fixed)
        _, version, flags, method, mtime, mdate, crc, comp32, uncomp32, name_len, extra_len = vals
        variable = b""
        variable_http = None
        if name_len + extra_len:
            variable, variable_http = checked_range(
                session, url, offset + 30, offset + 30 + name_len + extra_len - 1, if_match=etag
            )
        name_bytes = variable[:name_len]
        name = name_bytes.decode("utf-8" if flags & 0x0800 else "cp437", errors="replace")
        extra = variable[name_len:]
        comp, uncomp, _ = parse_zip64_extra(extra, comp32, uncomp32, offset)
        # Data-descriptor entries may defer CRC/sizes, but the method, flags,
        # path, and resolved sizes must still agree with the central record.
        descriptor = bool(flags & 0x0008)
        matches = (
            name == item["entry_path"] and flags == item["flags"] and
            method == item["compression_method"] and
            (descriptor or crc == int(item["crc32_hex"], 16)) and
            (comp == item["compressed_size"] or (descriptor and comp == 0)) and
            (uncomp == item["uncompressed_size"] or (descriptor and uncomp == 0))
        )
        if not matches:
            raise AuditError(f"Local and central-directory metadata disagree for {item['entry_path']}.")
        item.update({
            "local_flags": flags,
            "local_encrypted": bool(flags & (0x0001 | 0x0040 | 0x2000)),
            "local_compression_method": method,
            "local_crc32_hex": f"{crc:08x}",
            "local_name_length": name_len,
            "local_extra_length": extra_len,
            "member_data_offset": offset + 30 + name_len + extra_len,
            "local_header_bytes": len(fixed) + len(variable),
        })
        used = [fixed_http] + ([variable_http] if variable_http else [])
        all_ranges.extend(used)
        reports.append({"entry_path": name, "ranges": used})
    return reports, all_ranges


def inspect(name: str, url: str) -> dict[str, Any]:
    session = requests.Session()
    session.headers["User-Agent"] = "SeeingEnough-metadata-audit/1.0"
    head = session.head(url, allow_redirects=True, timeout=(20, 45))
    head_meta = {
        "status": head.status_code,
        "final_url": head.url,
        "content_length": head.headers.get("Content-Length"),
        "accept_ranges": head.headers.get("Accept-Ranges"),
        "etag": head.headers.get("ETag"),
        "last_modified": head.headers.get("Last-Modified"),
    }
    head.close()
    if head.status_code != 200 or not head_meta["content_length"]:
        raise AuditError(f"Archive HEAD was not a successful size response: {head_meta}")
    etag = head_meta["etag"]
    tail, tail_http = checked_range(session, url, None, None, suffix=22, if_match=etag)
    total = tail_http["total_size"]
    if int(head_meta["content_length"]) != total:
        raise AuditError("HEAD and Content-Range object sizes disagree.")
    cd_offset, cd_size, more_http = central_directory_location(session, url, tail, total, etag)
    if cd_offset + cd_size > total - 22:
        raise AuditError("Central-directory range overlaps the EOCD or exceeds archive length.")
    cd, cd_http = checked_range(session, url, cd_offset, cd_offset + cd_size - 1, if_match=etag)
    hits = list_targets(cd)
    if len(hits) != len(TARGETS) or {x["entry_path"].rsplit("/", 1)[-1] for x in hits} != TARGETS:
        raise AuditError("Expected exactly one central-directory entry for each frozen target.")
    local_reports, local_ranges = verify_local_headers(session, url, etag, hits)
    if any(x["encrypted"] or x["strong_encryption"] or x["flags"] & 0x2000 or x["local_encrypted"] for x in hits):
        raise AuditError("A target entry is encrypted; abort before member payload acquisition.")
    if any(x["compression_method"] != 12 for x in hits):
        raise AuditError("Unexpected ZIP compression method; abort before member payload acquisition.")
    metadata_ranges = [tail_http, *more_http, cd_http, *local_ranges]
    return {
        "archive": name,
        "head": head_meta,
        "http_ranges": metadata_ranges,
        "local_headers": local_reports,
        "eocd": parse_eocd(tail),
        "central_directory_offset": cd_offset,
        "central_directory_size": cd_size,
        "central_directory_entries_examined": parse_eocd(tail)["entries_total"],
        "target_entries": hits,
        "targets_missing": sorted(TARGETS - {x["entry_path"].rsplit("/", 1)[-1] for x in hits}),
        "video_payload_bytes_read": 0,
        "metadata_bytes_read": sum(x["bytes_read"] for x in metadata_ranges),
        "payload_bytes_expected": sum(int(x["compressed_size"]) for x in hits),
        "hard_response_body_limit_bytes": sum(int(x["compressed_size"]) for x in hits) + sum(x["bytes_read"] for x in metadata_ranges),
    }


def main() -> int:
    output = {}
    # Acquisition preflight is restricted to the official validation archive;
    # the sample ZIP was inspected in the prior metadata-only feasibility audit.
    for name, url in {"validation": URLS["validation"]}.items():
        try:
            output[name] = inspect(name, url)
        except Exception as exc:  # preserve per-archive result and continue safely
            output[name] = {"status": "ABORTED", "error": str(exc), "video_payload_bytes_read": 0}
    print(json.dumps(output, indent=2))
    return 0 if all(v.get("status") != "ABORTED" for v in output.values()) else 2


if __name__ == "__main__":
    raise SystemExit(main())
