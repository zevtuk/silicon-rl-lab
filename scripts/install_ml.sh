#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

UV="${UV:-$HOME/.local/bin/uv}"
PY="$ROOT/.venv/bin/python"

# Driver 560.94 exposes CUDA 12.6. The cu124 torch build works; the latest
# PyPI torch is a CUDA 13 build and fails to initialize on this driver.
"$UV" pip install --python "$PY" \
  torch==2.5.1 \
  transformers==4.46.3 \
  tokenizers==0.20.3 \
  huggingface-hub==0.26.2 \
  accelerate==1.1.1 \
  numpy==1.26.4 \
  safetensors==0.4.5

"$PY" - <<'PY'
import torch
import transformers
import accelerate
import numpy

print("torch", torch.__version__)
print("transformers", transformers.__version__)
print("accelerate", accelerate.__version__)
print("numpy", numpy.__version__)
print("cuda available:", torch.cuda.is_available())
if torch.cuda.is_available():
    print("device:", torch.cuda.get_device_name(0))
    print("capability:", torch.cuda.get_device_capability(0))
PY
