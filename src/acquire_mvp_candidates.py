#!/usr/bin/env python3
"""Fetch only four preverified MVP source members using guarded HTTP ranges.

No ZIP archive is downloaded or reconstructed. A payload response body is not
read unless status, Content-Range, Content-Length, URL, and ETag all match.
There are no retry loops. Verified originals are written unchanged and read-only.
"""
from __future__ import annotations

import bz2
import csv
import hashlib
import json
import os
import struct
import zlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests

URL = "https://storage.googleapis.com/dm-perception-test/zip_data/valid_videos.zip"
ETAG = '"-CO3u6PLynf8CEAE="'
ARCHIVE_SIZE = 75_375_143_328
PREFLIGHT_METADATA_BYTES = 465_299
PAYLOAD_HARD_CAP = 69_345_803
TRANSACTION_HARD_CAP = PREFLIGHT_METADATA_BYTES + PAYLOAD_HARD_CAP
RAW_DIR = Path("data/raw_videos")
KEY_PATH = Path("data/annotations/private/video_key.csv")
AUDIT_PATH = Path("data/annotations/private/acquisition_audit.json")

ENTRIES: dict[str, dict[str, Any]] = {
    "video_7186.mp4": {
        "entry_path": "videos/video_7186.mp4", "compressed_size": 22_720_865,
        "uncompressed_size": 22_645_772, "member_data_offset": 45_654_352_300,
        "local_header_offset": 45_654_352_249, "method": 12, "flags": 0,
        "crc32": "f9f2a90e", "opaque_name": "v_a17d93.mp4", "pair": "MVP-PT-A",
    },
    "video_7958.mp4": {
        "entry_path": "videos/video_7958.mp4", "compressed_size": 35_407_845,
        "uncompressed_size": 35_273_201, "member_data_offset": 46_090_663_429,
        "local_header_offset": 46_090_663_378, "method": 12, "flags": 0,
        "crc32": "3185ffbb", "opaque_name": "v_6c204b.mp4", "pair": "MVP-PT-A",
    },
    "video_3569.mp4": {
        "entry_path": "videos/video_3569.mp4", "compressed_size": 5_763_813,
        "uncompressed_size": 5_764_841, "member_data_offset": 45_909_083_871,
        "local_header_offset": 45_909_083_820, "method": 12, "flags": 0,
        "crc32": "f2cbfb17", "opaque_name": "v_f0281c.mp4", "pair": "MVP-PT-B",
    },
    "video_10431.mp4": {
        "entry_path": "videos/video_10431.mp4", "compressed_size": 5_453_280,
        "uncompressed_size": 5_456_495, "member_data_offset": 45_990_574_466,
        "local_header_offset": 45_990_574_414, "method": 12, "flags": 0,
        "crc32": "cea82eef", "opaque_name": "v_95b6d2.mp4", "pair": "MVP-PT-B",
    },
}

assert sum(int(x["compressed_size"]) for x in ENTRIES.values()) == PAYLOAD_HARD_CAP


class AbortAcquisition(RuntimeError):
    pass


def write_audit(audit: dict[str, Any]) -> None:
    AUDIT_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = AUDIT_PATH.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(audit, indent=2) + "\n", encoding="utf-8")
    tmp.replace(AUDIT_PATH)


def read_checked_range(session: requests.Session, start: int, length: int,
                       audit: dict[str, Any], item: str) -> bytes:
    end = start + length - 1
    response = session.get(
        URL,
        headers={
            "Range": f"bytes={start}-{end}",
            "If-Match": ETAG,
            "Accept-Encoding": "identity",
        },
        stream=True,
        allow_redirects=True,
        timeout=(20, 90),
    )
    record = {
        "item": item,
        "requested_range": f"bytes={start}-{end}",
        "status": response.status_code,
        "final_url": response.url,
        "content_range": response.headers.get("Content-Range"),
        "content_length": response.headers.get("Content-Length"),
        "etag": response.headers.get("ETag"),
        "bytes_read": 0,
    }
    audit["requests"].append(record)
    range_ok = record["content_range"] == f"bytes {start}-{end}/{ARCHIVE_SIZE}"
    if (response.status_code != 206 or not range_ok or
            record["content_length"] != str(length) or record["etag"] != ETAG or
            response.url != URL):
        response.close()
        write_audit(audit)
        raise AbortAcquisition(f"Unexpected range response; body not read: {record}")
    if audit["payload_bytes_read"] + length > PAYLOAD_HARD_CAP:
        response.close()
        write_audit(audit)
        raise AbortAcquisition("Payload hard cap would be exceeded; body not read.")
    response.raw.decode_content = False
    chunks = bytearray()
    while len(chunks) < length:
        part = response.raw.read(min(1024 * 1024, length - len(chunks)))
        if not part:
            break
        chunks.extend(part)
    response.close()
    record["bytes_read"] = len(chunks)
    if item.startswith("payload:"):
        audit["payload_bytes_read"] += len(chunks)
    if len(chunks) != length:
        write_audit(audit)
        raise AbortAcquisition(f"Short range body for {item}: {len(chunks)} of {length} bytes; no retry.")
    if audit["preflight_metadata_bytes"] + audit["payload_bytes_read"] > TRANSACTION_HARD_CAP:
        write_audit(audit)
        raise AbortAcquisition("Combined transaction body-byte hard cap exceeded.")
    write_audit(audit)
    return bytes(chunks)


def main() -> None:
    audit: dict[str, Any] = {
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "source_url": URL,
        "archive_etag": ETAG,
        "archive_size_bytes": ARCHIVE_SIZE,
        "preflight_metadata_bytes": PREFLIGHT_METADATA_BYTES,
        "payload_hard_cap_bytes": PAYLOAD_HARD_CAP,
        "transaction_hard_cap_bytes": TRANSACTION_HARD_CAP,
        "payload_bytes_read": 0,
        "requests": [],
        "entries": {},
        "status": "in_progress",
        "model_inference": False,
    }
    try:
        head = requests.head(URL, allow_redirects=True, timeout=(20, 45))
        audit["head"] = {
            "status": head.status_code,
            "final_url": head.url,
            "content_length": head.headers.get("Content-Length"),
            "accept_ranges": head.headers.get("Accept-Ranges"),
            "etag": head.headers.get("ETag"),
        }
        head.close()
        if (audit["head"]["status"] != 200 or audit["head"]["final_url"] != URL or
                audit["head"]["content_length"] != str(ARCHIVE_SIZE) or
                audit["head"]["accept_ranges"] != "bytes" or audit["head"]["etag"] != ETAG):
            raise AbortAcquisition(f"Archive identity/header mismatch; no payload requested: {audit['head']}")

        if any((RAW_DIR / x["opaque_name"]).exists() for x in ENTRIES.values()):
            raise AbortAcquisition("A target output path already exists; refusing to overwrite.")
        if not RAW_DIR.is_dir():
            raise AbortAcquisition(f"Expected existing raw-video directory: {RAW_DIR}")

        session = requests.Session()
        session.headers["User-Agent"] = "SeeingEnough-four-clip-acquisition/1.0"
        decoded: dict[str, bytes] = {}
        for filename, item in ENTRIES.items():
            comp = read_checked_range(
                session, int(item["member_data_offset"]), int(item["compressed_size"]), audit,
                f"payload:{item['entry_path']}"
            )
            if item["method"] != 12 or item["flags"] != 0:
                raise AbortAcquisition(f"Unexpected method/encryption flags for {item['entry_path']}.")
            original = bz2.decompress(comp)
            if len(original) != item["uncompressed_size"]:
                raise AbortAcquisition(f"Uncompressed size mismatch for {item['entry_path']}.")
            crc = zlib.crc32(original) & 0xFFFFFFFF
            actual_crc = f"{crc:08x}"
            if actual_crc != item["crc32"]:
                raise AbortAcquisition(f"ZIP CRC32 mismatch for {item['entry_path']}: {actual_crc}.")
            sha = hashlib.sha256(original).hexdigest()
            decoded[filename] = original
            audit["entries"][filename] = {
                "archive_entry_path": item["entry_path"],
                "compressed_bytes_received": len(comp),
                "uncompressed_bytes": len(original),
                "zip_method": item["method"],
                "encryption_flags": item["flags"],
                "expected_crc32": item["crc32"],
                "actual_crc32": actual_crc,
                "crc32_valid": True,
                "sha256": sha,
                "opaque_output": item["opaque_name"],
            }

        # Write only after all four payload ranges decompress and verify.
        for filename, item in ENTRIES.items():
            destination = RAW_DIR / item["opaque_name"]
            with destination.open("xb") as out:
                out.write(decoded[filename])
                out.flush()
                os.fsync(out.fileno())
            destination.chmod(0o444)
        KEY_PATH.parent.mkdir(parents=True, exist_ok=True)
        with KEY_PATH.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=[
                "opaque_video_id", "project_pair_id", "history_description",
                "ground_truth_answer", "recording_order", "original_filename"
            ])
            writer.writeheader()
            for filename, item in ENTRIES.items():
                writer.writerow({
                    "opaque_video_id": item["opaque_name"],
                    "project_pair_id": item["pair"],
                    "history_description": "",
                    "ground_truth_answer": "",
                    "recording_order": "",
                    "original_filename": item["entry_path"],
                })
        audit["status"] = "complete"
        audit["finished_utc"] = datetime.now(timezone.utc).isoformat()
        audit["source_attribution"] = "Perception Test dataset, Patraucean et al. (2023), CC BY 4.0; source files from the official Google DeepMind archive."
        audit["combined_response_body_bytes"] = audit["preflight_metadata_bytes"] + audit["payload_bytes_read"]
        write_audit(audit)
        print(json.dumps(audit, indent=2))
    except Exception as exc:
        audit["status"] = "aborted"
        audit["error"] = str(exc)
        audit["finished_utc"] = datetime.now(timezone.utc).isoformat()
        audit["combined_response_body_bytes"] = audit["preflight_metadata_bytes"] + audit["payload_bytes_read"]
        write_audit(audit)
        raise


if __name__ == "__main__":
    main()
