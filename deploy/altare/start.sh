#!/usr/bin/env bash
set -euo pipefail

APP_DIR="/root/ChatPDF"
ENV_FILE="/root/chatpdf.env"
LOG_DIR="/root/chatpdf-data/logs"

mkdir -p "$LOG_DIR" /root/chatpdf-data

if pgrep -f "[s]treamlit run app.py" >/dev/null; then
  echo "chatpdf-already-running"
  exit 0
fi

if [[ ! -f "$ENV_FILE" ]]; then
  echo "missing $ENV_FILE" >&2
  exit 1
fi

set -a
# shellcheck disable=SC1090
. "$ENV_FILE"
set +a

: "${DEEPSEEK_API_KEY:?DEEPSEEK_API_KEY is not set in /root/chatpdf.env}"
: "${CHATPDF_DEMO_PASSWORD:?CHATPDF_DEMO_PASSWORD is not set in /root/chatpdf.env}"
PORT="${CHATPDF_PORT:-8501}"

cd "$APP_DIR"
nohup .venv/bin/streamlit run app.py \
  --server.address 0.0.0.0 \
  --server.port "$PORT" \
  --server.headless true \
  --browser.gatherUsageStats false \
  >>"$LOG_DIR/chatpdf.log" 2>&1 &

echo "chatpdf-started pid=$! port=$PORT"
