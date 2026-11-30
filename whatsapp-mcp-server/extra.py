"""Extra tools for the local WhatsApp MCP (expansion 2026-11-30).

A/B-level tools read the local SQLite store; C-level tools call the Go
bridge's generic /api/action endpoint. Honest limitations are returned as
data, never invented.
"""
import os
import re
import json
import sqlite3
import shutil
import importlib.util
from collections import Counter
from datetime import datetime
from typing import Any, Dict, List, Optional

import requests

from whatsapp import MESSAGES_DB_PATH, WHATSAPP_API_BASE_URL, download_media as _dl

STORE_DIR = os.path.dirname(MESSAGES_DB_PATH)
EXPORT_DIR = os.path.expanduser("~/workspace/whatsapp-mcp/exports")
SCHEDULED_PATH = os.path.join(STORE_DIR, "scheduled.json")


def _conn():
    return sqlite3.connect(MESSAGES_DB_PATH)


def api_action(action: str, **params) -> Dict[str, Any]:
    """Call the Go bridge /api/action endpoint."""
    try:
        resp = requests.post(
            f"{WHATSAPP_API_BASE_URL}/action",
            json={"action": action, "params": params},
            timeout=100,
        )
        try:
            data = resp.json()
        except Exception:
            return {"success": False, "message": f"HTTP {resp.status_code}: {resp.text[:300]}"}
        return data
    except requests.RequestException as e:
        return {"success": False, "message": f"Request error: {e}"}


# ---------------- A/B: local reading ----------------

def _last_messages_per_chat(conn):
    cur = conn.cursor()
    cur.execute(
        """
        SELECT c.jid, c.name, c.last_message_time, m.content, m.sender, m.is_from_me, m.id
        FROM chats c
        JOIN messages m ON m.chat_jid = c.jid AND m.timestamp = c.last_message_time
        ORDER BY c.last_message_time DESC
        """
    )
    return cur.fetchall()


def get_unanswered_chats(limit: int = 50) -> List[Dict[str, Any]]:
    """Chats whose last message is not from me (waiting for a reply)."""
    conn = _conn()
    try:
        rows = _last_messages_per_chat(conn)
        out = []
        for jid, name, t, content, sender, is_from_me, mid in rows:
            if not is_from_me:
                out.append({
                    "jid": jid, "name": name, "last_message_time": t,
                    "last_message": content, "last_sender": sender, "last_message_id": mid,
                })
            if len(out) >= limit:
                break
        return out
    finally:
        conn.close()


def get_unread_chats(limit: int = 50) -> Dict[str, Any]:
    """LIMITED: the local store does not keep per-chat read state, so this
    returns the same evidence available locally (chats whose last message is
    from the other side) and says so explicitly."""
    chats = get_unanswered_chats(limit=limit)
    return {
        "limited": True,
        "note": "Local messages.db has no read/unread flag; approximated by chats whose last message is not from me.",
        "chats": chats,
    }


def list_pendings(min_age_hours: float = 0, limit: int = 50) -> List[Dict[str, Any]]:
    """Direct (non-group) chats waiting for a reply, oldest first."""
    chats = get_unanswered_chats(limit=500)
    out = []
    now = datetime.now()
    for c in chats:
        if c["jid"].endswith("@g.us"):
            continue
        age_h = None
        try:
            t = datetime.fromisoformat(str(c["last_message_time"]).replace("Z", "+00:00"))
            age_h = (now - t.replace(tzinfo=None)).total_seconds() / 3600.0
        except Exception:
            pass
        if age_h is not None and age_h < min_age_hours:
            continue
        c = dict(c)
        c["age_hours"] = round(age_h, 1) if age_h is not None else None
        out.append(c)
    out.sort(key=lambda x: (x["age_hours"] is None, -(x["age_hours"] or 0)))
    return out[:limit]


def get_contact(query: str) -> Dict[str, Any]:
    """Full local contact info for a name/number/JID."""
    conn = _conn()
    try:
        cur = conn.cursor()
        cur.execute(
            """SELECT jid, name, last_message_time FROM chats
               WHERE (LOWER(name) LIKE LOWER(?) OR jid LIKE ?) AND jid NOT LIKE '%@g.us'
               ORDER BY last_message_time DESC LIMIT 10""",
            (f"%{query}%", f"%{query}%"),
        )
        rows = cur.fetchall()
        if not rows:
            return {"found": False, "query": query}
        jid, name, last_t = rows[0]
        cur.execute("SELECT COUNT(*) FROM messages WHERE chat_jid = ?", (jid,))
        count = cur.fetchone()[0]
        return {
            "found": True, "jid": jid, "phone_number": jid.split("@")[0],
            "name": name, "last_message_time": last_t, "message_count": count,
            "alternatives": [{"jid": r[0], "name": r[1]} for r in rows[1:]],
        }
    finally:
        conn.close()


def export_chat(chat_jid: str) -> Dict[str, Any]:
    """Export a full chat to a .txt file under ~/workspace/whatsapp-mcp/exports/."""
    conn = _conn()
    try:
        cur = conn.cursor()
        cur.execute("SELECT name FROM chats WHERE jid = ?", (chat_jid,))
        row = cur.fetchone()
        name = row[0] if row else chat_jid
        cur.execute(
            "SELECT timestamp, sender, content, is_from_me, media_type, filename FROM messages WHERE chat_jid = ? ORDER BY timestamp ASC",
            (chat_jid,),
        )
        msgs = cur.fetchall()
    finally:
        conn.close()
    os.makedirs(EXPORT_DIR, exist_ok=True)
    safe = re.sub(r"[^A-Za-z0-9_.-]+", "_", chat_jid)
    path = os.path.join(EXPORT_DIR, f"chat-{safe}.txt")
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"Chat: {name} ({chat_jid})\nExported: {datetime.now().isoformat()}\nMessages: {len(msgs)}\n\n")
        for ts, sender, content, is_from_me, media_type, filename in msgs:
            who = "Me" if is_from_me else sender
            media = f"[{media_type}: {filename}] " if media_type else ""
            f.write(f"[{ts}] {who}: {media}{content or ''}\n")
    return {"success": True, "path": path, "chat_name": name, "messages": len(msgs)}


def chat_stats(chat_jid: Optional[str] = None) -> Dict[str, Any]:
    conn = _conn()
    try:
        cur = conn.cursor()
        where = "WHERE chat_jid = ?" if chat_jid else ""
        params = (chat_jid,) if chat_jid else ()
        cur.execute(f"SELECT COUNT(*) FROM messages {where}", params)
        total = cur.fetchone()[0]
        cur.execute(f"SELECT sender, is_from_me, COUNT(*) FROM messages {where} GROUP BY sender, is_from_me ORDER BY COUNT(*) DESC LIMIT 20", params)
        per_sender = [{"sender": s, "is_from_me": bool(m), "count": c} for s, m, c in cur.fetchall()]
        cur.execute(f"SELECT substr(timestamp, 12, 2) AS h, COUNT(*) FROM messages {where} GROUP BY h ORDER BY COUNT(*) DESC LIMIT 5", params)
        top_hours = [{"hour": h, "count": c} for h, c in cur.fetchall()]
        cur.execute(f"SELECT content FROM messages {where} AND content != '' LIMIT 5000", params)
        words = Counter()
        for (content,) in cur.fetchall():
            for w in re.findall(r"[A-Za-zÀ-ÿ]{4,}", (content or "").lower()):
                words[w] += 1
        cur.execute(f"SELECT media_type, COUNT(*) FROM messages {where} AND media_type IS NOT NULL AND media_type != '' GROUP BY media_type", params)
        media = {t: c for t, c in cur.fetchall()}
        return {
            "chat_jid": chat_jid, "total_messages": total, "per_sender": per_sender,
            "top_hours": top_hours, "top_words": words.most_common(15), "media_counts": media,
        }
    finally:
        conn.close()


def search_media(chat_jid: Optional[str] = None, media_type: Optional[str] = None, limit: int = 50) -> List[Dict[str, Any]]:
    conn = _conn()
    try:
        cur = conn.cursor()
        clauses = ["media_type IS NOT NULL", "media_type != ''"]
        params: List[Any] = []
        if chat_jid:
            clauses.append("chat_jid = ?")
            params.append(chat_jid)
        if media_type:
            clauses.append("media_type = ?")
            params.append(media_type)
        cur.execute(
            f"""SELECT id, chat_jid, sender, timestamp, media_type, filename, file_length, content
                FROM messages WHERE {' AND '.join(clauses)} ORDER BY timestamp DESC LIMIT ?""",
            (*params, limit),
        )
        return [
            {"message_id": r[0], "chat_jid": r[1], "sender": r[2], "timestamp": r[3],
             "media_type": r[4], "filename": r[5], "file_length": r[6], "caption": r[7]}
            for r in cur.fetchall()
        ]
    finally:
        conn.close()


def get_writing_style(chat_jid: Optional[str] = None, sample: int = 500) -> Dict[str, Any]:
    conn = _conn()
    try:
        cur = conn.cursor()
        where = "WHERE is_from_me = 1 AND content != ''"
        params: List[Any] = []
        if chat_jid:
            where += " AND chat_jid = ?"
            params.append(chat_jid)
        cur.execute(f"SELECT content FROM messages {where} ORDER BY timestamp DESC LIMIT ?", (*params, sample))
        texts = [r[0] for r in cur.fetchall() if r[0]]
    finally:
        conn.close()
    if not texts:
        return {"sample_messages": 0, "note": "no own text messages found"}
    total_chars = sum(len(t) for t in texts)
    words = Counter()
    emojis = Counter()
    for t in texts:
        for w in re.findall(r"[A-Za-zÀ-ÿ]{3,}", t.lower()):
            words[w] += 1
        for ch in t:
            if ord(ch) > 0x2500:
                emojis[ch] += 1
    return {
        "sample_messages": len(texts),
        "avg_chars": round(total_chars / len(texts), 1),
        "avg_words": round(sum(len(t.split()) for t in texts) / len(texts), 1),
        "messages_starting_lowercase_pct": round(100 * sum(1 for t in texts if t[:1].islower()) / len(texts), 1),
        "messages_without_final_period_pct": round(100 * sum(1 for t in texts if not t.rstrip().endswith((".", "!", "?"))) / len(texts), 1),
        "top_words": words.most_common(15),
        "top_emojis": emojis.most_common(10),
    }


def view_media(message_id: str, chat_jid: str) -> Dict[str, Any]:
    """Download media (if needed) and describe the local file so it can be opened/read."""
    path = _dl(message_id, chat_jid)
    if not path:
        return {"success": False, "message": "download failed"}
    try:
        size = os.path.getsize(path)
    except OSError as e:
        return {"success": False, "message": str(e)}
    ext = os.path.splitext(path)[1].lower()
    kind = {".jpg": "image", ".jpeg": "image", ".png": "image", ".webp": "image",
            ".mp4": "video", ".ogg": "audio", ".mp3": "audio", ".pdf": "document"}.get(ext, "file")
    return {"success": True, "path": path, "size_bytes": size, "kind": kind,
            "note": "Open/read the file at this path to view its content."}


def transcribe_audio(message_id: str, chat_jid: str) -> Dict[str, Any]:
    """Transcribe a voice/audio message. Uses a local STT engine only if one
    is actually installed; otherwise returns the honest limitation."""
    engine = None
    if shutil.which("whisper"):
        engine = "whisper-cli"
    elif importlib.util.find_spec("faster_whisper"):
        engine = "faster_whisper"
    elif importlib.util.find_spec("whisper"):
        engine = "openai-whisper"
    elif importlib.util.find_spec("vosk"):
        engine = "vosk"
    if engine is None:
        return {
            "success": False, "limited": True, "engine": None,
            "message": "No local speech-to-text engine installed on this VM (checked: whisper CLI, openai-whisper, faster-whisper, vosk). ffmpeg exists but does not transcribe. Install one (e.g. faster-whisper) to enable this tool; the tool is wired and will use it automatically.",
        }
    path = _dl(message_id, chat_jid)
    if not path:
        return {"success": False, "message": "audio download failed"}
    try:
        if engine == "faster_whisper":
            from faster_whisper import WhisperModel
            model = WhisperModel("tiny")
            segments, _info = model.transcribe(path)
            text = " ".join(s.text for s in segments)
            return {"success": True, "engine": engine, "path": path, "text": text}
        if engine == "whisper-cli":
            import subprocess, tempfile
            outdir = tempfile.mkdtemp()
            subprocess.run(["whisper", path, "--model", "tiny", "--output_format", "txt", "--output_dir", outdir], check=True, capture_output=True)
            base = os.path.splitext(os.path.basename(path))[0] + ".txt"
            with open(os.path.join(outdir, base)) as f:
                return {"success": True, "engine": engine, "path": path, "text": f.read()}
        return {"success": False, "limited": True, "engine": engine, "message": f"engine {engine} detected but adapter not implemented"}
    except Exception as e:
        return {"success": False, "message": f"transcription failed: {e}"}


# ---------------- scheduling (local file, no new cron) ----------------

def _load_scheduled() -> List[Dict[str, Any]]:
    if os.path.exists(SCHEDULED_PATH):
        try:
            with open(SCHEDULED_PATH) as f:
                return json.load(f)
        except Exception:
            return []
    return []


def schedule_message(recipient: str, message: str, send_at: str, timezone: str = "Africa/Maputo") -> Dict[str, Any]:
    items = _load_scheduled()
    entry = {
        "id": f"sched-{len(items) + 1}-{int(datetime.now().timestamp())}",
        "recipient": recipient, "message": message, "send_at": send_at,
        "timezone": timezone, "status": "pending",
        "created_at": datetime.now().isoformat(),
        "note": "Stored locally in the bridge store. Dispatch requires a runner: the existing 10-min bridge guardian does NOT send scheduled messages; a dispatcher must call send_message at send_at. Nothing is sent by this tool itself.",
    }
    items.append(entry)
    with open(SCHEDULED_PATH, "w") as f:
        json.dump(items, f, indent=1)
    return {"success": True, "scheduled": entry}


def list_scheduled_messages() -> List[Dict[str, Any]]:
    return _load_scheduled()


def get_recent_events(limit: int = 50) -> Dict[str, Any]:
    """Read events logged by the bridge (calls, receipts, revokes, presence)."""
    return api_action("get_recent_events", limit=limit)


# ---------------- Receipts: who saw my messages ----------------

def get_message_receipts(message_id: str = "", chat_jid: str = "", limit: int = 50) -> Dict[str, Any]:
    """Who received/read/played MY messages, from bridge receipt events.

    Data source: store/events.jsonl (type=receipt) captured live by the Go
    bridge since the 2026-11-30 expansion. Older messages have no receipt
    data — that limitation is returned in the result, never hidden.
    In groups, sender is the participant LID, resolved to phone/name via
    get_group_info when possible.
    """
    path = os.path.join(STORE_DIR, "events.jsonl")
    if not os.path.exists(path):
        return {"success": False, "message": "no events file yet", "receipts": []}
    rows = []
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            try:
                e = json.loads(line)
            except Exception:
                continue
            if e.get("type") != "receipt":
                continue
            if chat_jid and e.get("chat_jid") != chat_jid:
                continue
            ids = e.get("message_ids") or []
            if message_id and message_id not in ids:
                continue
            rows.append(e)
    # group by (chat, message_id, sender)
    by_msg: Dict[str, Dict[str, Any]] = {}
    for e in rows:
        for mid in (e.get("message_ids") or []):
            key = f"{e.get('chat_jid')}|{mid}"
            m = by_msg.setdefault(key, {
                "chat_jid": e.get("chat_jid"), "message_id": mid,
                "readers": [], "delivered_to": [], "other_events": [],
            })
            entry = {"sender": e.get("sender"), "ts": e.get("ts")}
            rt = e.get("receipt_type") or ""
            if rt in ("read", "played", "read-self"):
                if entry not in m["readers"]:
                    m["readers"].append(entry)
            elif rt == "delivered":
                if entry not in m["delivered_to"]:
                    m["delivered_to"].append(entry)
            else:
                m["other_events"].append({**entry, "receipt_type": rt})
    out = sorted(by_msg.values(), key=lambda m: max(
        [r["ts"] for r in m["readers"] + m["delivered_to"] + m["other_events"]] or [""]), reverse=True)[:limit]
    # resolve group participant LIDs to phone/name
    group_cache: Dict[str, Dict[str, Any]] = {}
    for m in out:
        cj = m["chat_jid"] or ""
        if cj.endswith("@g.us"):
            if cj not in group_cache:
                info = api_action("get_group_info", chat_jid=cj)
                idata = info.get("data") or {}
                mp = {}
                for p in (idata.get("participants") or []):
                    lid = str(p.get("lid") or "")
                    if lid:
                        mp[lid] = {"phone_number": p.get("phone_number"), "display_name": p.get("display_name")}
                    pj = str(p.get("jid") or "")
                    if pj:
                        mp[pj] = {"phone_number": p.get("phone_number"), "display_name": p.get("display_name")}
                group_cache[cj] = mp
            mp = group_cache[cj]
            lidmap = _lid_map()
            for lst in ("readers", "delivered_to"):
                for r in m[lst]:
                    s = str(r.get("sender") or "")
                    base = s.split(":")[0].split("@")[0]
                    if lidmap.get(base):
                        r["phone_number"] = lidmap[base]
                    hit = mp.get(s) or mp.get(base) or mp.get(base + "@lid")
                    if hit:
                        r["phone_number"] = hit.get("phone_number") or r.get("phone_number")
                        r["display_name"] = hit.get("display_name")
    lidmap = _lid_map()
    for m in out:
        if not (m["chat_jid"] or "").endswith("@g.us"):
            for lst in ("readers", "delivered_to"):
                for r in m[lst]:
                    base = str(r.get("sender") or "").split(":")[0].split("@")[0]
                    if lidmap.get(base):
                        r["phone_number"] = lidmap[base]
    return {
        "success": True,
        "note": "Receipts exist only for messages while the bridge was online with event capture (since 2026-11-30 expansion). No entry = no receipt captured, not proof the person did not read it in the app before that.",
        "count": len(out),
        "messages": out,
    }


# ---------------- Owned groups (created by me) ----------------

def _lid_map() -> Dict[str, str]:
    """Local LID -> phone-number map from the whatsmeow store (no network)."""
    path = os.path.join(STORE_DIR, "whatsapp.db")
    out: Dict[str, str] = {}
    if not os.path.exists(path):
        return out
    try:
        con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        for lid, pn in con.execute("SELECT lid, pn FROM whatsmeow_lid_map"):
            out[str(lid)] = str(pn)
        con.close()
    except Exception:
        pass
    return out


def resolve_lid(lid: str) -> str:
    """Resolve a LID (or LID JID) to a phone number using the local map."""
    base = str(lid or "").split("@")[0].split(":")[0]
    return _lid_map().get(base, "")


def list_owned_groups() -> Dict[str, Any]:
    """Groups CREATED/OWNED by this number. Owner LIDs are resolved with
    the local whatsmeow lid_map (instant, no network queries), so the
    result is complete and stable — groups whose owner LID is not in the
    local map are reported as unresolved, never silently dropped."""
    status = api_action("get_session_status")
    data = status.get("data") or {}
    own_number = str(data.get("own_number") or "")
    own_jid = str(data.get("own_jid") or "")
    joined = api_action("get_joined_groups")
    groups = joined.get("data") or []
    lidmap = _lid_map()
    mine, unresolved = [], []
    for g in groups:
        owner_pn = str(g.get("owner_pn") or "")
        owner_jid = str(g.get("owner_jid") or "")
        if not owner_pn and owner_jid.endswith("@lid"):
            lid_user = owner_jid.split("@")[0].split(":")[0]
            pn = lidmap.get(lid_user)
            if pn:
                owner_pn = pn + "@s.whatsapp.net"
            else:
                unresolved.append(g.get("jid"))
                continue
        owner_pn_user = owner_pn.split("@")[0].split(":")[0]
        if (own_number and owner_pn_user == own_number) or (own_jid and owner_jid == own_jid):
            mine.append({
                "jid": g.get("jid"), "name": g.get("name"),
                "participant_count": g.get("participant_count"),
                "created": g.get("created"),
                "owner_pn": owner_pn, "owner_jid": owner_jid,
            })
    for g in mine:
        if not g.get("participant_count"):
            try:
                info = api_action("get_group_info", chat_jid=g.get("jid"))
                idata = info.get("data") or {}
                g["participant_count"] = idata.get("participant_count")
                if not g.get("name"):
                    g["name"] = idata.get("name")
            except Exception:
                pass
    return {"success": True, "own_number": own_number,
            "total_joined_groups": len(groups), "owned_count": len(mine),
            "unresolved_owner_groups": unresolved,
            "owned_groups": mine}


def get_newsletter_invite_link(jid: str) -> Dict[str, Any]:
    """Invite link (whatsapp.com/channel/<code>) of a channel, from its metadata."""
    info = api_action("get_newsletter_info", jid=jid)
    data = info.get("data") or {}
    tm = data.get("thread_metadata") or {}
    invite = tm.get("invite")
    if isinstance(invite, dict):
        invite = invite.get("text") or invite.get("code") or ""
    name = tm.get("name")
    if isinstance(name, dict):
        name = name.get("text")
    if invite:
        return {"success": True, "jid": jid, "name": name,
                "invite_code": invite, "link": f"https://whatsapp.com/channel/{invite}"}
    return {"success": False, "jid": jid, "name": name, "message": "no invite code in channel metadata"}
