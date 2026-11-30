# Universal install prompt — for ANY AI agent

Copy everything inside the box below and paste it into your AI agent
(Claude, ChatGPT, Cursor, Copilot, Gemini, or any agent with shell access).
It will install, pair and verify the WhatsApp MCP for you.

---

```
You are installing the "whatsapp-mcp" project for me: a self-hosted
WhatsApp MCP server with 120 tools (messages, groups, communities,
channels, polls, labels, app-state organisation), built on whatsmeow.
Work step by step. After each step, verify before continuing. If a step
fails, read docs/TROUBLESHOOTING.md in the repo before improvising.

STEP 1 — Get the code
  git clone https://github.com/YOUR-USERNAME/whatsapp-mcp.git
  cd whatsapp-mcp
  (If I gave you a local path or zip instead, use that.)

STEP 2 — Check requirements and tell me what is missing
  go version        # need >= 1.23
  python3 --version # need >= 3.11
  uv --version      # recommended; if absent, install uv or use pip

STEP 3 — Install
  Run: ./scripts/install.sh
  It builds the Go bridge (whatsapp-bridge/) and installs the Python MCP
  server (whatsapp-mcp-server/) into a virtualenv.
  Success = the bridge binary exists and the Python files compile.

STEP 4 — Pair my WhatsApp number (I do part of this)
  Run: ./scripts/start-bridge.sh
  The bridge prints a pairing code on first run. SHOW ME THE CODE and
  wait while I enter it on my phone:
  WhatsApp → Settings → Linked devices → Link a device →
  "Link with phone number instead" → enter the code.
  Success = the bridge log says it is logged in with my number.
  Then stop the bridge (Ctrl+C). NEVER ask me for my password or any
  code sent by SMS/email — pairing uses only this code.
  SECURITY: the folder whatsapp-bridge/store/ now contains my account
  keys. Never upload, share or commit it. It is git-ignored; keep it so.

STEP 5 — Register the MCP server with yourself
  Configure THIS agent/client to launch the MCP server over stdio:
    command: uv
    args: ["--directory", "<ABSOLUTE PATH>/whatsapp-mcp/whatsapp-mcp-server", "run", "main.py"]
  Ready-made examples are in the repo's examples/ folder
  (Claude Code .mcp.json, Claude Desktop, Cursor). If you are ChatGPT or
  another client without local stdio MCP, follow prompts/CHATGPT.md in
  the repo instead and tell me exactly what you did.
  Restart/reload yourself if your client requires it.

STEP 6 — Start the bridge and verify end-to-end
  Start the bridge in the background: ./scripts/start-bridge.sh
  Then call the MCP tool get_session_status and show me the result.
  Success = it returns my phone number with connected=true, logged_in=true.
  Then call list_chats with a small limit and show me 3 chat names so I
  can confirm you are reading MY WhatsApp.

STEP 7 — Safety defaults (important)
  From now on, in this project:
  - Reading is fine without asking.
  - Before SENDING any message, posting to a channel or status, changing
    a group/channel, blocking anyone, or deleting a chat, show me what
    you are about to do and wait for my explicit approval.
  - Never send messages in bulk. Never touch the store/ folder's contents
    except through the tools.

When everything works, summarise: my number, the tool count (120), where
the bridge is running (port 8080 by default), and how I start/stop it.
```

---

## Variants

- **Second phone number:** repeat the install in a separate copy of the
  repo, set `WHATSAPP_BRIDGE_PORT=8081` for its bridge and
  `WHATSAPP_API_BASE_URL=http://localhost:8081/api` for its server.
- **Headless server / VPS:** the same prompt works; pair once with the
  code, then run the bridge under systemd/tmux. Read `docs/SECURITY.md`
  first — do not expose the bridge port publicly.
