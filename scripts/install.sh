#!/usr/bin/env bash
# whatsapp-mcp installer: builds the Go bridge and installs the Python server.
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$(pwd)"

echo "==> Checking requirements"
command -v go >/dev/null || { echo "ERROR: Go >= 1.23 is required (https://go.dev/dl/)"; exit 1; }
command -v python3 >/dev/null || { echo "ERROR: Python >= 3.11 is required"; exit 1; }

echo "==> Building the WhatsApp bridge (Go)"
cd "$ROOT/whatsapp-bridge"
GOFLAGS=-mod=mod go build -o whatsapp-bridge .
echo "    OK: whatsapp-bridge/whatsapp-bridge"

echo "==> Installing the MCP server (Python)"
cd "$ROOT/whatsapp-mcp-server"
if command -v uv >/dev/null; then
  uv sync || uv pip install --system httpx "mcp[cli]>=1.6.0" requests
else
  python3 -m venv .venv
  ./.venv/bin/pip install --upgrade pip
  ./.venv/bin/pip install httpx "mcp[cli]>=1.6.0" requests
fi
python3 -m py_compile main.py extra.py whatsapp.py audio.py
echo "    OK: MCP server ready"

cat <<'NEXT'

==> Done. Next steps:
  1) Pair your number:   ./scripts/start-bridge.sh   (first run prints a pairing code)
  2) Keep the bridge running, then register the MCP server with your agent
     using one of the configs in examples/ (or paste prompts/INSTALL_PROMPT.md
     into your AI agent and let it do everything).
NEXT
