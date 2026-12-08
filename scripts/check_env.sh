#!/usr/bin/env bash
set -uo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

echo "=== gpu ==="
nvidia-smi --query-gpu=name,memory.total,memory.used,driver_version --format=csv,noheader 2>&1 | head -3

echo "=== python packages ==="
.venv/bin/python - <<'PY'
import importlib.util

for name in ("torch", "transformers", "accelerate", "bitsandbytes", "datasets", "peft", "huggingface_hub"):
    if importlib.util.find_spec(name) is None:
        print(f"{name}: MISSING")
        continue
    mod = __import__(name)
    print(f"{name}: {getattr(mod, '__version__', 'unknown')}")

try:
    import torch

    print("cuda available:", torch.cuda.is_available())
    if torch.cuda.is_available():
        print("device:", torch.cuda.get_device_name(0))
        print("capability:", torch.cuda.get_device_capability(0))
        print("vram:", round(torch.cuda.get_device_properties(0).total_memory / 1024**3, 1), "GiB")
except Exception as exc:  # noqa: BLE001
    print("torch check failed:", exc)
PY

echo "=== hf cache ==="
ls -1 "$HOME/.cache/huggingface/hub" 2>/dev/null | head -20 || echo "(empty or absent)"

echo "=== disk ==="
df -h "$HOME" | tail -1
