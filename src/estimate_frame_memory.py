"""Estimate decoded-frame staging only; does not load models or allocate GPUs."""
from __future__ import annotations

import argparse
import json


def estimate(width: int, height: int, max_side: int, budgets: list[int]) -> dict[str, object]:
    if min(width, height, max_side) <= 0:
        raise ValueError("dimensions and max_side must be positive")
    scale = min(1.0, max_side / max(width, height))
    out_w, out_h = max(1, round(width * scale)), max(1, round(height * scale))
    rgb8_per_frame = out_w * out_h * 3
    bf16_per_frame = out_w * out_h * 3 * 2
    return {
        "resized_width": out_w,
        "resized_height": out_h,
        "max_side": max_side,
        "excludes_model_weights_and_activations": True,
        "budgets": {
            str(n): {
                "rgb_uint8_mib": round(n * rgb8_per_frame / (1024 ** 2), 3),
                "bf16_tensor_mib": round(n * bf16_per_frame / (1024 ** 2), 3),
            }
            for n in budgets
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--width", type=int, required=True)
    parser.add_argument("--height", type=int, required=True)
    parser.add_argument("--max-side", type=int, default=448)
    parser.add_argument("--budgets", type=int, nargs="+", default=[8, 16, 32, 64])
    args = parser.parse_args()
    print(json.dumps(estimate(args.width, args.height, args.max_side, args.budgets), indent=2))


if __name__ == "__main__":
    main()
