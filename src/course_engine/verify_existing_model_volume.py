"""Read-only CPU preflight for the already-cached pinned Qwen checkpoint."""
import json
from pathlib import Path

import modal

app = modal.App("seeing-enough-qwen-cache-readonly-preflight")
volume = modal.Volume.from_name("seeing-enough-qwen-cache", version=2)


@app.function(
    image=modal.Image.debian_slim(python_version="3.11"),
    cpu=1,
    memory=2048,
    timeout=60,
    retries=0,
    volumes={"/models": volume},
)
def inspect_checkpoint() -> str:
    expected_model = "Qwen/Qwen2.5-VL-7B-Instruct"
    expected_revision = "cc594898137f460bfe9f0759e9844b3ce807cfb5"
    target = Path("/models/Qwen2.5-VL-7B-Instruct")
    marker = target / ".seeing_enough_revision"
    audit_file = target / ".seeing_enough_checkpoint_audit.json"
    if not marker.is_file() or marker.read_text().strip() != expected_revision:
        raise RuntimeError("Cached checkpoint revision marker is absent or mismatched")
    if not audit_file.is_file():
        raise RuntimeError("Cached checkpoint audit is absent")
    audit = json.loads(audit_file.read_text())
    if audit.get("model_id") != expected_model or audit.get("revision") != expected_revision:
        raise RuntimeError("Cached checkpoint metadata is not the frozen revision")
    missing = [name for name in audit.get("weight_shards", [])
               if not (target / name).is_file()]
    if not audit.get("weight_shards") or missing:
        raise RuntimeError(f"Cached model shards are missing: {missing}")
    return json.dumps({
        "status": "PASS",
        "model_id": expected_model,
        "revision": expected_revision,
        "weight_shard_count": len(audit["weight_shards"]),
        "weight_bytes": audit.get("weight_bytes"),
        "all_shards_present": True,
        "local_files_only": True,
        "weights_downloaded_by_preflight": False,
    })


@app.local_entrypoint()
def main() -> None:
    print(inspect_checkpoint.remote())
