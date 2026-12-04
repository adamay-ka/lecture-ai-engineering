#!/bin/sh
# 起動: ./run.sh  → ブラウザで http://127.0.0.1:8765/ を開く
cd "$(dirname "$0")" && exec python3 -m app "$@"
