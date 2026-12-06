"""Combine authorized per-pair private manifests for a bounded pilot run."""
from __future__ import annotations

import argparse
import csv
from pathlib import Path


def assemble(root: Path, output: Path | None = None, max_pairs: int = 5) -> Path:
    root = root.expanduser().resolve()
    output = (output or root / "private/aggregate_input_manifest.csv").expanduser().resolve()
    if output == root or root not in output.parents:
        raise ValueError("Aggregate manifest output must be inside the synthetic data root")
    manifests = sorted(root.rglob("private/input_manifest.csv"))
    rows, seen_pairs, seen_samples = [], set(), set()
    for manifest in manifests:
        pair_root = manifest.parent.parent
        try:
            rel_pair_root = pair_root.relative_to(root)
        except ValueError:
            continue
        with manifest.open(newline="", encoding="utf-8") as f:
            pair_rows = list(csv.DictReader(f))
        if not pair_rows:
            continue
        pair_ids = {r.get("pair_id") for r in pair_rows}
        if len(pair_ids) != 1 or None in pair_ids:
            raise ValueError(f"Manifest {manifest} contains multiple or missing pair IDs")
        pair_id = next(iter(pair_ids))
        if pair_id in seen_pairs:
            raise ValueError(f"Duplicate pair_id across manifests: {pair_id}")
        seen_pairs.add(pair_id)
        for row in pair_rows:
            sample_id = row.get("sample_id")
            if not sample_id or sample_id in seen_samples:
                raise ValueError(f"Missing or duplicate sample_id {sample_id!r}")
            seen_samples.add(sample_id)
            frame = Path(row["input_frame"])
            if frame.is_absolute() or ".." in frame.parts:
                raise ValueError(f"Unsafe model-visible path in private manifest: {frame}")
            row["input_frame"] = (rel_pair_root / frame).as_posix()
            rows.append(row)
    if not rows:
        raise ValueError(f"No per-pair private manifests found under {root}")
    if len(seen_pairs) > max_pairs:
        raise ValueError(f"Found {len(seen_pairs)} pairs, exceeding the configured cap of {max_pairs}")
    fields = list(dict.fromkeys(k for row in rows for k in row))
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="raise")
        writer.writeheader()
        writer.writerows(rows)
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--max-pairs", type=int, default=5)
    args = parser.parse_args()
    output = assemble(args.root, args.output, args.max_pairs)
    print(f"aggregate_manifest={output}")


if __name__ == "__main__":
    main()
