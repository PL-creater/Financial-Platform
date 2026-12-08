#!/usr/bin/env bash
set -euo pipefail

echo "[start] python: $(python --version 2>&1)"
echo "[start] port: ${PORT:-8501}"
echo "[start] cwd: $(pwd)"
echo "[start] files: $(ls -1 | tr '\n' ' ')"

python - <<'PY'
import sys
print("[start] python", sys.version.replace("\n", " "))
for name in ("streamlit", "pandas", "numpy", "plotly"):
    try:
        mod = __import__(name)
        print(f"[start] {name} {getattr(mod, '__version__', '?')}")
    except Exception as exc:  # noqa: BLE001
        print(f"[start] {name} IMPORT FAILED: {exc}")
PY

exec python -m streamlit run app.py \
  --server.port "${PORT:-8501}" \
  --server.address 0.0.0.0 \
  --server.headless true
