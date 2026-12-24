#!/usr/bin/env python3
"""
BIGFOOT local backend emulator (Peacock-style), multi-account.

One process serves the game's own backend on https://127.0.0.1:8443 AND :443
(both hosts the client resolves locally) so auth / profile / social / economy /
party / matchmaking / notification calls land here instead of
*.bigfoot-game.com.

All state lives under STATE_LOCK keyed by account id (`sub`), so a second
client (tools/fake_peer.py, minting JWTs with the same secret) is a first-class
account: friend requests, party invites, ready flags and queue state flow
between accounts through the /ws/notifications realtime channel.

Response shapes were recovered from the shipping binary's JSON parsers
(see RE_FINDINGS.md and dec_*_ann.txt for function addresses + key tables).

Auth
  POST /auth/<platform>/login|refresh  -> {"accessToken","refreshToken",...}
  POST /auth/<platform>/logout         -> {}
  POST /auth/eos/attestation           -> {"attestation","expiresAt",...}
  GET  /health/live                    -> {"status":"ok","code":0}

Profile / economy
  GET  /inventory                      -> [item...]         (root array)
  GET  /inventory/equipped             -> {"accountId","items":[...]}
  GET  /profiles/me/full               -> full profile object
  GET  /profiles/<id>/summary          -> profile summary object
  GET  /profiles/resolve/by-code?code= -> summary ( accountId required );
                                          unknown valid codes synthesize a
                                          virtual peer account
  POST /profiles/me/friend-code/refresh -> {"friendCode","revision"}
  GET  /wallet|/progress/all|/store/catalog|/payments/packs|/payments/pending

Social (Friends subsystem)
  GET    /friends/me          -> [Friends.List entry...]   (root array)
  GET    /friends/me/pending  -> [pending...]              (root array)
  GET    /friends/me/sent     -> [sent...]                 (root array)
  POST   /friends/request     {receiverAccountId}          -> Friends.Friendship
  GET    /friends/<fid>                                     -> Friends.Friendship
  POST   /friends/<fid>/accept  -> {"accepted":true, friendAccountId, ...}
  POST   /friends/<fid>/decline -> friendship(status=declined)
  DELETE /friends/<fid>                              -> {}
  POST   /social/me/reset                            -> {}  (wipes social state)

Party
  POST   /party                        -> create (party object)
  GET    /party/me                     -> current party (lazy solo party)
  GET    /party/<id>                   -> party
  PATCH  /party/<id>                   -> update fields (leader only)
  POST   /party/<id>/leave             -> {} (auto disband / leader promote)
  POST   /party/<id>/members/me  {isReady}  -> member object
  DELETE /party/<id>/members/<mid>     -> kick (leader only)
  POST   /party/<id>/invites {inviteeAccountId} -> Party.Invite
  POST   /party/invites/accept {token} -> party object
  PUT    /party/me/eos-presence        -> {"expiresAt"}
  POST   /party/<id>/p2p-session[/...] -> private-match stubs (201 pending)
  POST   /party/voice-token            -> {}  (voice intentionally dead)
  POST   /odin                         -> JSON-RPC error (no SFU hosted)

Matchmaking
  GET  /matchmaking/modes              -> {"modes":[...]}
  POST /matchmaking/start {modeId,random,partyId} -> Matchmaking.Status SEARCHING
  GET  /matchmaking/status             -> Matchmaking.Status
  POST /matchmaking/cancel             -> {"status":"CANCELLED"}
  POST /matchmaking/accept/<matchId>   -> {"accepted":true, acceptedCount,...}
  POST /matchmaking/decline/<matchId>  -> {"declined":true}
  GET  /matchmaking/matches/<id>       -> match info
  GET  /matchmaking/queue/<mode>       -> {"gameMode","playersInQueue"}
  PUT  /matchmaking/latency            -> {}

Notifications
  GET    /notifications?limit&offset   -> {"notifications":[...],"total":N}
  DELETE /notifications  {ids:[...]}   -> {}

Realtime (manual RFC 6455 server on the TLS socket)
  GET  /ws/notifications -> 101 Upgrade; per-account sessions + party rooms
      server -> client: {"event": <str>, "data": ...}
        connection.established, pong, room:join:ack, room:leave:ack,
        notification:new, notifications:pending, notifications:pendingMeta,
        realtime:event (Notification.RealtimeEnvelope), error
      client -> server: {"event","requestId"?,"data"?}
        ping, room:join, room:leave

Envelope: {eventId, type, schemaVersion, scopeId, source, scope, timestamp,
payload} with source in profile|social|economy|matchmaking|notification and
scope in account|party|match; timestamp "YYYY-MM-DDTHH:MM:SS" (no TZ).

Unknown routes answer 200 {} and are logged as UNMAPPED.
"""

import argparse
import base64
import hashlib
import hmac
import ipaddress
import json
import os
import re
import ssl
import struct
import sys
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote

HERE = Path(__file__).resolve().parent
CERT_DIR = HERE / "certs"
LOG_DIR = HERE / "logs"
IDENTITY_FILE = HERE / "identity.txt"
LOG_FILE = LOG_DIR / "backend.log"

CA_CERT = CERT_DIR / "ca.pem"
CA_KEY = CERT_DIR / "ca.key"
SRV_CERT = CERT_DIR / "server.pem"
SRV_KEY = CERT_DIR / "server.key"

JWT_SECRET = b"bigfoot-local-backend-v1"
ACCESS_TTL = 3600
REFRESH_TTL = 7 * 86400

DATE_FMT = "%Y-%m-%dT%H:%M:%S"
WS_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"

MATCH_FOUND_DELAY = float(os.environ.get("BIGFOOT_MM_FOUND_DELAY", "4"))
ACCEPT_DEADLINE = 30

_log_lock = threading.Lock()
STATE_LOCK = threading.RLock()

_voice_calls = {"n": 0}


def log(msg: str) -> None:
    line = f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {msg}"
    print(line, flush=True)
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    with _log_lock:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")


def log_throttled(key: str, every: int, msg: str) -> None:
    """Log the first call and then every `every`-th call of a spammy route."""
    if key == "voice":
        _voice_calls["n"] += 1
        n = _voice_calls["n"]
        if n == 1 or n % every == 0:
            log(f"{msg} (call #{n})")


# ---------------------------------------------------------------- identity

def identity() -> str:
    if IDENTITY_FILE.exists():
        return IDENTITY_FILE.read_text(encoding="utf-8").strip()
    sub = str(uuid.uuid4())
    IDENTITY_FILE.write_text(sub, encoding="utf-8")
    return sub


def sub_from_auth(auth: str) -> str:
    """Pull `sub` out of the Bearer JWT (we minted it, no need to verify)."""
    if auth:
        tok = auth.split(" ", 1)[-1].strip()
        parts = tok.split(".")
        if len(parts) >= 2:
            try:
                payload = parts[1] + "=" * (-len(parts[1]) % 4)
                data = json.loads(base64.urlsafe_b64decode(payload))
                sub = data.get("sub")
                if isinstance(sub, str) and len(sub) > 1:
                    return sub
            except Exception:
                pass
    return identity()


def b64u(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def make_jwt(sub: str, token_type: str, ttl: int) -> str:
    now = int(time.time())
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "sub": sub,
        "type": "player",
        "tokenType": token_type,
        "iat": now,
        "exp": now + ttl,
        "jti": uuid.uuid4().hex,
    }
    h = b64u(json.dumps(header, separators=(",", ":")).encode())
    p = b64u(json.dumps(payload, separators=(",", ":")).encode())
    sig = hmac.new(JWT_SECRET, f"{h}.{p}".encode("ascii"), hashlib.sha256).digest()
    return f"{h}.{p}.{b64u(sig)}"


def token_pair(sub: str | None = None) -> dict:
    sub = sub or identity()
    return {
        "accessToken": make_jwt(sub, "access", ACCESS_TTL),
        "refreshToken": make_jwt(sub, "refresh", REFRESH_TTL),
        "tokenType": "Bearer",
        "expiresIn": ACCESS_TTL,
        "accountId": sub,
    }


def iso_now(offset_seconds: int = 0) -> str:
    """Game date parser (sub_141233db0): naive YYYY-MM-DDTHH:MM:SS[.fff] -> UTC ticks.

    The client clock (game logs, notification createdAt compare, party
    realtime high-water at subsystem+0x480) runs on UTC. Emit UTC naive times
    or events whose timestamp is 8h behind (local time) get dropped as stale.
    """
    return (datetime.now(timezone.utc) + timedelta(seconds=offset_seconds)).strftime(DATE_FMT)


def persona_name(sub: str) -> str:
    return "Ranger-" + sub[:4].upper()


# ---------------------------------------------------------------- Steam identity
# Shared-backend friend support: every client's /auth/steam/login carries a
# Steam auth ticket; gbe_fork (the Steam emulator the game loads) embeds the
# 64-bit SteamID little-endian at offset +12 (and again at +64). Account IDs
# are derived from that SteamID so each machine gets its own account, friend
# code, party membership and EOS PUID on one shared backend. The machine
# hosting the backend (its own emulator SteamID) keeps the identity.txt
# account so the host's profile/friend code survives this change.

def local_emulator_steamid() -> str | None:
    appdata = os.environ.get("APPDATA")
    if not appdata:
        return None
    cfg = Path(appdata) / "GSE Saves" / "settings" / "configs.user.ini"
    try:
        text = cfg.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    m = re.search(r"^\s*account_steamid\s*=\s*(\d{17})\s*$", text, re.M)
    return m.group(1) if m else None


def steamid_from_ticket(ticket) -> str | None:
    if not isinstance(ticket, str) or len(ticket) < 48:
        return None
    try:
        raw = bytes.fromhex(ticket.strip())
    except ValueError:
        return None
    if len(raw) < 20:
        return None
    sid = struct.unpack_from("<Q", raw, 12)[0]
    if (sid >> 32) != 0x01100001:  # universe public (1) | type individual (1)
        return None
    return str(sid)


def account_for_steamid(steamid: str) -> str:
    with STATE_LOCK:
        m = STATE["steam_accounts"]
        sub = m.get(steamid)
        if sub is None:
            if steamid == local_emulator_steamid():
                sub = identity()
            else:
                sub = str(uuid.uuid5(uuid.NAMESPACE_URL, "bigfoot-steam:" + steamid))
            m[steamid] = sub
            save_state()
        return sub


def format_code(norm: str) -> str:
    return norm[:4] + "-" + norm[4:]


def default_code(sub: str) -> str:
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    digest = hashlib.sha1(("friend-code:" + sub).encode()).digest()
    chars = "".join(alphabet[b % len(alphabet)] for b in digest[:8])
    return chars[:4] + "-" + chars[4:]


# ---------------------------------------------------------------- state

def _new_state() -> dict:
    return {
        "accounts": {},        # sub -> account record
        "code_index": {},      # normalized code -> sub
        "friendships": [],     # friendship records (see friend_record)
        "parties": {},         # pid -> party record
        "member_of": {},       # sub -> pid
        "invites": {},         # token -> invite record
        "notifications": {},   # sub -> [notification objects, newest first]
        "p2p": {},             # partyId -> p2p session record
        "puids": {},           # sub -> EOS ProductUserId (32 hex, from idToken)
        "steam_accounts": {},  # SteamID64 -> sub (shared backend: one account per SteamID)
        "matchmaking": {},     # sub -> status dict (shared ticket object refs)
        "tickets": {},         # ticketId -> ticket record
        "latency": {},         # last PUT /matchmaking/latency payload
        "ws": [],              # live WSSession objects
    }


STATE = _new_state()
STATE_FILE = HERE / "state.json"


def load_state() -> None:
    """Restore accounts/friendships/parties/notifications across restarts."""
    if not STATE_FILE.exists():
        return
    try:
        saved = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except Exception as e:
        log(f"state.json unreadable ({e}), starting fresh")
        return
    if not isinstance(saved, dict):
        return
    with STATE_LOCK:
        for key in ("accounts", "code_index", "friendships", "parties", "member_of",
                    "invites", "notifications", "latency", "puids", "steam_accounts"):
            if key in saved:
                STATE[key] = saved[key]
        # queue/p2p sessions are volatile
        STATE["matchmaking"] = {s: {"status": "NOT_IN_QUEUE"} for s in STATE["accounts"]}
        STATE["tickets"] = {}
        STATE["p2p"] = {}
    log(f"state restored: {len(STATE['accounts'])} accounts, "
        f"{len(STATE['friendships'])} friendships, {len(STATE['parties'])} parties")


def save_state() -> None:
    with STATE_LOCK:
        snap = {k: v for k, v in STATE.items() if k != "ws"}
        raw = json.dumps(snap, separators=(",", ":"))
    try:
        tmp = STATE_FILE.with_suffix(".tmp")
        tmp.write_text(raw, encoding="utf-8")
        os.replace(tmp, STATE_FILE)
    except OSError as e:
        log(f"state save failed: {e}")


def ensure_account(sub: str, *, code: str | None = None, name: str | None = None) -> dict:
    with STATE_LOCK:
        acct = STATE["accounts"].get(sub)
        if acct is None:
            acct = {
                "sub": sub,
                "username": name or persona_name(sub),
                "friendCode": code or default_code(sub),
                "friendCodeRevision": 1,
                "createdAt": iso_now(),
            }
            STATE["accounts"][sub] = acct
            STATE["code_index"].setdefault(acct["friendCode"].replace("-", ""), sub)
        if code and acct["friendCode"] != code:
            STATE["code_index"].pop(acct["friendCode"].replace("-", ""), None)
            acct["friendCode"] = code
            STATE["code_index"][code.replace("-", "")] = sub
        if name and acct["username"] != name and acct["username"] == persona_name(sub):
            # upgrade a default name to the code-derived one (first contact
            # may have been an unauthenticated WS connect)
            acct["username"] = name
        return acct


def account(sub: str) -> dict:
    return ensure_account(sub)


def display_name(sub: str) -> str:
    return ensure_account(sub)["username"]


def peer_account_for_code(raw_code: str) -> dict | None:
    """Resolve a friend code; unknown valid codes become virtual peer accounts."""
    norm = re.sub(r"[^A-Z0-9]", "", (raw_code or "").upper())
    if len(norm) == 8:
        norm = norm[:4] + norm[4:]
    if len(norm) != 8 or not norm.isalnum():
        return None
    with STATE_LOCK:
        sub = STATE["code_index"].get(norm)
    if sub:
        return ensure_account(sub)
    sub = str(uuid.uuid5(uuid.NAMESPACE_URL, "bigfoot-peer:" + norm))
    return ensure_account(sub, code=format_code(norm), name="Ranger-" + norm[:4])


# ---------------------------------------------------------------- friendship records

def friend_record(sender: str, receiver: str, status: str = "pending") -> dict:
    now = iso_now()
    return {
        "id": str(uuid.uuid4()),
        "requestId": str(uuid.uuid4()),
        "senderId": sender,
        "senderAccountId": sender,
        "receiverId": receiver,
        "receiverAccountId": receiver,
        "status": status,          # pending | accepted | declined | removed
        "createdAt": now,
        "since": None,             # set on accept
        "respondedAt": None,
        "deleted": False,
    }


def find_friendship(fid: str) -> dict | None:
    with STATE_LOCK:
        for f in STATE["friendships"]:
            if f["id"] == fid and not f["deleted"]:
                return f
    return None


def friendship_between(a: str, b: str) -> dict | None:
    with STATE_LOCK:
        for f in STATE["friendships"]:
            if f["deleted"]:
                continue
            pair = {f["senderAccountId"], f["receiverAccountId"]}
            if a in pair and b in pair:
                return f
    return None


def friend_subs(sub: str) -> list[str]:
    """Account ids of `sub`'s accepted friends."""
    out = []
    with STATE_LOCK:
        for f in STATE["friendships"]:
            if f["deleted"] or f["status"] != "accepted":
                continue
            if f["senderAccountId"] == sub:
                out.append(f["receiverAccountId"])
            elif f["receiverAccountId"] == sub:
                out.append(f["senderAccountId"])
    return out


def friend_list_entry(f: dict, for_sub: str) -> dict:
    other = f["receiverAccountId"] if f["senderAccountId"] == for_sub else f["senderAccountId"]
    acct = ensure_account(other)
    online = is_online(other)
    entry = {
        "friendshipId": f["id"],
        "requestId": f["requestId"],
        "since": f["since"] or f["createdAt"],
        "isOnline": online,
        # parser (sub_146686570) reads isOnline + presenceAsOf (date) for every entry;
        # missing presenceAsOf fails the whole friends list.
        "status": "online" if online else "offline",
        # profile summary fields, inline (parser sub_1466d8500 reads the root)
        "accountId": other,
        "friendAccountId": other,
        "username": acct["username"],
        "platformPersonaName": acct["username"],
        "platformAvatarUrl": "",
        "avatarUrl": "",
        "currentRank": "Rookie",
        "profileLevel": 1,
        "profileLevelXP": 0,
    }
    entry["presenceAsOf"] = iso_now()
    return entry


def pending_entry(f: dict) -> dict:
    sender = ensure_account(f["senderAccountId"])
    return {
        "friendshipId": f["id"],
        "requestId": f["requestId"],
        "id": f["id"],
        "fromAccountId": f["senderAccountId"],
        "senderAccountId": f["senderAccountId"],
        "fromUsername": sender["username"],
        "senderUsername": sender["username"],
        "receivedAt": f["createdAt"],
        "status": "pending",
    }


def sent_entry(f: dict) -> dict:
    receiver = ensure_account(f["receiverAccountId"])
    return {
        "friendshipId": f["id"],
        "requestId": f["requestId"],
        "id": f["id"],
        "toAccountId": f["receiverAccountId"],
        "receiverAccountId": f["receiverAccountId"],
        "toUsername": receiver["username"],
        "receiverUsername": receiver["username"],
        "sentAt": f["createdAt"],
        "status": "pending",
    }


def friendship_obj(f: dict) -> dict:
    sender = ensure_account(f["senderAccountId"])
    receiver = ensure_account(f["receiverAccountId"])
    obj = {
        "requestId": f["requestId"],
        "friendshipId": f["id"],
        "id": f["id"],
        "senderId": f["senderId"],
        "senderAccountId": f["senderAccountId"],
        "senderUsername": sender["username"],
        "fromUsername": sender["username"],
        "receiverId": f["receiverId"],
        "receiverAccountId": f["receiverAccountId"],
        "receiverUsername": receiver["username"],
        "status": f["status"],
        "createdAt": f["createdAt"],
        "since": f["since"] or f["createdAt"],
        "respondedAt": f["respondedAt"] or "",
    }
    return obj


# ---------------------------------------------------------------- profile objects

def profile_obj(sub: str, full: bool = False) -> dict:
    """Shape read by sub_1466d8b10 (full) / sub_1466d8500 (summary)."""
    acct = ensure_account(sub)
    now = iso_now()
    name = acct["username"]
    obj = {
        "accountId": sub,
        "platform": "steam",
        "platformId": sub,
        "platformPersonaName": name,
        "platformAvatarUrl": "",
        "avatarUrl": "",
        "username": name,
        "friendCode": acct["friendCode"],
        "friendCodeRevision": acct["friendCodeRevision"],
        "currentRank": "Rookie",
        "profileLevel": 1,
        "profileLevelXP": 0,
        "status": "online" if is_online(sub) else "offline",
        "createdAt": acct["createdAt"],
        "updatedAt": now,
    }
    if full:
        obj["statistics"] = {
            "id": str(uuid.uuid5(uuid.NAMESPACE_URL, "stats:" + sub)),
            "accountId": sub,
            "profileLevel": 1,
            "profileLevelXP": 0,
            "currentRank": "Rookie",
            "totalGamesPlayed": 0,
            "totalWins": 0,
            "overallMMR": 0,
            "hunterGamesPlayed": 0,
            "hunterWins": 0,
            "cryptidGamesPlayed": 0,
            "cryptidWins": 0,
            "updatedAt": now,
        }
        obj["rating"] = {"currentRank": "Rookie", "overallMMR": 0}
        obj["characterProgressions"] = []
    return obj


# ---------------------------------------------------------------- party records

def party_obj(party: dict) -> dict:
    return {
        "id": party["id"],
        "leaderAccountId": party["leaderAccountId"],
        "maxSize": party["maxSize"],
        "isPublic": party["isPublic"],
        "gameMode": party["gameMode"],
        "mapPreference": party["mapPreference"],
        "isActive": party["isActive"],
        "inQueue": party["inQueue"],
        "createdAt": party["createdAt"],
        "members": [dict(m) for m in party["members"]],
    }


def member_obj(party: dict, m: dict) -> dict:
    return {
        "id": m["id"],
        "memberId": m["id"],
        "partyId": party["id"],
        "accountId": m["accountId"],
        "username": m["username"],
        "role": m["role"],
        "isReady": m["isReady"],
        "joinedAt": m["joinedAt"],
    }


def new_member(party: dict, sub: str, role: str = "member", is_ready: bool = False) -> dict:
    return {
        "id": str(uuid.uuid4()),
        "partyId": party["id"],
        "accountId": sub,
        "username": display_name(sub),
        "role": role,
        "isReady": is_ready,
        "joinedAt": iso_now(),
    }


def make_solo_party(sub: str) -> dict:
    party = {
        "id": str(uuid.uuid4()),
        "leaderAccountId": sub,
        "maxSize": 4,
        "isPublic": False,
        "gameMode": "standard",
        "mapPreference": "",
        "isActive": True,
        "inQueue": False,
        "createdAt": iso_now(),
        "members": [],
    }
    party["members"].append(new_member(party, sub, role="leader", is_ready=True))
    return party


def get_or_create_solo_party(sub: str) -> dict:
    with STATE_LOCK:
        pid = STATE["member_of"].get(sub)
        party = STATE["parties"].get(pid) if pid else None
        if party is None:
            party = make_solo_party(sub)
            STATE["parties"][party["id"]] = party
            STATE["member_of"][sub] = party["id"]
        return party


def current_party(sub: str) -> dict | None:
    with STATE_LOCK:
        pid = STATE["member_of"].get(sub)
        return STATE["parties"].get(pid) if pid else None


def disband_party(party: dict, reason: str, notify_members: bool = True) -> None:
    with STATE_LOCK:
        pid = party["id"]
        subs = [m["accountId"] for m in party["members"]]
        for s in subs:
            if STATE["member_of"].get(s) == pid:
                STATE["member_of"].pop(s, None)
        STATE["parties"].pop(pid, None)
        STATE["p2p"].pop(pid, None)
    if notify_members and subs:
        rt_event(subs, "party.disbanded",
                 {"partyId": pid, "reason": reason},
                 source="social", scope="party", scope_id=pid)


def leave_party_internal(sub: str, party: dict) -> None:
    """Remove `sub` from party; disband if empty, promote if leader left."""
    pid = party["id"]
    me = next((m for m in party["members"] if m["accountId"] == sub), None)
    if me is None:
        return
    party["members"].remove(me)
    if STATE["member_of"].get(sub) == pid:
        STATE["member_of"].pop(sub, None)
    if not party["members"]:
        disband_party(party, "leader_left", notify_members=False)
        return
    if party["leaderAccountId"] == sub:
        nxt = party["members"][0]
        nxt["role"] = "leader"
        party["leaderAccountId"] = nxt["accountId"]
        rt_event([m["accountId"] for m in party["members"]],
                 "party.leader.changed",
                 {"partyId": pid,
                  "newLeaderAccountId": nxt["accountId"],
                  "newLeaderId": nxt["id"],
                  "memberId": nxt["id"]},
                 source="social", scope="party", scope_id=pid)
    rt_event([m["accountId"] for m in party["members"]],
             "party.member.left",
             {"partyId": pid, "accountId": sub, "userId": sub,
              "memberId": me["id"], "memberAccountId": sub},
             source="social", scope="party", scope_id=pid)


# ---------------------------------------------------------------- matchmaking records

MM_SEARCHING = ("SEARCHING", "ASSIGNING", "WAITING_FILL")


def mm_status_obj(ticket: dict, status: str | None = None) -> dict:
    status = status or ticket["status"]
    obj = {
        "status": status,
        "ticketId": ticket["ticketId"],
        "modeId": ticket["modeId"],
        "serverRegion": ticket["serverRegion"],
        "serverLocation": ticket["serverLocation"],
        "queuePosition": ticket["queuePosition"],
        "elapsedTime": int(time.time() - ticket["startedAt"]),
        "estimatedWait": ticket["estimatedWait"],
    }
    if ticket.get("matchId") and status in ("MATCHED", "ACCEPTED"):
        obj["matchId"] = ticket["matchId"]
        obj["playerSessionId"] = ticket.get("playerSessionId", "")
        if status == "MATCHED":
            obj["acceptDeadline"] = ticket.get("acceptDeadline", "")
    return obj


def set_mm_for_subs(subs: list[str], ticket: dict | None, status: str | None = None) -> None:
    with STATE_LOCK:
        for s in subs:
            if ticket is None:
                STATE["matchmaking"][s] = {"status": "NOT_IN_QUEUE"}
            else:
                STATE["matchmaking"][s] = mm_status_obj(ticket, status)


def match_connection_info(ticket: dict) -> dict:
    return {
        "dnsName": "127.0.0.1",
        "port": 7777,
        "playerSessionId": ticket.get("playerSessionId", ""),
    }


def mm_start_queue(subs: list[str], mode_id: str, party_id: str | None, starter: str) -> dict:
    ticket = {
        "ticketId": str(uuid.uuid4()),
        "matchId": str(uuid.uuid4()),
        "playerSessionId": "ps-" + uuid.uuid4().hex[:16],
        "modeId": mode_id,
        "partyId": party_id or "",
        "subs": list(subs),
        "status": "SEARCHING",
        "serverRegion": "local",
        "serverLocation": "local",
        "queuePosition": 1,
        "estimatedWait": 5,
        "startedAt": time.time(),
        "acceptDeadline": "",
        "accepted": [],
    }
    with STATE_LOCK:
        STATE["tickets"][ticket["ticketId"]] = ticket
        if party_id:
            party = STATE["parties"].get(party_id)
            if party is not None:
                party["inQueue"] = True
        set_mm_for_subs(subs, ticket, "SEARCHING")
    rt_event(subs, "queue.joined",
             {"ticketId": ticket["ticketId"], "serverRegion": "local",
              "serverLocation": "local", "estimatedWait": 5, "requeue": False},
             source="matchmaking", scope="account")
    if party_id:
        mode_name = mode_id
        for mde in MODES:
            if mde.get("modeId") == mode_id:
                mode_name = mde.get("displayName", mode_id)
                break
        rt_event(subs, "party.queue.started",
                 {"partyId": party_id, "gameMode": mode_id, "modeName": mode_name,
                  "startedByAccountId": starter},
                 source="social", scope="party", scope_id=party_id)
    t = threading.Thread(target=_mm_found_timer, args=(ticket["ticketId"],), daemon=True)
    t.start()
    return ticket


def _mm_found_timer(ticket_id: str) -> None:
    time.sleep(MATCH_FOUND_DELAY)
    with STATE_LOCK:
        ticket = STATE["tickets"].get(ticket_id)
        if ticket is None or ticket["status"] != "SEARCHING":
            return
        ticket["status"] = "MATCHED"
        ticket["acceptDeadline"] = iso_now(ACCEPT_DEADLINE)
        subs = list(ticket["subs"])
        set_mm_for_subs(subs, ticket, "MATCHED")
        party_id = ticket.get("partyId") or ""
        if party_id:
            party = STATE["parties"].get(party_id)
            if party is not None:
                party["inQueue"] = True
    conn = match_connection_info(ticket)
    rt_event(subs, "match.found",
             {"matchId": ticket["matchId"], "ticketId": ticket["ticketId"],
              "modeId": ticket["modeId"], "connectionInfo": conn},
             source="matchmaking", scope="match", scope_id=ticket["matchId"])
    for s in subs:
        push_notification(
            s, "Matchmaking.Notification.MatchReady", "Match found",
            "A match is ready. Accept to join.",
            data={"matchId": ticket["matchId"], "ticketId": ticket["ticketId"],
                  "modeId": ticket["modeId"], "connectionInfo": conn,
                  "acceptedCount": 0, "totalPlayers": len(subs)},
            source_service="account", priority="high")


def _mm_expire_timer(ticket_id: str) -> None:
    time.sleep(ACCEPT_DEADLINE)
    with STATE_LOCK:
        ticket = STATE["tickets"].get(ticket_id)
        if ticket is None or ticket["status"] != "MATCHED":
            return
        ticket["status"] = "EXPIRED"
        subs = list(ticket["subs"])
        set_mm_for_subs(subs, None)
        STATE["tickets"].pop(ticket_id, None)
        party_id = ticket.get("partyId") or ""
        if party_id:
            party = STATE["parties"].get(party_id)
            if party is not None:
                party["inQueue"] = False
    if party_id:
        rt_event(subs, "party.queue.stopped",
                 {"partyId": party_id, "reason": "expired"},
                 source="social", scope="party", scope_id=party_id)


def mm_stop(ticket: dict, reason: str) -> None:
    with STATE_LOCK:
        ticket["status"] = "CANCELLED"
        subs = list(ticket["subs"])
        set_mm_for_subs(subs, None)
        STATE["tickets"].pop(ticket["ticketId"], None)
        party_id = ticket.get("partyId") or ""
        if party_id:
            party = STATE["parties"].get(party_id)
            if party is not None:
                party["inQueue"] = False
    if party_id:
        rt_event(subs, "party.queue.stopped",
                 {"partyId": party_id, "reason": reason},
                 source="social", scope="party", scope_id=party_id)


# ---------------------------------------------------------------- MODES

def _mode(mode_id: str, display: str, match_size: int, max_party: int,
          random_fill: bool, queue_type: str = "standard") -> dict:
    return {
        "modeId": mode_id,
        "id": mode_id,
        "name": mode_id,
        "displayName": display,
        "matchSize": match_size,
        "maxPartySize": max_party,
        "allowRandomFill": random_fill,
        "isEnabled": True,
        "enabled": True,
        "queueType": queue_type,
    }


# Row names the client's mode tables use (extracted from the game's DataTables in
# BIGFOOT-Windows.ucas). The matchmaking tab cards are EXPEDITION and WILD HUNT;
# the custom tab ones are the expedition-classic/showdown variants.
MODES = [
    _mode("expedition", "Expedition", 4, 4, True),
    _mode("wild-hunt", "Wild Hunt", 8, 4, True),
    _mode("expedition-classic", "Expedition Classic", 4, 4, False, "private"),
    _mode("expedition-showdown", "Expedition Showdown", 5, 5, False, "private"),
    _mode("solo-expedition", "Solo Expedition", 1, 1, False, "private"),
    _mode("escape", "Escape", 5, 5, False, "private"),
]


# ---------------------------------------------------------------- presence + realtime

def is_online(sub: str) -> bool:
    with STATE_LOCK:
        return any(s.alive and s.sub == sub for s in STATE["ws"])


class WSSession:
    def __init__(self, handler: "Handler", sub: str):
        self.handler = handler
        self.sub = sub
        self.wfile = handler.wfile
        self.rfile = handler.rfile
        self.send_lock = threading.Lock()
        self.alive = True
        self.rooms: set[tuple[str, str]] = set()

    def send_frame(self, opcode: int, payload: bytes = b"") -> None:
        if not self.alive and opcode != 0x8:
            return
        n = len(payload)
        header = bytearray()
        header.append(0x80 | opcode)
        if n < 126:
            header.append(n)
        elif n < 0x10000:
            header.append(126)
            header += struct.pack(">H", n)
        else:
            header.append(127)
            header += struct.pack(">Q", n)
        with self.send_lock:
            try:
                self.wfile.write(bytes(header) + payload)
            except OSError:
                self.alive = False

    def send_json(self, obj: object) -> None:
        self.send_frame(0x1, json.dumps(obj, separators=(",", ":")).encode("utf-8"))


def ws_send_to(subs: list[str], obj: object) -> int:
    payload = json.dumps(obj, separators=(",", ":")).encode("utf-8")
    sent = 0
    with STATE_LOCK:
        sessions = [s for s in STATE["ws"] if s.alive and s.sub in subs]
    for s in sessions:
        s.send_frame(0x1, payload)
        sent += 1
    return sent


def rt_event(subs: list[str], etype: str, payload: dict, *,
             source: str, scope: str, scope_id: str | None = None) -> int:
    """Push a Notification.RealtimeEnvelope to each account's sessions.

    The client's envelope parser maps source -> bus queue (profile=0,
    social=1, economy=2, matchmaking=3, notification=4) and scope -> 0..2
    (account=0, party=1, match=2); there is no "party" source -- party events
    ride source="social". Each subsystem tick drains its queue and dispatches
    by the lowercase notification-style type names:

      party.*       party.invite.accepted, party.disbanded,
                    party.leader.changed, party.member.joined,
                    party.member.left, party.member.kicked,
                    party.member.removed, party.member.ready.changed,
                    party.ready, party.queue.started, party.queue.stopped,
                    party.p2p.session.changed
      friend(s).*   friend.request, friend.request.declined,
                    friend.removed, friend.status.changed, friends.changed
      queue/match.* queue.joined, queue.left, queue.failed, queue.timeout,
                    match.found, match.ready, match.starting, match.declined,
                    match.cancelled, match.failed, match.expired,
                    match.reconnect_revoked, match.completed

    Only source="social" + type="party.invite.received" takes the envelope
    parser's special payload-meta path (sub_1466d7220): it requires six flat
    keys (partyId, inviteToken, inviterUsername, inviterAccountId, expiresAt,
    deliverUntil) with both dates parseable and still in the future.
    """
    n = 0
    for s in dict.fromkeys(subs):
        meta = {}
        if etype == "party.invite.received":
            meta = {
                "partyId": scope_id or s,
                "inviteToken": "rt-" + uuid.uuid4().hex[:12],
                "inviterUsername": display_name(s),
                "inviterAccountId": s,
                "expiresAt": iso_now(86400),
                "deliverUntil": iso_now(90000),
            }
        full = {**meta, **(payload or {})}
        envelope = {
            "eventId": str(uuid.uuid4()),
            "type": etype,
            "schemaVersion": 1,
            "scopeId": scope_id if scope_id is not None else s,
            "source": source,
            "scope": scope,
            "timestamp": iso_now(),
            "payload": full,
        }
        n += ws_send_to([s], {"event": "realtime:event", "data": envelope})
    log(f"  RT {etype} scope={scope}/{scope_id} -> {n} session(s) subs={[x[:8] for x in subs]}")
    return n


def push_notification(sub: str, ntype: str, title: str, body: str, *,
                      data: dict | None = None, source_service: str = "social",
                      priority: str = "normal") -> dict:
    n = {
        "id": str(uuid.uuid4()),
        "accountId": sub,
        "title": title,
        "body": body,
        "type": ntype,
        "priority": priority,
        "sourceService": source_service,
        "delivered": True,
        "data": data or {},
        "createdAt": iso_now(),
        "expiresAt": iso_now(7 * 86400),
    }
    with STATE_LOCK:
        STATE["notifications"].setdefault(sub, []).insert(0, n)
    ws_send_to([sub], {"event": "notification:new", "data": n})
    log(f"  NOTIFY {ntype} -> {sub[:8]}")
    return n


def broadcast_status(sub: str, status: str) -> None:
    """Friends.StatusChanged to every accepted friend of `sub`."""
    friends = friend_subs(sub)
    if not friends:
        return
    rt_event(friends, "friend.status.changed",
             {"friendAccountId": sub, "username": display_name(sub),
              "status": status, "timestamp": iso_now()},
             source="social", scope="account")


# ---------------------------------------------------------------- REST handlers

class Ctx:
    def __init__(self, method: str, path: str, query: dict, body, raw: bytes, auth: str):
        self.method = method
        self.path = path
        self.query = query
        self.body = body if isinstance(body, dict) else {}
        self.raw = raw
        self.auth = auth
        self.sub = sub_from_auth(auth)


def err(status: int, code: str, message: str):
    return status, {"error": code, "code": code, "errorCode": code, "message": message}


def h_login(ctx: Ctx, m):
    ticket = ctx.body.get("ticket") if isinstance(ctx.body, dict) else None
    sid = steamid_from_ticket(ticket)
    sub = account_for_steamid(sid) if sid else ctx.sub
    ensure_account(sub)
    if sid:
        log(f"  login steamid={sid} -> account {sub[:8]}")
    return 200, token_pair(sub)


def h_logout(ctx: Ctx, m):
    return 200, {}


def h_health(ctx: Ctx, m):
    return 200, {"status": "ok", "code": 0}


def jwt_payload(token: str) -> dict:
    try:
        part = token.split(".")[1]
        part += "=" * (-len(part) % 4)
        obj = json.loads(base64.urlsafe_b64decode(part).decode("utf-8", "replace"))
        return obj if isinstance(obj, dict) else {}
    except Exception:
        return {}


def h_attestation(ctx: Ctx, m):
    # The EOS idToken's "sub" is the player's ProductUserId (32 hex). The
    # client compares p2p-session hostPuid against its own EOS PUID, so
    # remember it per account as soon as the game attests.
    tok = ctx.body.get("idToken") if isinstance(ctx.body, dict) else None
    if isinstance(tok, str):
        sub = str(jwt_payload(tok).get("sub") or "")
        if re.fullmatch(r"[0-9a-fA-F]{32}", sub):
            with STATE_LOCK:
                if STATE["puids"].get(ctx.sub) != sub.lower():
                    STATE["puids"][ctx.sub] = sub.lower()
                    save_state()
    return 200, {
        "attestation": b64u(os.urandom(48)),
        "expiresAt": iso_now(3600),
        "expiresIn": 3600,
        "scopes": ["matchmaking", "game-server"],
    }


def h_inventory(ctx: Ctx, m):
    return 200, []


def h_inventory_equipped(ctx: Ctx, m):
    return 200, {"accountId": ctx.sub, "items": []}


def h_notifications(ctx: Ctx, m):
    with STATE_LOCK:
        items = list(STATE["notifications"].get(ctx.sub, []))
    try:
        limit = int((ctx.query.get("limit") or ["50"])[0] or 50)
    except ValueError:
        limit = 50
    try:
        offset = int((ctx.query.get("offset") or ["0"])[0] or 0)
    except ValueError:
        offset = 0
    page = items[offset:offset + limit] if limit > 0 else items[offset:]
    return 200, {"notifications": page, "total": len(items)}


def h_notifications_delete(ctx: Ctx, m):
    ids = ctx.body.get("ids")
    if isinstance(ids, list) and ids:
        keep = {str(i) for i in ids}
        with STATE_LOCK:
            cur = STATE["notifications"].get(ctx.sub, [])
            STATE["notifications"][ctx.sub] = [n for n in cur if n["id"] not in keep]
    return 200, {}


def h_profile_me_full(ctx: Ctx, m):
    return 200, profile_obj(ctx.sub, full=True)


def h_profile_summary(ctx: Ctx, m):
    acct_id = unquote(m.group(1))
    if acct_id == "me":
        acct_id = ctx.sub
    return 200, profile_obj(acct_id, full=False)


def h_profile_resolve(ctx: Ctx, m):
    code = (ctx.query.get("code") or [""])[0]
    if ctx.body.get("code"):
        code = str(ctx.body["code"])
    acct = peer_account_for_code(code)
    if acct is None:
        return err(404, "FRIEND_CODE_NOT_FOUND", "Unknown friend code")
    prof = profile_obj(acct["sub"], full=False)
    prof["friendAccountId"] = acct["sub"]
    return 200, prof


def h_profile_code_refresh(ctx: Ctx, m):
    with STATE_LOCK:
        acct = ensure_account(ctx.sub)
        alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
        digest = os.urandom(8)
        chars = "".join(alphabet[b % len(alphabet)] for b in digest)
        new_code = chars[:4] + "-" + chars[4:]
        STATE["code_index"].pop(acct["friendCode"].replace("-", ""), None)
        acct["friendCode"] = new_code
        acct["friendCodeRevision"] += 1
        STATE["code_index"][new_code.replace("-", "")] = acct["sub"]
        rev = acct["friendCodeRevision"]
    return 200, {"friendCode": new_code, "code": new_code, "revision": rev,
                 "friendCodeRevision": rev}


def h_social_reset(ctx: Ctx, m):
    sub = ctx.sub
    with STATE_LOCK:
        STATE["friendships"] = [
            f for f in STATE["friendships"]
            if sub not in (f["senderAccountId"], f["receiverAccountId"])
        ]
        STATE["notifications"][sub] = []
        pid = STATE["member_of"].get(sub)
        party = STATE["parties"].get(pid) if pid else None
        if party is not None:
            disband_party(party, "social_reset", notify_members=False)
        ticket = None
        st = STATE["matchmaking"].get(sub)
        if isinstance(st, dict) and st.get("ticketId"):
            ticket = STATE["tickets"].get(st["ticketId"])
        if ticket is not None:
            mm_stop(ticket, "social_reset")
        else:
            STATE["matchmaking"][sub] = {"status": "NOT_IN_QUEUE"}
    return 200, {}


# ---- friends

def h_friends_me(ctx: Ctx, m):
    with STATE_LOCK:
        out = [friend_list_entry(f, ctx.sub) for f in STATE["friendships"]
               if not f["deleted"] and f["status"] == "accepted"
               and ctx.sub in (f["senderAccountId"], f["receiverAccountId"])]
    return 200, out


def h_friends_pending(ctx: Ctx, m):
    with STATE_LOCK:
        out = [pending_entry(f) for f in STATE["friendships"]
               if not f["deleted"] and f["status"] == "pending"
               and f["receiverAccountId"] == ctx.sub]
    return 200, out


def h_friends_sent(ctx: Ctx, m):
    with STATE_LOCK:
        out = [sent_entry(f) for f in STATE["friendships"]
               if not f["deleted"] and f["status"] == "pending"
               and f["senderAccountId"] == ctx.sub]
    return 200, out


def h_friend_request(ctx: Ctx, m):
    receiver = str(ctx.body.get("receiverAccountId") or "")
    if not receiver or receiver == ctx.sub:
        return err(400, "INVALID_REQUEST", "Invalid friend request")
    receiver = ensure_account(receiver)["sub"]
    with STATE_LOCK:
        existing = friendship_between(ctx.sub, receiver)
        if existing is not None and not existing["deleted"]:
            if existing["status"] == "accepted":
                return err(409, "FRIEND_REQUEST_ALREADY_SENT", "Already friends")
            return err(409, "FRIEND_REQUEST_ALREADY_SENT", "Friend request already exists")
        f = friend_record(ctx.sub, receiver, "pending")
        STATE["friendships"].append(f)
    log(f"  FRIEND request {ctx.sub[:8]} -> {receiver[:8]} fid={f['id'][:8]}")
    rt_event([receiver], "friend.request",
             {"reason": "request_received", "friendshipId": f["id"],
              "requestId": f["requestId"], "senderAccountId": ctx.sub,
              "friendAccountId": ctx.sub},
             source="social", scope="account")
    return 200, friendship_obj(f)


def h_friendship_get(ctx: Ctx, m):
    f = find_friendship(unquote(m.group(1)))
    if f is None or ctx.sub not in (f["senderAccountId"], f["receiverAccountId"]):
        return err(404, "FRIENDSHIP_NOT_FOUND", "Friendship not found")
    return 200, friendship_obj(f)


def h_friend_accept(ctx: Ctx, m):
    f = find_friendship(unquote(m.group(1)))
    if f is None or f["receiverAccountId"] != ctx.sub or f["status"] != "pending":
        return err(404, "FRIENDSHIP_NOT_FOUND", "Friendship not found")
    sender = f["senderAccountId"]
    with STATE_LOCK:
        f["status"] = "accepted"
        f["respondedAt"] = iso_now()
        f["since"] = f["respondedAt"]
    log(f"  FRIEND accept {ctx.sub[:8]} <- {sender[:8]} fid={f['id'][:8]}")
    resp = friendship_obj(f)
    resp.update({
        "accepted": True,
        "accountId": sender,           # the accepted friend's account id
        "friendAccountId": sender,
        "profile": profile_obj(sender, full=False),
        "friend": friend_list_entry(f, ctx.sub),
    })
    # sender side: refresh + status + notification
    rt_event([sender], "friends.changed",
             {"reason": "accepted", "friendshipId": f["id"],
              "requestId": f["requestId"]},
             source="social", scope="account")
    rt_event([sender], "friend.status.changed",
             {"friendAccountId": ctx.sub, "username": display_name(ctx.sub),
              "status": "online" if is_online(ctx.sub) else "offline",
              "timestamp": iso_now()},
             source="social", scope="account")
    push_notification(sender, "friend.accepted", "Friend request accepted",
                      f"{display_name(ctx.sub)} accepted your friend request.",
                      data={"friendAccountId": ctx.sub, "username": display_name(ctx.sub),
                            "accountId": ctx.sub,
                            "profile": profile_obj(ctx.sub, full=False)})
    # accepter side: refresh list too
    rt_event([ctx.sub], "friends.changed",
             {"reason": "accepted", "friendshipId": f["id"],
              "requestId": f["requestId"]},
             source="social", scope="account")
    return 200, resp


def h_friend_decline(ctx: Ctx, m):
    f = find_friendship(unquote(m.group(1)))
    if f is None or ctx.sub not in (f["senderAccountId"], f["receiverAccountId"]):
        return err(404, "FRIENDSHIP_NOT_FOUND", "Friendship not found")
    if f["status"] == "pending" and f["receiverAccountId"] == ctx.sub:
        sender = f["senderAccountId"]
        with STATE_LOCK:
            f["status"] = "declined"
            f["respondedAt"] = iso_now()
            f["deleted"] = True
        log(f"  FRIEND decline {ctx.sub[:8]} <- {sender[:8]} fid={f['id'][:8]}")
        rt_event([sender], "friend.request.declined",
                 {"friendshipId": f["id"], "requestId": f["requestId"], "id": f["id"],
                  "friendAccountId": sender, "receiverAccountId": ctx.sub},
                 source="social", scope="account")
        rt_event([sender], "friends.changed",
                 {"reason": "declined", "friendshipId": f["id"]},
                 source="social", scope="account")
    return 200, friendship_obj(f)


def h_friend_remove(ctx: Ctx, m):
    f = find_friendship(unquote(m.group(1)))
    if f is None or ctx.sub not in (f["senderAccountId"], f["receiverAccountId"]):
        return err(404, "FRIENDSHIP_NOT_FOUND", "Friendship not found")
    other = f["receiverAccountId"] if f["senderAccountId"] == ctx.sub else f["senderAccountId"]
    with STATE_LOCK:
        f["deleted"] = True
        f["status"] = "removed"
        f["respondedAt"] = iso_now()
    log(f"  FRIEND remove {ctx.sub[:8]} x {other[:8]} fid={f['id'][:8]}")
    rt_event([other], "friend.removed",
             {"friendshipId": f["id"], "requestId": f["requestId"], "id": f["id"],
              "friendAccountId": other, "receiverAccountId": f["receiverAccountId"]},
             source="social", scope="account")
    rt_event([other], "friends.changed",
             {"reason": "removed", "friendshipId": f["id"]},
             source="social", scope="account")
    push_notification(other, "friend.removed", "Friend removed",
                      f"{display_name(ctx.sub)} removed you from their friends list.",
                      data={"friendAccountId": ctx.sub, "accountId": ctx.sub})
    return 200, {}


# ---- party

def h_party_create(ctx: Ctx, m):
    sub = ctx.sub
    with STATE_LOCK:
        pid = STATE["member_of"].get(sub)
        old = STATE["parties"].get(pid) if pid else None
        if old is not None:
            if len(old["members"]) > 1 or old["inQueue"]:
                return err(409, "USER_ALREADY_IN_PARTY", "User already in a party")
            disband_party(old, "recreated", notify_members=False)
        party = make_solo_party(sub)
        if isinstance(ctx.body.get("gameMode"), str) and ctx.body["gameMode"]:
            party["gameMode"] = ctx.body["gameMode"]
        if isinstance(ctx.body.get("isPublic"), bool):
            party["isPublic"] = ctx.body["isPublic"]
        if isinstance(ctx.body.get("maxSize"), int) and 1 <= ctx.body["maxSize"] <= 8:
            party["maxSize"] = ctx.body["maxSize"]
        STATE["parties"][party["id"]] = party
        STATE["member_of"][sub] = party["id"]
    log(f"  PARTY create {party['id'][:8]} by {sub[:8]}")
    return 200, party_obj(party)


def h_party_me(ctx: Ctx, m):
    return 200, party_obj(get_or_create_solo_party(ctx.sub))


def h_party_get(ctx: Ctx, m):
    pid = unquote(m.group(1))
    with STATE_LOCK:
        party = STATE["parties"].get(pid)
    if party is None:
        return err(404, "PARTY_NOT_FOUND", "Party not found")
    return 200, party_obj(party)


def h_party_update(ctx: Ctx, m):
    pid = unquote(m.group(1))
    with STATE_LOCK:
        party = STATE["parties"].get(pid)
        if party is None:
            return err(404, "PARTY_NOT_FOUND", "Party not found")
        if party["leaderAccountId"] != ctx.sub:
            return err(403, "NOT_PARTY_LEADER", "Only leader can update party")
        changed = False
        for key in ("gameMode", "mapPreference"):
            if isinstance(ctx.body.get(key), str):
                party[key] = ctx.body[key]
                changed = True
        if isinstance(ctx.body.get("isPublic"), bool):
            party["isPublic"] = ctx.body["isPublic"]
            changed = True
        if isinstance(ctx.body.get("maxSize"), int) and 1 <= ctx.body["maxSize"] <= 8:
            party["maxSize"] = ctx.body["maxSize"]
            changed = True
    if not changed and not ctx.body:
        pass
    log(f"  PARTY update {pid[:8]} fields={list(ctx.body.keys())}")
    return 200, party_obj(party)


def h_party_leave(ctx: Ctx, m):
    pid = unquote(m.group(1))
    with STATE_LOCK:
        party = STATE["parties"].get(pid)
        if party is None:
            return 200, {}
        if party["inQueue"]:
            st = STATE["matchmaking"].get(ctx.sub)
            tid = st.get("ticketId") if isinstance(st, dict) else None
            ticket = STATE["tickets"].get(tid) if tid else None
            if ticket is not None:
                mm_stop(ticket, "member_left")
            else:
                party["inQueue"] = False
        leave_party_internal(ctx.sub, party)
    log(f"  PARTY leave {pid[:8]} by {ctx.sub[:8]} -> 204")
    return 204, None


def h_party_ready(ctx: Ctx, m):
    pid = unquote(m.group(1))
    with STATE_LOCK:
        party = STATE["parties"].get(pid)
        if party is None:
            return err(404, "PARTY_NOT_FOUND", "Party not found")
        me = next((x for x in party["members"] if x["accountId"] == ctx.sub), None)
        if me is None:
            return err(404, "NOT_PARTICIPANT", "Party or member not found")
        if isinstance(ctx.body.get("isReady"), bool):
            me["isReady"] = ctx.body["isReady"]
        member = member_obj(party, me)
        subs = [x["accountId"] for x in party["members"]]
        ready_ids = [x["id"] for x in party["members"] if x["isReady"]]
        all_ready = all(x["isReady"] for x in party["members"])
    rt_event(subs, "party.member.ready.changed",
             {"partyId": pid, "memberId": member["id"], "accountId": ctx.sub,
              "userId": ctx.sub, "memberAccountId": ctx.sub,
              "username": member["username"], "isReady": member["isReady"],
              "member": member},
             source="social", scope="party", scope_id=pid)
    if all_ready:
        rt_event(subs, "party.ready",
                 {"partyId": pid, "memberIds": ready_ids},
                 source="social", scope="party", scope_id=pid)
    log(f"  PARTY ready {pid[:8]} {ctx.sub[:8]} -> {member['isReady']}")
    return 200, member


def h_party_kick(ctx: Ctx, m):
    pid = unquote(m.group(1))
    mid = unquote(m.group(2))
    with STATE_LOCK:
        party = STATE["parties"].get(pid)
        if party is None:
            return err(404, "PARTY_NOT_FOUND", "Party not found")
        if party["leaderAccountId"] != ctx.sub:
            return err(403, "NOT_PARTY_LEADER", "Only leader can kick")
        victim = next((x for x in party["members"] if x["id"] == mid), None)
        if victim is None:
            return err(404, "MEMBER_NOT_FOUND", "Member not found")
        if victim["accountId"] == ctx.sub:
            return err(400, "INVALID_REQUEST", "Cannot kick yourself")
        vsub = victim["accountId"]
        party["members"].remove(victim)
        if STATE["member_of"].get(vsub) == pid:
            STATE["member_of"].pop(vsub, None)
        v_username = victim["username"]
        v_mid = victim["id"]
        subs = [x["accountId"] for x in party["members"]]
    rt_event([vsub], "party.member.kicked",
             {"partyId": pid, "accountId": vsub, "userId": vsub,
              "memberId": v_mid, "memberAccountId": vsub, "reason": "kicked"},
             source="social", scope="party", scope_id=pid)
    push_notification(vsub, "party.kicked", "Removed from party",
                      "You were removed from the party.",
                      data={"partyId": pid, "reason": "kicked"})
    rt_event(subs, "party.member.removed",
             {"partyId": pid, "accountId": vsub, "userId": vsub,
              "memberId": v_mid, "memberAccountId": vsub, "reason": "kicked"},
             source="social", scope="party", scope_id=pid)
    log(f"  PARTY kick {pid[:8]} {vsub[:8]} by {ctx.sub[:8]}")
    return 200, party_obj(party)


def h_party_invite(ctx: Ctx, m):
    pid = unquote(m.group(1))
    invitee = str(ctx.body.get("inviteeAccountId") or ctx.body.get("accountId") or "")
    with STATE_LOCK:
        party = STATE["parties"].get(pid)
        if party is None:
            return err(404, "PARTY_NOT_FOUND", "Party not found")
        if party["leaderAccountId"] != ctx.sub:
            return err(403, "NOT_PARTY_LEADER", "Only leader can invite")
        if not invitee:
            return err(400, "INVALID_REQUEST", "inviteeAccountId is required")
        invitee = ensure_account(invitee)["sub"]
        if invitee == ctx.sub:
            return err(400, "INVALID_REQUEST", "Cannot invite yourself")
        ipid = STATE["member_of"].get(invitee)
        iparty = STATE["parties"].get(ipid) if ipid else None
        if iparty is not None and (len(iparty["members"]) > 1 or iparty["inQueue"]):
            return err(409, "USER_ALREADY_IN_PARTY", "User already in a party")
        invite = {
            "inviteToken": str(uuid.uuid4()),
            "partyId": pid,
            "inviterAccountId": ctx.sub,
            "inviterUsername": display_name(ctx.sub),
            "inviteeAccountId": invitee,
            "expiresAt": iso_now(3600),
            "deliverUntil": iso_now(3600),
            "createdAt": iso_now(),
        }
        STATE["invites"][invite["inviteToken"]] = invite
    push_notification(invitee, "party.invite", "Party invitation",
                      f"{invite['inviterUsername']} invited you to their party.",
                      data={"partyId": pid, "inviteToken": invite["inviteToken"],
                            "inviterUsername": invite["inviterUsername"],
                            "inviterAccountId": ctx.sub,
                            "expiresAt": invite["expiresAt"],
                            "deliverUntil": invite["deliverUntil"]},
                      priority="high")
    log(f"  PARTY invite {pid[:8]} {ctx.sub[:8]} -> {invitee[:8]}")
    # The client's invite completion (sub_1466aa770) treats only 204 as
    # "Party invitation sent."; any other success status logs SendInvite failed.
    return 204, None


def h_party_invite_accept(ctx: Ctx, m):
    token = str(ctx.body.get("token") or "")
    if not token:
        return err(400, "INVALID_REQUEST", "Cannot accept an invite without an invite token")
    with STATE_LOCK:
        invite = STATE["invites"].get(token)
        if invite is None:
            return err(404, "INVITE_NOT_FOUND", "Invite not found")
        sub = ctx.sub
        ipid = STATE["member_of"].get(sub)
        iparty = STATE["parties"].get(ipid) if ipid else None
        if iparty is not None and (len(iparty["members"]) > 1 or iparty["inQueue"]):
            return err(409, "USER_ALREADY_IN_PARTY", "User already in a party")
        party = STATE["parties"].get(invite["partyId"])
        if party is None:
            STATE["invites"].pop(token, None)
            return err(404, "PARTY_NOT_FOUND", "Party not found")
        if len(party["members"]) >= party["maxSize"]:
            return err(409, "PARTY_FULL", "Party is full")
        # leaving a solo party behind is silent
        if iparty is not None and iparty["id"] != party["id"]:
            disband_party(iparty, "replaced", notify_members=False)
        member = new_member(party, sub, role="member", is_ready=False)
        party["members"].append(member)
        STATE["member_of"][sub] = party["id"]
        STATE["invites"].pop(token, None)
        subs = [x["accountId"] for x in party["members"]]
        pobj = party_obj(party)
        mobj = member_obj(party, member)
    rt_event(subs, "party.member.joined",
             {"partyId": party["id"], "accountId": sub, "userId": sub,
              "memberId": member["id"], "memberAccountId": sub,
              "username": member["username"], "member": mobj},
             source="social", scope="party", scope_id=party["id"])
    rt_event(subs, "party.invite.accepted",
             {"partyId": party["id"], "id": party["id"],
              "data": {"party": pobj}},
             source="social", scope="party", scope_id=party["id"])
    push_notification(party["leaderAccountId"], "party.invite.accept",
                      "Invitation accepted",
                      f"{member['username']} joined your party.",
                      data={"partyId": party["id"], "accountId": sub})
    log(f"  PARTY invite accept {party['id'][:8]} by {sub[:8]}")
    resp = dict(pobj)
    resp["party"] = pobj
    resp["member"] = mobj
    resp["inviteToken"] = token
    return 200, resp


def h_party_invites_pending(ctx: Ctx, m):
    """Tooling route (fake_peer): invites addressed to this account."""
    with STATE_LOCK:
        out = [dict(v) for v in STATE["invites"].values()
               if v.get("inviteeAccountId") == ctx.sub]
    return 200, out


def h_party_eos_presence(ctx: Ctx, m):
    """EOS presence attestation: request {"attestation"}; response must carry
    a parseable future "expiresAt" (sub_1466c7830 -> sub_1466c35b0), else
    the client logs "Private match presence failed: Stage=Presence"."""
    att = ctx.body.get("attestation") or ctx.body.get("Attestation")
    if not att:
        return err(400, "INVALID_REQUEST", "attestation is required")
    return 200, {"expiresAt": iso_now(3600), "expiresIn": 3600}


def puid_of(account_id: str) -> str:
    """32-hex PUID for an account. The client validates puid/hostPuid with
    iswxdigit + length 0x20 and compares hostPuid against the local player's
    EOS PUID (idToken.sub captured in h_attestation). Fallback: account GUID
    without dashes."""
    return STATE["puids"].get(account_id) or account_id.replace("-", "").lower()


def p2p_snapshot(pid: str, sess: dict, allowlist: bool = True) -> dict:
    """Host snapshot parsed by sub_1466db5a0 -> sub_1466dccd0.

    Checks: partyId == party id; sessionId a GUID; state == pending|ready;
    socketId and hostPuid 32 hex chars; expiresAt ISO datetime; allowlist is
    an array of {accountId, puid} with 2..5 entries matching party members.

    Guest snapshot handler (sub_1466c4400): when the response carries a
    non-null `allowlist` field it silently bails out (no ready confirmation,
    no observer notify).  The ready-confirm/notify path only runs when
    `allowlist` is absent or null, so only the host response includes it.
    """
    snap = {
        "partyId": pid,
        "sessionId": sess["sessionId"],
        "state": sess["state"],
        "socketId": sess["socketId"],
        "hostPuid": sess["hostPuid"],
        "expiresAt": sess["expiresAt"],
    }
    if allowlist:
        party = STATE["parties"].get(pid) or {}
        members = party.get("members") or []
        snap["allowlist"] = [{"accountId": m["accountId"], "puid": puid_of(m["accountId"])}
                             for m in members]
    return snap


def h_p2p_create(ctx: Ctx, m):
    pid = unquote(m.group(1))
    with STATE_LOCK:
        party = STATE["parties"].get(pid)
        if party is None:
            return err(404, "PARTY_NOT_FOUND", "Party not found")
        if ctx.sub not in [x["accountId"] for x in party["members"]]:
            return err(403, "not_participant", "Not a participant")
        existing = STATE["p2p"].get(pid)
        if existing:
            # Replace a dead session (host crashed / never confirmed ready /
            # stopped heartbeating) instead of permanently 409-ing the party.
            hb = existing.get("heartbeatAt") or existing.get("createdAt") or ""
            fresh = (existing.get("state") == "ready"
                     and bool(hb) and hb > iso_now(-45)
                     and existing.get("expiresAt", "") > iso_now())
            if fresh:
                return err(409, "P2P_PRECONDITION_FAILED", "A session already exists")
        leader = party["leaderAccountId"]
        sess = {
            "socketId": uuid.uuid4().hex,
            "sessionId": str(uuid.uuid4()),
            "hostPuid": puid_of(leader),
            "state": "pending",
            "expiresAt": iso_now(3600),
            "createdAt": iso_now(),
            "createdBy": ctx.sub,
        }
        STATE["p2p"][pid] = sess
        snap = p2p_snapshot(pid, sess)
    log(f"  P2P create {pid[:8]} by {ctx.sub[:8]} state=pending")
    # Guests learn about the session through the 12th party realtime event:
    # its handler (sub_1466c9030) reads payload partyId + sessionId (GUID),
    # then GETs /party/<pid>/p2p-session and checks the snapshot's state.
    emit_p2p_changed(pid, sess, exclude=ctx.sub)
    return 201, snap


def emit_p2p_changed(pid: str, sess: dict, exclude: str | None = None) -> None:
    """Broadcast party.p2p.session.changed to the other party members."""
    with STATE_LOCK:
        party = STATE["parties"].get(pid) or {}
        subs = [m["accountId"] for m in party.get("members") or []
                if m["accountId"] != exclude]
    if not subs:
        return
    rt_event(subs, "party.p2p.session.changed", {
        "partyId": pid,
        "sessionId": sess["sessionId"],
        "state": sess.get("state", "pending"),
        "socketId": sess["socketId"],
        "hostPuid": sess["hostPuid"],
        "expiresAt": sess["expiresAt"],
    }, source="social", scope="party", scope_id=pid)


def h_p2p_get(ctx: Ctx, m):
    """GET /party/<pid>/p2p-session[/<sid>] — guest snapshot fetch.

    The guest's sub_1466c4400 validates partyId, sessionId GUID, state
    ("ready" is required to confirm), socketId/hostPuid 32-hex, expiresAt
    datetime and the allowlist {accountId, puid} entries.
    """
    pid = unquote(m.group(1))
    sid = unquote(m.group(2)) if m.lastindex and m.lastindex >= 2 else None
    with STATE_LOCK:
        sess = STATE["p2p"].get(pid)
        if sess is None:
            return err(404, "P2P_NOT_FOUND", "No p2p session for this party")
        if sid is not None and sid != sess["sessionId"]:
            return err(404, "P2P_NOT_FOUND", "No such p2p session")
        if sess.get("expiresAt", "") < iso_now():
            sess["expiresAt"] = iso_now(3600)
        party = STATE["parties"].get(pid) or {}
        is_host = ctx.sub == sess.get("createdBy") or ctx.sub == party.get("leaderAccountId")
        snap = p2p_snapshot(pid, sess, allowlist=is_host)
    log(f"  P2P get {pid[:8]} sid={(sid or '-')[:8]} by {ctx.sub[:8]} state={sess['state']} host={is_host}")
    return 200, snap


def h_p2p_ready(ctx: Ctx, m):
    """Two-phase ready/heartbeat (sub_1466c8060):

    - First call (local state flag 0): only HTTP 204 means confirmed; any
      other success -> "Private host ready was not confirmed (HTTP 200)."
    - After that (flag 1) every call is a heartbeat: HTTP 200 with a body
      whose "expiresAt" parses as a datetime; a failure here closes the session.
    """
    pid = unquote(m.group(1))
    sid = unquote(m.group(2)) if m.lastindex and m.lastindex >= 2 else None
    first = False
    with STATE_LOCK:
        sess = STATE["p2p"].get(pid)
        if sess is None:
            return err(404, "P2P_NOT_FOUND", "No p2p session for this party")
        if sid is not None and sid != sess["sessionId"]:
            return err(404, "P2P_NOT_FOUND", "No such p2p session")
        sess["state"] = "ready"
        if not sess.get("readyAcked"):
            sess["readyAcked"] = True
            first = True
            log(f"  P2P ready {pid[:8]} by {ctx.sub[:8]} -> 204")
            snap = dict(sess)
        else:
            expires = iso_now(3600)
            sess["heartbeatAt"] = iso_now()
            log(f"  P2P ready heartbeat {pid[:8]} by {ctx.sub[:8]} -> 200")
    if first:
        # Now that the host confirmed ready, tell the guests so they fetch
        # the ready snapshot and connect over EOS P2P (hostPuid/socketId).
        emit_p2p_changed(pid, snap, exclude=ctx.sub)
        return 204, None
    return 200, {"expiresAt": expires}


def h_p2p_heartbeat(ctx: Ctx, m):
    """Ready-session heartbeat (sub_1466c8060 flag=1): 200 + parseable
    "expiresAt" datetime; anything else logs
    "Private host heartbeat was not confirmed (HTTP %d)." """
    pid = unquote(m.group(1))
    sid = unquote(m.group(2)) if m.lastindex and m.lastindex >= 2 else None
    with STATE_LOCK:
        sess = STATE["p2p"].get(pid)
        if sess is None:
            return err(404, "P2P_NOT_FOUND", "No p2p session for this party")
        if sid is not None and sid != sess["sessionId"]:
            return err(404, "P2P_NOT_FOUND", "No such p2p session")
        if sess.get("expiresAt", "") < iso_now():
            sess["expiresAt"] = iso_now(3600)
        sess["heartbeatAt"] = iso_now()
        expires = sess["expiresAt"]
    log(f"  P2P heartbeat {pid[:8]} by {ctx.sub[:8]} -> 200")
    return 200, {"expiresAt": expires}


def h_p2p_delete(ctx: Ctx, m):
    """DELETE /party/<pid>/p2p-session/<sid> — host closes the session.

    sub_1466c1080 only treats HTTP 204 (0xcc) as confirmed; anything else logs
    "Social did not confirm private session closure (HTTP %d). Continuing
    local exit." Always answer 204, drop the session and tell the guests.
    """
    pid = unquote(m.group(1))
    sid = unquote(m.group(2)) if m.lastindex and m.lastindex >= 2 else None
    closed = None
    with STATE_LOCK:
        sess = STATE["p2p"].get(pid)
        if sess is not None and (sid is None or sid == sess["sessionId"]):
            closed = dict(sess)
            closed["state"] = "closed"
            STATE["p2p"].pop(pid, None)
    log(f"  P2P delete {pid[:8]} by {ctx.sub[:8]} -> 204")
    if closed is not None:
        emit_p2p_changed(pid, closed, exclude=ctx.sub)
    return 204, None


def h_p2p_voice_tokens(ctx: Ctx, m):
    req = ctx.body if isinstance(ctx.body, dict) else {}
    return 200, {
        "roomId": str(req.get("roomKey") or "odin:p2p:local"),
        "requests": req.get("requests") or [],
        "tokens": [],
        "gatewayUrl": "",
        "userId": ctx.sub,
    }


def h_party_voice_token(ctx: Ctx, m):
    """Voice intentionally not hosted: empty object, throttled logging.

    The client's voice subsystem retries every ~2s; a plain {} keeps it idle
    without flooding backend.log.
    """
    log_throttled("voice", 100, "POST /party/voice-token -> {} (voice not hosted)")
    return 200, {}


def h_odin_gateway(ctx: Ctx, m):
    req = ctx.body if isinstance(ctx.body, dict) else {}
    rid = req.get("id", 1)
    method = req.get("method")
    log_throttled("voice", 100, f"POST /odin method={method} -> jsonrpc error (no SFU)")
    return 200, {
        "jsonrpc": "2.0",
        "id": rid,
        "error": {"code": -32000, "message": "voice is not hosted by the local backend"},
    }


# ---- matchmaking

def h_mm_modes(ctx: Ctx, m):
    return 200, {"modes": [dict(x) for x in MODES]}


def h_mm_start(ctx: Ctx, m):
    sub = ctx.sub
    mode_id = str(ctx.body.get("modeId") or ctx.body.get("mode") or "standard")
    party_id = str(ctx.body.get("partyId") or "") or None
    with STATE_LOCK:
        st = STATE["matchmaking"].get(sub)
        if isinstance(st, dict) and st.get("status") in MM_SEARCHING + ("MATCHED",):
            return err(409, "MATCHMAKING_ALREADY_IN_QUEUE", "Already in the queue")
        if party_id:
            party = STATE["parties"].get(party_id)
            if party is None:
                party = get_or_create_solo_party(sub)
                party_id = party["id"]
            if ctx.sub not in [x["accountId"] for x in party["members"]]:
                return err(403, "not_participant", "Not a party member")
            if party["inQueue"]:
                return err(409, "MATCHMAKING_ALREADY_IN_QUEUE", "Party already in the queue")
            subs = [x["accountId"] for x in party["members"]]
        else:
            subs = [sub]
    ticket = mm_start_queue(subs, mode_id, party_id, sub)
    log(f"  MM start {ticket['ticketId'][:8]} mode={mode_id} party={party_id or '-'} subs={len(subs)}")
    return 200, mm_status_obj(ticket, "SEARCHING")


def h_mm_status(ctx: Ctx, m):
    with STATE_LOCK:
        st = STATE["matchmaking"].get(ctx.sub)
        if isinstance(st, dict) and st.get("ticketId"):
            ticket = STATE["tickets"].get(st["ticketId"])
            if ticket is not None:
                return 200, mm_status_obj(ticket)
        if isinstance(st, dict) and st.get("status"):
            return 200, dict(st)
    return 200, {"status": "NOT_IN_QUEUE"}


def h_mm_cancel(ctx: Ctx, m):
    with STATE_LOCK:
        st = STATE["matchmaking"].get(ctx.sub)
        tid = st.get("ticketId") if isinstance(st, dict) else None
        ticket = STATE["tickets"].get(tid) if tid else None
        if ticket is None:
            return 200, {"status": "NOT_IN_QUEUE"}
        if ctx.sub not in ticket["subs"]:
            return 200, {"status": "NOT_IN_QUEUE"}
        mm_stop(ticket, "cancelled")
    log(f"  MM cancel {ctx.sub[:8]}")
    return 200, {"status": "CANCELLED", "ticketId": tid or ""}


def h_mm_accept(ctx: Ctx, m):
    match_id = unquote(m.group(1))
    with STATE_LOCK:
        ticket = None
        for t in STATE["tickets"].values():
            if t["matchId"] == match_id and ctx.sub in t["subs"]:
                ticket = t
                break
        if ticket is None or ticket["status"] not in ("MATCHED", "ACCEPTED"):
            return err(404, "MATCH_NOT_FOUND", "No such match for this account")
        if ctx.sub not in ticket["accepted"]:
            ticket["accepted"].append(ctx.sub)
        ticket["status"] = "ACCEPTED"
        total = len(ticket["subs"])
        count = len(ticket["accepted"])
        set_mm_for_subs(ticket["subs"], ticket, "ACCEPTED")
    log(f"  MM accept {match_id[:8]} {ctx.sub[:8]} ({count}/{total})")
    for s in ticket["subs"]:
        push_notification(
            s, "Matchmaking.Accept", "Match accepted",
            f"{count}/{total} players accepted.",
            data={"matchId": match_id, "acceptedCount": count,
                  "totalPlayers": total, "retryAfterSeconds": 0},
            source_service="account")
    return 200, {
        "accepted": True,
        "matchId": match_id,
        "ticketId": ticket["ticketId"],
        "status": "ACCEPTED",
        "acceptedCount": count,
        "totalPlayers": total,
        "retryAfterSeconds": 0,
        "connectionInfo": match_connection_info(ticket),
    }


def h_mm_decline(ctx: Ctx, m):
    match_id = unquote(m.group(1))
    with STATE_LOCK:
        ticket = None
        for t in STATE["tickets"].values():
            if t["matchId"] == match_id and ctx.sub in t["subs"]:
                ticket = t
                break
        if ticket is not None:
            mm_stop(ticket, "declined")
    log(f"  MM decline {match_id[:8]} {ctx.sub[:8]}")
    rt_event([ctx.sub], "match.declined",
             {"matchId": match_id, "reason": "declined"},
             source="matchmaking", scope="match", scope_id=match_id)
    return 200, {"declined": True, "matchId": match_id, "status": "CANCELLED"}


def h_mm_match_get(ctx: Ctx, m):
    match_id = unquote(m.group(1))
    with STATE_LOCK:
        for t in STATE["tickets"].values():
            if t["matchId"] == match_id:
                return 200, {
                    "matchId": match_id,
                    "ticketId": t["ticketId"],
                    "modeId": t["modeId"],
                    "status": t["status"],
                    "connectionInfo": match_connection_info(t),
                    "acceptedCount": len(t["accepted"]),
                    "totalPlayers": len(t["subs"]),
                }
    return err(404, "MATCH_NOT_FOUND", "Match not found")


def h_mm_queue_stats(ctx: Ctx, m):
    mode = unquote(m.group(1))
    with STATE_LOCK:
        n = sum(1 for t in STATE["tickets"].values() if t["status"] == "SEARCHING")
    return 200, {"gameMode": mode, "modeId": mode, "playersInQueue": n}


def h_mm_latency(ctx: Ctx, m):
    if isinstance(ctx.body, dict) and isinstance(ctx.body.get("latency"), dict):
        with STATE_LOCK:
            STATE["latency"] = dict(ctx.body["latency"])
    return 200, {}


def h_store_catalog(ctx: Ctx, m):
    return 200, {"featured": [], "categories": {}}


def h_debug_push(ctx: Ctx, m):
    """Tooling route: push a realtime event / notification / raw WS frame."""
    b = ctx.body
    subs = b.get("subs") or [ctx.sub]
    if b.get("raw") is not None:
        n = ws_send_to(subs, b["raw"])
        return 200, {"sent": n}
    if b.get("notification"):
        n = b["notification"]
        obj = push_notification(str(subs[0]), str(n.get("type") or ""),
                                str(n.get("title") or ""), str(n.get("body") or ""),
                                data=n.get("data") or {},
                                source_service=str(n.get("sourceService") or "social"),
                                priority=str(n.get("priority") or "normal"))
        return 200, {"sent": 1, "notification": obj}
    n = rt_event(subs, str(b.get("type") or ""), b.get("payload") or {},
                 source=str(b.get("source") or "social"),
                 scope=str(b.get("scope") or "party"),
                 scope_id=b.get("scopeId"))
    return 200, {"sent": n, "sessions": sorted({s.sub for s in STATE["ws"] if s.alive})}


def h_store_items(ctx: Ctx, m):
    return 200, []


def h_payment_packs(ctx: Ctx, m):
    return 200, {"purchasesDisabled": False, "message": "", "packs": []}


def h_payment_pending(ctx: Ctx, m):
    return 200, []


def h_wallet(ctx: Ctx, m):
    return 200, {}


def h_progress_all(ctx: Ctx, m):
    return 200, {}


ROUTE_TABLE = [
    # auth
    ("POST", re.compile(r"^/auth/(?:steam|playstation|xbox|epic)/(?:login|refresh)$"), h_login),
    ("POST", re.compile(r"^/auth/(?:steam|playstation|xbox|epic)/logout$"), h_logout),
    ("POST", re.compile(r"^/auth/eos/attestation$"), h_attestation),
    ("GET", re.compile(r"^/health/live$"), h_health),
    # economy / profile
    ("GET", re.compile(r"^/inventory$"), h_inventory),
    ("GET", re.compile(r"^/inventory/equipped$"), h_inventory_equipped),
    ("GET", re.compile(r"^/wallet$"), h_wallet),
    ("GET", re.compile(r"^/progress/all$"), h_progress_all),
    ("GET", re.compile(r"^/store/catalog$"), h_store_catalog),
    ("GET", re.compile(r"^/store/items$"), h_store_items),
    ("POST", re.compile(r"^/debug/push$"), h_debug_push),
    ("GET", re.compile(r"^/payments/packs$"), h_payment_packs),
    ("GET", re.compile(r"^/payments/pending$"), h_payment_pending),
    ("GET", re.compile(r"^/profiles/me/full$"), h_profile_me_full),
    ("POST", re.compile(r"^/profiles/me/friend-code/refresh$"), h_profile_code_refresh),
    ("GET", re.compile(r"^/profiles/resolve/by-code$"), h_profile_resolve),
    ("GET", re.compile(r"^/profiles/([^/]+)/summary$"), h_profile_summary),
    # notifications
    ("GET", re.compile(r"^/notifications$"), h_notifications),
    ("DELETE", re.compile(r"^/notifications$"), h_notifications_delete),
    # social
    ("POST", re.compile(r"^/social/me/reset$"), h_social_reset),
    ("GET", re.compile(r"^/friends/me$"), h_friends_me),
    ("GET", re.compile(r"^/friends/me/pending$"), h_friends_pending),
    ("GET", re.compile(r"^/friends/me/sent$"), h_friends_sent),
    ("POST", re.compile(r"^/friends/request$"), h_friend_request),
    ("GET", re.compile(r"^/friends/([^/]+)$"), h_friendship_get),
    ("DELETE", re.compile(r"^/friends/([^/]+)$"), h_friend_remove),
    ("POST", re.compile(r"^/friends/([^/]+)/accept$"), h_friend_accept),
    ("POST", re.compile(r"^/friends/([^/]+)/decline$"), h_friend_decline),
    # party
    ("POST", re.compile(r"^/party$"), h_party_create),
    ("GET", re.compile(r"^/party/me$"), h_party_me),
    ("POST", re.compile(r"^/party/me/eos-presence$"), h_party_eos_presence),
    ("PUT", re.compile(r"^/party/me/eos-presence$"), h_party_eos_presence),
    ("POST", re.compile(r"^/party/invites/accept$"), h_party_invite_accept),
    ("GET", re.compile(r"^/party/invites/pending$"), h_party_invites_pending),
    ("POST", re.compile(r"^/party/voice-token$"), h_party_voice_token),
    ("POST", re.compile(r"^/odin$"), h_odin_gateway),
    ("GET", re.compile(r"^/party/([^/]+)$"), h_party_get),
    ("PATCH", re.compile(r"^/party/([^/]+)$"), h_party_update),
    ("PUT", re.compile(r"^/party/([^/]+)$"), h_party_update),
    ("POST", re.compile(r"^/party/([^/]+)/leave$"), h_party_leave),
    ("POST", re.compile(r"^/party/([^/]+)/members/me$"), h_party_ready),
    ("DELETE", re.compile(r"^/party/([^/]+)/members/([^/]+)$"), h_party_kick),
    ("POST", re.compile(r"^/party/([^/]+)/invites$"), h_party_invite),
    ("POST", re.compile(r"^/party/([^/]+)/p2p-session$"), h_p2p_create),
    ("GET", re.compile(r"^/party/([^/]+)/p2p-session$"), h_p2p_get),
    ("GET", re.compile(r"^/party/([^/]+)/p2p-session/([^/]+)$"), h_p2p_get),
    ("POST", re.compile(r"^/party/([^/]+)/p2p-session/([^/]+)/ready$"), h_p2p_ready),
    ("DELETE", re.compile(r"^/party/([^/]+)/p2p-session/([^/]+)$"), h_p2p_delete),
("POST", re.compile(r"^/party/([^/]+)/p2p-session/([^/]+)/heartbeat$"), h_p2p_heartbeat),
("GET", re.compile(r"^/party/([^/]+)/p2p-session/([^/]+)/heartbeat$"), h_p2p_heartbeat),
    ("POST", re.compile(r"^/party/([^/]+)/p2p-session/([^/]+)/voice-tokens$"), h_p2p_voice_tokens),
    # matchmaking
    ("GET", re.compile(r"^/matchmaking/modes$"), h_mm_modes),
    ("POST", re.compile(r"^/matchmaking/start$"), h_mm_start),
    ("GET", re.compile(r"^/matchmaking/status$"), h_mm_status),
    ("POST", re.compile(r"^/matchmaking/cancel$"), h_mm_cancel),
    ("POST", re.compile(r"^/matchmaking/accept/([^/]+)$"), h_mm_accept),
    ("PUT", re.compile(r"^/matchmaking/accept/([^/]+)$"), h_mm_accept),
    ("POST", re.compile(r"^/matchmaking/decline/([^/]+)$"), h_mm_decline),
    ("PUT", re.compile(r"^/matchmaking/decline/([^/]+)$"), h_mm_decline),
    ("GET", re.compile(r"^/matchmaking/matches/([^/]+)$"), h_mm_match_get),
    ("GET", re.compile(r"^/matchmaking/queue/([^/]+)$"), h_mm_queue_stats),
    ("PUT", re.compile(r"^/matchmaking/latency$"), h_mm_latency),
    ("POST", re.compile(r"^/matchmaking/latency$"), h_mm_latency),
]


def dispatch(ctx: Ctx):
    for method, rx, fn in ROUTE_TABLE:
        if method != ctx.method:
            continue
        mo = rx.match(ctx.path)
        if mo:
            return fn(ctx, mo)
    if ctx.path.startswith("/health"):
        return 200, {"status": "ok", "code": 0}
    return None


# ---------------------------------------------------------------- websocket

def _read_exact(rfile, n: int):
    buf = b""
    while len(buf) < n:
        chunk = rfile.read(n - len(buf))
        if not chunk:
            return None
        buf += chunk
    return buf


def ws_broadcast(event: str, data: object) -> int:
    with STATE_LOCK:
        sessions = [s for s in STATE["ws"] if s.alive]
    payload = json.dumps({"event": event, "data": data}, separators=(",", ":")).encode("utf-8")
    for s in sessions:
        s.send_frame(0x1, payload)
    return len(sessions)


def _ws_pending_push(sess: WSSession) -> None:
    with STATE_LOCK:
        pending = [dict(n) for n in STATE["notifications"].get(sess.sub, []) if not n.get("delivered")]
        for n in pending:
            for stored in STATE["notifications"].get(sess.sub, []):
                if stored["id"] == n["id"]:
                    stored["delivered"] = True
    if not pending:
        return
    sess.send_json({"event": "notifications:pending", "data": pending})
    sess.send_json({"event": "notifications:pendingMeta",
                    "data": {"truncated": False, "sentCount": len(pending)}})
    log(f"  WS pending {len(pending)} notification(s) -> {sess.sub[:8]}")


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "BigfootLocalBackend/2.0"

    def log_message(self, fmt, *args):  # silence default stderr access log
        pass

    # -- plain HTTP ------------------------------------------------------

    def _handle(self, method: str) -> None:
        path, _, query_str = self.path.partition("?")
        if path == "/eos/puid" and method == "POST":
            PuidCtlHandler.do_POST(self)
            return
        auth = self.headers.get("Authorization") or ""

        if method == "GET" and path == "/ws/notifications":
            self._handle_ws(path, auth)
            return

        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else b""
        log(f"{method} {self.path}  auth={auth[:40]!r}  len={length}")
        if body:
            snippet = body[:2000].decode("utf-8", "replace")
            log(f"  body: {snippet}")

        query = parse_qs(query_str, keep_blank_values=True)
        parsed = None
        if body:
            try:
                parsed = json.loads(body.decode("utf-8"))
            except Exception:
                parsed = None
        ctx = Ctx(method, path, query, parsed, body, auth)
        result = dispatch(ctx)
        if result is None:
            # Unknown endpoint: answer 200 with an empty object so the client
            # keeps going, and record it so the route table can grow.
            status, payload = 200, {}
            log(f"  UNMAPPED {method} {path} -> {{}}")
        else:
            status, payload = result

        if method != "GET" and status < 400:
            save_state()
        raw = b"" if status == 204 or payload is None else json.dumps(payload, separators=(",", ":")).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Connection", "keep-alive")
        self.end_headers()
        self.wfile.write(raw)
        log(f"  -> {status} {raw[:300].decode('utf-8', 'replace')}")

    def do_GET(self): self._handle("GET")
    def do_POST(self): self._handle("POST")
    def do_PUT(self): self._handle("PUT")
    def do_DELETE(self): self._handle("DELETE")
    def do_PATCH(self): self._handle("PATCH")

    # -- websocket upgrade ----------------------------------------------

    def _handle_ws(self, path: str, auth: str) -> None:
        self.close_connection = True
        hdrs = {k.lower(): v for k, v in self.headers.items()}
        key = hdrs.get("sec-websocket-key", "")
        log(f"WS upgrade {self.path}  key={'yes' if key else 'NO'}")
        need_body = b""
        if not key or not auth:
            need_body = b'{"error":"missing websocket key or auth"}'
            head = ("HTTP/1.1 400 Bad Request\r\n"
                    "Content-Type: application/json\r\n"
                    f"Content-Length: {len(need_body)}\r\n"
                    "Connection: close\r\n\r\n").encode("ascii")
            try:
                self.wfile.write(head + need_body)
            except OSError:
                pass
            return

        accept = base64.b64encode(
            hashlib.sha1((key + WS_GUID).encode("ascii")).digest()).decode("ascii")
        lines = [
            "HTTP/1.1 101 Switching Protocols",
            "Upgrade: websocket",
            "Connection: Upgrade",
            f"Sec-WebSocket-Accept: {accept}",
        ]
        proto = hdrs.get("sec-websocket-protocol")
        if proto:
            # libwebsockets is picky if it asked for a subprotocol and none is chosen
            lines.append(f"Sec-WebSocket-Protocol: {proto.split(',')[0].strip()}")
        try:
            self.wfile.write(("\r\n".join(lines) + "\r\n\r\n").encode("ascii"))
        except OSError as e:
            log(f"  WS 101 write failed: {e}")
            return

        sub = sub_from_auth(auth)
        ensure_account(sub)
        sess = WSSession(self, sub)
        with STATE_LOCK:
            was_online = any(s.alive and s.sub == sub for s in STATE["ws"])
            STATE["ws"].append(sess)
            count = len(STATE["ws"])
        log(f"  WS connected sub={sub[:8]} clients={count}")
        try:
            sess.send_json({"event": "connection.established", "data": {}})
            _ws_pending_push(sess)
            if not was_online:
                broadcast_status(sub, "online")
            self._ws_loop(sess)
        except Exception as e:  # ssl errors, resets, malformed frames
            log(f"  WS error: {type(e).__name__}: {e}")
        finally:
            sess.alive = False
            with STATE_LOCK:
                if sess in STATE["ws"]:
                    STATE["ws"].remove(sess)
                count = len(STATE["ws"])
                still = any(s.alive and s.sub == sub for s in STATE["ws"])
            if not still:
                broadcast_status(sub, "offline")
            log(f"  WS closed sub={sub[:8]} clients={count}")

    def _ws_loop(self, sess: WSSession) -> None:
        rfile = self.rfile
        while sess.alive:
            hdr = _read_exact(rfile, 2)
            if hdr is None:
                log("  WS peer closed")
                break
            b1, b2 = hdr[0], hdr[1]
            fin = bool(b1 & 0x80)
            opcode = b1 & 0x0F
            masked = bool(b2 & 0x80)
            ln = b2 & 0x7F
            if ln == 126:
                ext = _read_exact(rfile, 2)
                if ext is None:
                    break
                ln = struct.unpack(">H", ext)[0]
            elif ln == 127:
                ext = _read_exact(rfile, 8)
                if ext is None:
                    break
                ln = struct.unpack(">Q", ext)[0]
            if ln > 4 * 1024 * 1024:
                log(f"  WS frame too large ({ln}), closing")
                break
            mask = None
            if masked:
                mask = _read_exact(rfile, 4)
                if mask is None:
                    break
            payload = _read_exact(rfile, ln) if ln else b""
            if payload is None:
                break
            if mask:
                payload = bytes(c ^ mask[i & 3] for i, c in enumerate(payload))

            if opcode == 0x8:  # close
                code = struct.unpack(">H", payload[:2])[0] if len(payload) >= 2 else 0
                reason = payload[2:].decode("utf-8", "replace")
                log(f"  WS close frame code={code} reason={reason!r}")
                sess.send_frame(0x8, payload[:2])
                break
            elif opcode == 0x9:  # ping control
                sess.send_frame(0xA, payload)
            elif opcode == 0xA:  # pong control
                pass
            elif opcode == 0x1:  # text
                text = payload.decode("utf-8", "replace").replace("\r\n", "").replace("\n", "")
                log(f"  WS recv ({len(payload)}): {text[:400]}")
                self._ws_on_message(sess, text)
            elif opcode == 0x0:
                pass
            else:
                log(f"  WS opcode={opcode} ({len(payload)} bytes) ignored")

    def _ws_on_message(self, sess: WSSession, text: str) -> None:
        try:
            msg = json.loads(text)
        except Exception:
            log("  WS bad JSON ignored")
            return
        if not isinstance(msg, dict):
            return
        ev = msg.get("event")
        data = msg.get("data")
        if not isinstance(data, dict):
            data = {}
        req = msg.get("requestId")

        if ev == "ping":
            reply = {"event": "pong", "data": {}}
            if req is not None:
                reply["requestId"] = req
            sess.send_json(reply)
        elif ev in ("room:join", "room:leave"):
            scope = str(data.get("scope") or "party")
            scope_id = str(data.get("scopeId") or "")
            if not scope_id:
                party = current_party(sess.sub)
                scope_id = party["id"] if party else ""
            key = (scope, scope_id)
            if ev == "room:join":
                sess.rooms.add(key)
            else:
                sess.rooms.discard(key)
            ack = {
                "requestId": req if isinstance(req, str) else "",
                "scope": scope,
                "scopeId": scope_id,
                "success": True,
            }
            reply = {"event": ev + ":ack", "data": ack}
            if req is not None:
                reply["requestId"] = req
            sess.send_json(reply)
        elif ev in ("pong", "ack", "room:join:ack", "room:leave:ack"):
            pass
        else:
            log(f"  WS unhandled event {ev!r} data={json.dumps(data)[:200]}")


# ---------------------------------------------------------------- certs

def ensure_certs() -> None:
    if CA_CERT.exists() and CA_KEY.exists() and SRV_CERT.exists() and SRV_KEY.exists():
        return

    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import NameOID

    CERT_DIR.mkdir(parents=True, exist_ok=True)
    log("generating local CA + server certificate")

    ca_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    ca_name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "BIGFOOT Local Backend CA")])
    ca = (
        x509.CertificateBuilder()
        .subject_name(ca_name)
        .issuer_name(ca_name)
        .public_key(ca_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(datetime.now(timezone.utc) - timedelta(days=1))
        .not_valid_after(datetime.now(timezone.utc) + timedelta(days=3650))
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .add_extension(
            x509.KeyUsage(
                digital_signature=True, content_commitment=False, key_encipherment=False,
                data_encipherment=False, key_agreement=False, key_cert_sign=True,
                crl_sign=True, encipher_only=False, decipher_only=False,
            ),
            critical=True,
        )
        .sign(ca_key, hashes.SHA256())
    )

    srv_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    san = x509.SubjectAlternativeName([
        x509.DNSName("auth.bigfoot-game.com"),
        x509.DNSName("*.bigfoot-game.com"),
        x509.DNSName("localhost"),
        x509.IPAddress(ipaddress.ip_address("127.0.0.1")),
    ])
    srv = (
        x509.CertificateBuilder()
        .subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "auth.bigfoot-game.com")]))
        .issuer_name(ca_name)
        .public_key(srv_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(datetime.now(timezone.utc) - timedelta(days=1))
        .not_valid_after(datetime.now(timezone.utc) + timedelta(days=825))
        .add_extension(san, critical=False)
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .add_extension(
            x509.ExtendedKeyUsage([x509.oid.ExtendedKeyUsageOID.SERVER_AUTH]),
            critical=False,
        )
        .sign(ca_key, hashes.SHA256())
    )

    CA_KEY.write_bytes(ca_key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.TraditionalOpenSSL,
        serialization.NoEncryption()))
    CA_CERT.write_bytes(ca.public_bytes(serialization.Encoding.PEM))
    SRV_KEY.write_bytes(srv_key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.TraditionalOpenSSL,
        serialization.NoEncryption()))
    SRV_CERT.write_bytes(srv.public_bytes(serialization.Encoding.PEM) + ca.public_bytes(serialization.Encoding.PEM))


def serve_tls(port: int, host: str) -> ThreadingHTTPServer:
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(certfile=str(SRV_CERT), keyfile=str(SRV_KEY))
    httpd = ThreadingHTTPServer((host, port), Handler)
    httpd.daemon_threads = True
    httpd.socket = ctx.wrap_socket(httpd.socket, server_side=True)
    return httpd


class PuidCtlHandler(BaseHTTPRequestHandler):
    """Plain-HTTP control endpoint for the injected OnlineFix.dll.

    The DLL reports the EOS ProductUserId it got from device-ID login so the
    backend can put every party member's real PUID into the p2p-session
    allowlist. The client's host-side admission (sub_1466e47e0) looks the
    joiner's EOS address up by raw PUID in that allowlist, so a fallback
    account-GUID placeholder for the guest means "Private match admission
    denied." Only listens on the backend host; LAN traffic, not internet.
    """
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        pass

    def _send(self, code: int, obj: dict) -> None:
        data = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/ping":
            return self._send(200, {"ok": True})
        return self._send(404, {"error": "not found"})

    def do_POST(self):
        if self.path != "/eos/puid":
            return self._send(404, {"error": "not found"})
        try:
            n = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(n) or b"{}")
        except Exception:
            return self._send(400, {"error": "bad json"})
        puid = str(body.get("puid") or "").lower()
        steamid = str(body.get("steamid") or "")
        if not re.fullmatch(r"[0-9a-f]{32}", puid):
            return self._send(400, {"error": "bad puid"})
        with STATE_LOCK:
            sub = STATE["steam_accounts"].get(steamid)
            if not sub:
                log(f"  EOS puid report for unknown steamid {steamid!r} puid={puid}")
                return self._send(404, {"error": "unknown steamid"})
            old = STATE["puids"].get(sub)
            STATE["puids"][sub] = puid
            if old != puid:
                save_state()
        log(f"  EOS puid report: steamid={steamid} account={sub[:8]} puid={puid}")
        return self._send(200, {"ok": True, "accountId": sub})


def serve_puid_ctl(port: int, host: str) -> ThreadingHTTPServer:
    httpd = ThreadingHTTPServer((host, port), PuidCtlHandler)
    httpd.daemon_threads = True
    return httpd


def main() -> int:
    import os
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default=os.environ.get("HOST", "0.0.0.0"))
    ap.add_argument("--ports", default=os.environ.get("PORT", "8443,443"),
                    help="comma separated TLS ports to bind (default 8443,443)")
    ap.add_argument("--ctl-port", type=int, default=int(os.environ.get("CTL_PORT", "8085")),
                    help="plain HTTP port for DLL PUID reports (0 disables, default 8085)")
    args = ap.parse_args()

    LOG_DIR.mkdir(parents=True, exist_ok=True)
    plain = os.environ.get("PLAIN", "").lower() in ("1", "true", "yes") or os.environ.get("RENDER") is not None
    if not plain:
        ensure_certs()
    load_state()

    if plain:
        port = int(os.environ.get("PORT", args.ports.split(",")[0].strip()))
        httpd = ThreadingHTTPServer((args.host, port), Handler)
        httpd.daemon_threads = True
        log(f"plain HTTP listening on http://{args.host}:{port} (render/plain mode)")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            log("shutting down")
        return 0

    servers = []
    for port_s in args.ports.split(","):
        port = int(port_s.strip())
        try:
            httpd = serve_tls(port, args.host)
        except OSError as e:
            log(f"port {port} unavailable: {e}")
            continue
        servers.append((port, httpd))

    if not servers:
        log("no ports bound, exiting")
        return 1

    for port, httpd in servers:
        threading.Thread(target=httpd.serve_forever, kwargs={"poll_interval": 0.5},
                         daemon=True, name=f"http-{port}").start()
    log(f"listening on https://{args.host}:" + ",".join(str(p) for p, _ in servers))
    if args.ctl_port:
        try:
            ctl = serve_puid_ctl(args.ctl_port, args.host)
            threading.Thread(target=ctl.serve_forever, kwargs={"poll_interval": 0.5},
                             daemon=True, name="puid-ctl").start()
            log(f"puid control on http://{args.host}:{args.ctl_port}/eos/puid")
        except OSError as e:
            log(f"puid control port {args.ctl_port} unavailable: {e}")
    log(f"identity: {identity()}")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        log("shutting down")
    return 0


if __name__ == "__main__":
    sys.exit(main())
