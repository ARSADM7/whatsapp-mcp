# WhatsApp MCP — Self-Hosted, 120 Tools

> Give your AI agent full, self-hosted access to WhatsApp — messages, groups,
> communities, channels, polls, events, labels and app-state organisation —
> through the [Model Context Protocol (MCP)](https://modelcontextprotocol.io).
> No third-party relay, no per-message fees, no "Sent via …" footer.
> Your session never leaves your machine.

[![Tools](https://img.shields.io/badge/MCP_tools-120-blue)](#-tool-reference)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Go](https://img.shields.io/badge/Go-1.26-00ADD8?logo=go&logoColor=white)](#-requirements)
[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](#-requirements)

**Read this in other languages:** [Português](README.pt.md)

---

## ✨ Highlights

- **120 MCP tools** — the most complete open WhatsApp toolset built on
  [whatsmeow](https://github.com/tulir/whatsmeow): chats, media, reactions,
  edits, revokes, polls (create, results **and voting**), group events,
  locations, contact cards, stickers and view-once media.
- **Full group & community admin** — create groups with admin options set at
  creation, manage members and join requests, invite links, communities and
  sub-groups.
- **Channels (newsletters)** — read posts with reaction/forward counts, react,
  mark viewed, mute, publish to your own channel, and **edit your channel's
  name and description** (via a small, documented patch to whatsmeow —
  see [`third_party/whatsmeow/LOCAL-CHANGES.md`](third_party/whatsmeow/LOCAL-CHANGES.md)).
- **App-state organisation** — pin, archive, mute, star, label and
  mark-as-unread, synced with your phone's WhatsApp.
- **Read receipts** — see who read your messages in DMs and groups.
- **100 % self-hosted** — a Go bridge keeps the WhatsApp linked-device session
  on your machine; the Python MCP server talks to it over a local REST API.
- **Agent-friendly install** — paste one prompt (see
  [`prompts/`](prompts/)) into Claude, ChatGPT, Cursor or any coding agent
  and it installs and configures everything for you.

## 🚀 Quick start

### 1. Requirements

| Tool | Version | Check |
|---|---|---|
| Go | ≥ 1.23 | `go version` |
| Python | ≥ 3.11 | `python3 --version` |
| uv (recommended) or pip | latest | `uv --version` |
| A WhatsApp account | on your phone | — |

### 2. Install

```bash
git clone https://github.com/YOUR-USERNAME/whatsapp-mcp.git
cd whatsapp-mcp
./scripts/install.sh
```

The script builds the Go bridge, creates a Python virtualenv and installs
the MCP server dependencies.

### 3. Pair your number

```bash
./scripts/start-bridge.sh
```

On first run the bridge prints a **pairing code** (and a QR in the log).
On your phone: **WhatsApp → Settings → Linked devices → Link a device →
Link with phone number instead** → enter the code.
Wait for `Logged in` in the bridge output, then stop it with `Ctrl+C`.

> The session is stored in `whatsapp-bridge/store/`. **Never share or commit
> this folder** — it contains your account keys. It is in `.gitignore`.

### 4. Run

Terminal 1 — the bridge (keep it running):

```bash
./scripts/start-bridge.sh
```

Terminal 2 — register the MCP server with your agent (stdio). Examples for
Claude Code, Claude Desktop, Cursor and others are in
[`examples/`](examples/). The generic form is:

```json
{
  "mcpServers": {
    "whatsapp": {
      "command": "uv",
      "args": ["--directory", "/ABSOLUTE/PATH/whatsapp-mcp/whatsapp-mcp-server", "run", "main.py"]
    }
  }
}
```

Ask your agent: *"What is my WhatsApp session status?"* — the
`get_session_status` tool should answer with your number.

### 5. (Optional) A second number

The bridge port and the server's API URL are configurable, so you can run
one instance per phone number:

```bash
WHATSAPP_BRIDGE_PORT=8081 ./scripts/start-bridge.sh          # bridge 2
WHATSAPP_API_BASE_URL=http://localhost:8081/api  # for server 2
```

Run each instance from its own copy of the repo (each needs its own
`store/`).

## 📱 Run it on your phone (Termux) — incl. ChatGPT access

No PC? The whole stack runs in **Termux on Android**: bridge, MCP server
and an authenticated-style Cloudflare tunnel that ChatGPT can connect to
as a remote MCP. One-command install (`scripts/install-termux.sh`),
guided start (`scripts/start-termux.sh`), full guide in
[docs/TERMUX.md](docs/TERMUX.md), and a dedicated agent prompt in
[prompts/TERMUX_CHATGPT.md](prompts/TERMUX_CHATGPT.md).

## 🤖 Install with an AI agent (recommended)

Don't want to run commands yourself? Copy the universal prompt in
[`prompts/INSTALL_PROMPT.md`](prompts/INSTALL_PROMPT.md) into **any** AI
agent — Claude, ChatGPT, Cursor, Copilot, Gemini — and it will install,
pair and verify everything step by step, asking you only for the pairing
code step. Per-agent notes are in [`prompts/`](prompts/).

## 🧰 Tool reference

All 120 tools, grouped and described: **[docs/FUNCTIONS.md](docs/FUNCTIONS.md)**.

| Area | Examples |
|---|---|
| Messages | `send_message`, `send_file`, `send_audio_message`, `send_location`, `send_contact`, `send_sticker`, `send_view_once`, `reply_with_quote`, `forward_message`, `edit_message`, `revoke_message`, `send_reaction` |
| Reading | `list_chats`, `list_messages`, `search_media`, `get_message_receipts`, `get_unread_chats`, `get_unanswered_chats`, `export_chat`, `chat_stats` |
| Organisation | `pin_chat`, `archive_chat`, `mute_chat`, `star_message`, `mark_as_unread`, `create_label`, `label_chat`, `delete_chat` |
| Groups | `create_group` (with admin options), `update_group_participants`, `update_group_requests`, `get_group_invite_link`, `set_group_announce`, `set_group_locked`, … |
| Communities | `get_sub_groups`, `get_linked_groups_participants`, `link_group`, `unlink_group` |
| Channels | `get_newsletter_messages`, `send_newsletter_message`, `update_newsletter`, `newsletter_send_reaction`, `get_recommended_newsletters`, … |
| Polls & events | `send_poll`, `vote_in_poll`, `get_poll_results`, `send_event` |
| Profile & account | `set_push_name`, `set_profile_status_text`, `get_privacy_settings`, `update_blocklist`, `get_user_devices` |

## 🏗️ Architecture

```
┌────────────┐   MCP (stdio)   ┌──────────────────┐   REST /api    ┌────────────────┐
│  AI agent  │ ──────────────▶ │ Python MCP server │ ─────────────▶ │   Go bridge    │
│ (Claude,…) │                 │  main.py + extra │  localhost     │ whatsmeow      │
└────────────┘                 └──────────────────┘                └───────┬────────┘
                                                                           │ linked-device
                                                                           ▼
                                                                    WhatsApp servers
```

- **`whatsapp-bridge/`** (Go) — holds the linked-device session, exposes
  `/api/send`, `/api/download` and a generic `/api/action` endpoint, and
  logs events (receipts, poll votes) to `store/*.jsonl`.
- **`whatsapp-mcp-server/`** (Python, FastMCP) — exposes the 120 tools;
  most call the bridge, some read the local message store directly.
- **`third_party/whatsmeow/`** — vendored whatsmeow (MPL-2.0) with one
  added file exporting three channel operations the library keeps
  internal. See its `LOCAL-CHANGES.md`.

More detail: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## ⚠️ Known limitations (honest list)

WhatsApp restricts some operations for linked devices; these are server or
library limits, not bugs:

- **Voice/video calls** — whatsmeow has no VoIP stack. Incoming-call events
  are logged and `reject_call` works; answering/placing calls is impossible.
- **Own profile photo** (`set_profile_photo`) and **privacy writes**
  (`set_privacy_setting`) — the server times out these IQs from linked
  devices.
- **Channel subscribers list** — the server answers GraphQL `405` to linked
  devices.
- **Mute chat / star / delete chat** — implemented via app state; on some
  accounts the server returns `409 conflict` for the `regular_high`
  app-state collection when its hash has diverged from the phone.
- **Channel message updates** (`get_newsletter_message_updates`) — may time
  out server-side.
- **Audio transcription** — `transcribe_audio` activates automatically if a
  local STT engine (whisper / faster-whisper / vosk) is installed.
- Editing or deleting messages follows WhatsApp's own time windows.

## 🔒 Security

- The bridge listens on **localhost only** by default. Do not expose it to
  the internet without authentication in front of it.
- `store/` = your account keys. Treat it like a password: never commit,
  never share. It is git-ignored by default.
- This project can send messages and modify groups/channels. Review tool
  calls in your agent before approving destructive or public actions
  (sending, posting to channels/status, deleting chats).
- Read [docs/SECURITY.md](docs/SECURITY.md) before deploying anywhere
  beyond your own machine.

## 🧯 Troubleshooting

See [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) — pairing loops,
`405` outdated-client errors, bridge restarts, port conflicts and
re-pairing (≈ every few weeks WhatsApp may ask you to link again).

## 📜 License & credits

- This project's code: **MIT** (see [LICENSE](LICENSE)).
- Built on [lharries/whatsapp-mcp](https://github.com/lharries/whatsapp-mcp)
  (MIT) — the original 12-tool server this project expands to 120 tools.
- The bridge uses [whatsmeow](https://github.com/tulir/whatsmeow) by
  Tulir Asokan (MPL-2.0), vendored under `third_party/` with its license
  intact and one added file (documented there).

Not affiliated with WhatsApp LLC or Meta. Use at your own risk and in line
with WhatsApp's Terms of Service; bulk/spam use is explicitly out of scope —
mass-sending tools are excluded by design.
