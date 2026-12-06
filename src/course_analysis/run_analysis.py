"""CLI for offline metric/report generation; it never invokes a model."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from .diagnostics import build_diagnostics
from .metrics import compute_independent_metrics, compute_sequential_metrics
from .reporting import write_analysis_outputs


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def read_jsonl(path: Path) -> list[dict]:
    rows = []
    with path.open(encoding="utf-8") as f:
        for line_no, line in enumerate(f, 1):
            if not line.strip():
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError(f"Malformed JSONL at {path}:{line_no}") from exc
    return rows


def split_analysis_join(rows: list[dict]) -> tuple[list[dict], list[dict]]:
    """Split runner's private analysis join in memory; never send GT back to adapter."""
    manifest, predictions = [], []
    for row in rows:
        manifest.append({
            "sample_id": row.get("sample_id", ""),
            "pair_id": row["pair_id"],
            "video_id": row["video_id"],
            "condition": row["condition"],
            "ground_truth_answer": row["ground_truth_answer"],
            "answerability": row["answerability"],
            "frame_count": row.get("frame_count", row.get("input_frame_count")),
            "frame_paths": row.get("frame_paths", ""),
            "question": row.get("question", ""),
            "is_mock": row.get("mock_only", False),
        })
        observed = row.get("observed_evidence", [])
        missing = row.get("missing_evidence", [])
        predictions.append({
            "pair_id": row["pair_id"], "video_id": row["video_id"], "condition": row["condition"],
            "request_id": row.get("request_id", ""),
            "answer": row.get("answer", "invalid_response"),
            "confidence": row.get("confidence"),
            "raw_output": row.get("raw_output", ""),
            "observed_evidence": observed if isinstance(observed, str) else json.dumps(observed, ensure_ascii=False),
            "missing_evidence": missing if isinstance(missing, str) else json.dumps(missing, ensure_ascii=False),
            "requested_observation": row.get("requested_observation"),
            "explanation": row.get("explanation"),
            "response_valid": row.get("response_valid", row.get("valid", True)),
            "mock_only": row.get("mock_only", False),
            "session_id": row.get("session_id"),
            "turn_index": row.get("turn_index"),
        })
    return manifest, predictions


def attach_frame_manifest(manifest: list[dict], frame_manifest_path: Path) -> None:
    """Attach expected frame counts and visual paths from the private join manifest."""
    frame_rows = read_csv(frame_manifest_path)
    by_sample: dict[str, list[dict]] = {}
    for row in frame_rows:
        by_sample.setdefault(str(row["sample_id"]), []).append(row)
    for case in manifest:
        sample_id = str(case.get("sample_id", ""))
        if sample_id not in by_sample:
            raise ValueError(f"Frame manifest has no rows for sample_id {sample_id!r}")
        rows = by_sample[sample_id]
        case["frame_count"] = len(rows)
        data_root = frame_manifest_path.parent.parent
        resolved = []
        for row in rows:
            rel = Path(row["input_frame"])
            resolved.append(str(rel if rel.is_absolute() else (data_root / rel).resolve()))
        case["frame_paths"] = resolved


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def analyze(manifest_path: Path | None, predictions_path: Path, output_dir: Path,
            mock: bool = False, sequential_path: Path | None = None,
            frame_manifest_path: Path | None = None) -> dict:
    if mock and "mock_only" not in output_dir.parts:
        raise ValueError("Mock results must be written under a directory containing 'mock_only'.")
    if predictions_path.suffix.lower() == ".jsonl" and manifest_path is None:
        joined = read_jsonl(predictions_path)
        manifest, predictions = split_analysis_join(joined)
    else:
        if manifest_path is None:
            raise ValueError("A separate manifest CSV is required unless predictions are joined JSONL")
        manifest, predictions = read_csv(manifest_path), read_csv(predictions_path)
        if predictions_path.suffix.lower() == ".jsonl":
            predictions = read_jsonl(predictions_path)
    if frame_manifest_path:
        attach_frame_manifest(manifest, frame_manifest_path)
    has_mock_rows = any(str(r.get("is_mock", "")).strip().lower() in {"true", "1", "yes"}
                        for r in manifest) or any(str(r.get("mock_only", "")).strip().lower() in {"true", "1", "yes"}
                                                  for r in predictions)
    if has_mock_rows and not mock:
        raise ValueError("Mock-marked input detected; pass --mock so every output receives the mock watermark.")
    metrics = compute_independent_metrics(manifest, predictions)
    diagnostics = build_diagnostics(manifest, predictions, mode="independent")
    sequential_metrics = None
    sequential_diagnostics = None
    if sequential_path:
        if sequential_path.suffix.lower() == ".jsonl":
            joined_seq = read_jsonl(sequential_path)
            seq_manifest, sequential = split_analysis_join(joined_seq)
            seq_manifest = [r for r in seq_manifest if r["condition"] in {"E1", "E2"}]
            sequential = [r for r in sequential if r["condition"] in {"E1", "E2"}]
        else:
            sequential = read_csv(sequential_path)
            seq_manifest = [r for r in manifest if r["condition"] in {"E1", "E2"}]
        sequential_metrics = compute_sequential_metrics(seq_manifest, sequential)
        sequential_diagnostics = build_diagnostics(seq_manifest, sequential, mode="sequential")
    summary = write_analysis_outputs(manifest, diagnostics, metrics, output_dir, mock,
                                     sequential_metrics, sequential_diagnostics)
    metadata = {
        "data_status": "SYNTHETIC MOCK — NOT EMPIRICAL" if mock else "empirical",
        "mock_only": bool(mock),
        "manifest_sha256": sha256(manifest_path) if manifest_path else None,
        "predictions_sha256": sha256(predictions_path),
        "sequential_sha256": sha256(sequential_path) if sequential_path else None,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "model_invocations": 0,
        "summary": summary,
    }
    (output_dir / "run_metadata.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Compute pair-level metrics and diagnostics. No model calls.")
    parser.add_argument("--manifest", type=Path, help="Expected-cases CSV; omit when predictions is joined JSONL")
    parser.add_argument("--predictions", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--sequential", type=Path, help="Optional matched E1→E2 sequential prediction CSV")
    parser.add_argument("--frame-manifest", type=Path,
                        help="Optional private per-frame manifest; used only to verify budgets and make local qualitative cards")
    parser.add_argument("--mock", action="store_true", help="Watermark all outputs as synthetic mock, not empirical")
    args = parser.parse_args()
    result = analyze(args.manifest, args.predictions, args.out, args.mock, args.sequential, args.frame_manifest)
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
