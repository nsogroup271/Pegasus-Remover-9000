# BIGFOOT local backend

A single-process stand-in for the game's online backend (`*.bigfoot-game.com`) for
BIGFOOT 6.0.3 | Build 3949. It serves HTTPS on **8443 and 443**, WebSocket
notifications on `/ws/notifications`, and a plain-HTTP control endpoint on **8085**
(`/eos/puid`, fed by the injected OnlineFix.dll), sharing one in-memory `STATE`
(persisted to `state.json`). Plain Python 3 standard library only (no pip installs).

```
backend/
  server.py        everything: TLS servers, REST routes, WS, state, matchmaking timers
  install.ps1      CA into game cacert.pem + Game.ini BackendSettings [+ bigfoot_backend.ini]
  certs/           ca.pem/ca.key, server.pem/server.key (generated on first run, CN=auth.bigfoot-game.com)
  identity.txt     account id of the machine running the backend (host account)
  state.json       accounts, friendships, parties, invites, notifications, puids, steam_accounts
  logs/backend.log every request/response, realtime pushes, P2P state, voice spam throttled
```

## Run

```powershell
# local only (same PC / testing)
C:\Windows\py.exe -3 backend\server.py

# host mode: friends' games connect over LAN / VPN / forwarded ports
C:\Windows\py.exe -3 backend\server.py --host 0.0.0.0

# custom ports (default "8443,443")
C:\Windows\py.exe -3 backend\server.py --host 0.0.0.0 --ports 8443,443
```

Options: `--host` (default `127.0.0.1`), `--ports` (default `8443,443`),
`--ctl-port` (default `8085`, `0` disables the PUID control endpoint).
Env: `BIGFOOT_MM_FOUND_DELAY` (seconds before a queued match becomes `MATCHED`,
default 4).

Firewall: inbound TCP 443, 8443 and 8085 must reach `python.exe`. The Windows prompt on
first bind creates the rule; `tools\setup_friend.ps1 -HostMode` adds/updates one named
`BIGFOOT local backend` covering all three ports.

## PUID control endpoint (TCP 8085)

`POST /eos/puid` with `{"steamid": "<steamid64>", "puid": "<32 hex>"}`. Each client's
injected DLL calls it a few seconds after EOS device-ID login (`EosBridge.cpp`,
`PuidReportThread`), retrying until the backend answers 200. The backend resolves the
SteamID through `state["steam_accounts"]` to the account id and stores
`state["puids"][accountId] = puid`. This is what makes the host's private-match
allowlist carry every member's **real** EOS ProductUserId.

Why it matters: the host's admission check (`sub_1466e47e0` in build 3949) strips the
`EOS:` prefix from the joiner's address and looks the raw PUID up in the allowlist map
that comes from the `p2p-session` snapshot. Only the party leader/host runs the
`/auth/eos/attestation` flow, so without this report the guest's allowlist entry fell
back to its account GUID (dashes stripped) and the host rejected the join with
`Private match admission denied.` The DLL reads the PUID straight out of the
`EOS_ProductUserId` handle (`{ wchar_t* data; int32 count; int32 max }`) because
calling `EOS_ProductUserId_ToString` off-thread crashes the SDK.

Restart after editing `server.py`: stop the process listening on 443/8443
(`Get-NetTCPConnection -LocalPort 443,8443 -State Listen | Stop-Process`), then start it
again. `python -m py_compile backend\server.py` first.

## How the game is pointed here

1. **DNS/connect redirect** — `OnlineFix.dll` (`OnlineFix-src\src\NetRedirect.cpp`)
   hooks `getaddrinfo`/`GetAddrInfoW`/`connect`/`WSAConnect`. Every
   `*.bigfoot-game.com` name resolves to `127.0.0.1`, or to the `server=` address from
   `bigfoot_backend.ini` (next to `OnlineFix.dll`, then next to the game exe) or the env
   var `BIGFOOT_BACKEND_HOST`. In remote mode, `127.0.0.1:443/8443` connects (the URLs
   written to `Game.ini`) are also remapped to the remote address; the URL/SNI host stays
   the same so the server certificate still validates.
   `bigfoot_backend.ini`:
   ```ini
   [backend]
   server=192.168.1.232
   ```
2. **TLS trust** — `backend\install.ps1` appends `certs\ca.pem` (marked
   `# BIGFOOT local backend CA`) to
   `<game>\Engine\Content\Certificates\ThirdParty\cacert.pem` (backup: `cacert.pem.orig`)
   and writes the `[/Script/BIGFOOT.BackendSettings]` URLs
   (`https://127.0.0.1:8443` / `wss://127.0.0.1:8443`) into
   `%LOCALAPPDATA%\BIGFOOT\Saved\Config\Windows\Game.ini`. The CA is deliberately **not**
   installed into the Windows root store. The server cert has SANs
   `auth.bigfoot-game.com`, `*.bigfoot-game.com`, `localhost`, `127.0.0.1`; it is
   regenerated on startup only if missing.
3. **Steam ticket** — `OnlineFix-src\src\TlsIntercept.cpp` also rewrites the game's
   PlayFab `LoginWithSteam` to `LoginWithCustomID` (not used by this backend, but kept).

EOS itself is **not** emulated: `OnlineFix-src\src\EosBridge.cpp` reroutes the game's
`EOS_Connect_Login` (Steam ticket) to anonymous device-ID auth on the real EOS SDK that
ships with the game, and patches the product-user↔Steam mapping check. Gameplay goes
through EOS P2P (LibRTC).

## Identity model (shared backend)

- **Account = SteamID64 from the login ticket.** `POST /auth/steam/login` carries a
  gbe_fork ticket; the SteamID64 is embedded little-endian at offset +12 (again at +64).
  `h_login` parses it and maps it to an account UUID:
  - the SteamID of the machine hosting the backend (read from
    `%APPDATA%\GSE Saves\settings\configs.user.ini`) keeps the `identity.txt` account
    (the host's profile/friend code);
  - every other SteamID gets a deterministic `uuid5("bigfoot-steam:<steamid>")`.
  Mapping is stored in `state["steam_accounts"]`. Each machine therefore needs its own
  emulator SteamID and persona name — `tools\setup_friend.ps1` creates/fixes
  `configs.user.ini` (`account_steamid`, `account_name`).
- Requests without a ticket (fake_peer, tools) use the Bearer JWT `sub`; requests
  without either fall back to `identity.txt`.
- **Friend codes** are derived from the account id (`default_code(sub)`); users can
  refresh via the game (`POST /profiles/me/friend-code/refresh`). Unknown well-formed
  codes resolve to virtual peer accounts (`uuid5("bigfoot-peer:<code>")`), so a single
  client can add a code that has no real client behind it.
- **PUID** = EOS ProductUserId (32 hex), captured from the EOS `idToken`'s `sub` on
  `POST /auth/eos/attestation` into `state["puids"][accountId]`. `hostPuid` in the P2P
  snapshot is the party leader's PUID; the client checks it against its own EOS PUID.
  Fallback if a peer never attested is the account UUID without dashes.
- **Realtime presence** = a live WebSocket session for that account.

## State

`state.json` keys: `accounts` (`sub`, `username`, `friendCode`, `friendCodeRevision`,
`createdAt`), `code_index`, `friendships` (pending/accepted/declined/removed request
records), `parties`, `member_of`, `invites` (by token), `notifications` (per account,
newest first), `puids`, `steam_accounts`, `latency`, plus volatile `p2p`, `matchmaking`
(`sub -> status`), `tickets` that are reset/cleared on startup. `ws` is never persisted.
Writes are atomic (`state.tmp` → `os.replace`). Delete `state.json` + `identity.txt` for
a completely fresh backend (new host account and friend code).

Timestamps are emitted as naive UTC (`YYYY-MM-DDTHH:MM:SS`): the client compares
realtime/notification timestamps against a UTC clock, and local-time (+8) timestamps get
dropped as stale.

## Routes (61)

Auth: `POST /auth/{steam|playstation|xbox|epic}/{login|refresh}`, `POST /auth/.../logout`,
`POST /auth/eos/attestation`, `GET /health/live`.

Economy/progress (stubs returning defaults): `GET /inventory`, `/inventory/equipped`,
`/wallet`, `/progress/all`, `/store/catalog`, `/store/items` (`[]`),
`/payments/packs`, `/payments/pending`.

Profile: `GET /profiles/me/full`, `POST /profiles/me/friend-code/refresh`,
`GET /profiles/resolve/by-code?code=`, `GET /profiles/<accountId>/summary`.

Notifications: `GET /notifications`, `DELETE /notifications`, `POST /debug/push`
(test helper).

Friends: `GET /friends/me`, `/friends/me/pending`, `/friends/me/sent`,
`POST /friends/request`, `GET /friends/<id>`, `DELETE /friends/<id>`,
`POST /friends/<id>/accept`, `POST /friends/<id>/decline`, `POST /social/me/reset`.

Party: `POST /party`, `GET /party/me`, `GET/PATCH/PUT /party/<pid>`,
`POST /party/<pid>/leave`, `POST /party/<pid>/members/me` (`isReady`),
`DELETE /party/<pid>/members/<accountId>`, `POST /party/<pid>/invites`,
`GET /party/invites/pending`, `POST /party/invites/accept`,
`POST|PUT /party/me/eos-presence` (returns `expiresAt`/`expiresIn`),
`POST /party/voice-token`, `POST /odin` (returns `{}`).

P2P session: `POST /party/<pid>/p2p-session` (create, 201 `state=pending`),
`GET /party/<pid>/p2p-session[/(<sid>)]`, `POST .../<sid>/ready` (first call → **204**,
later heartbeats → 200 `{"expiresAt": ...}`), `POST .../<sid>/heartbeat` (200),
`DELETE .../<sid>` (**204**, closes and notifies the party),
`POST .../<sid>/voice-tokens` (empty tokens).

Matchmaking: `GET /matchmaking/modes`, `POST /matchmaking/start`,
`GET /matchmaking/status`, `POST /matchmaking/cancel`, `POST /matchmaking/accept/<matchId>`,
`POST /matchmaking/decline/<matchId>`, `GET /matchmaking/matches/<matchId>`,
`GET /matchmaking/queue/<queueId>`, `PUT|POST /matchmaking/latency`.

Unmapped routes answer `200 {}` (or `[]` for list-looking paths) and log `UNMAPPED ...`
so missing endpoints are easy to spot in `backend.log`.

## Real-time events

WS endpoint `/ws/notifications` (WSS). Frames the client sends: `ping`
(`{"event":"ping","requestId":...}`), `room:join` (`scope: party`, `scopeId`),
etc. Frames the server sends: `{"event":"connection.established","data":{}}`,
`{"event":"notification:new","data":{...}}`, and
`{"event":"realtime:event","data":envelope}` where

```json
{"eventId":"...","type":"party.p2p.session.changed","schemaVersion":1,
 "scopeId":"<partyId>","source":"social","scope":"party",
 "timestamp":"2026-12-22T21:09:52","payload":{...}}
```

- `source` maps to a client bus queue: `profile`=0, `social`=1, `economy`=2,
  `matchmaking`=3, `notification`=4; `scope`: `account`|`party`|`match`.
- **All type names are lowercase** (the client's table in `.data` rva `0xb454a20`+
  lists 12 `party.*` events: invite.accepted, disbanded, leader.changed, member.joined,
  member.left, member.kicked, member.removed, member.ready.changed, ready,
  queue.started, queue.stopped, p2p.session.changed; plus `friend.*`, `queue.*`,
  `match.*`).
- `party.invite.received` is special: the envelope parser requires flat keys in the
  payload (`partyId`, `inviteToken`, `inviterUsername`, `inviterAccountId`, `expiresAt`,
  `deliverUntil`, both dates parseable and in the future).
- A party invite is also pushed as `notification:new` (`type: party.invite`, data with
  `partyId`, `inviteToken`, `inviterUsername`, `inviterAccountId`, `expiresAt`,
  `deliverUntil`), which is what the in-game notifications list shows.

## Private match (P2P) flow

1. Host (party leader) picks Custom → Expedition Classic → map. Client:
   `POST /party/<pid>/p2p-session` → backend creates `socketId` (32 hex),
   `sessionId` (UUID), `hostPuid`, `state: pending`, `expiresAt` (+1 h), and pushes
   `party.p2p.session.changed` to the other party members. A new create replaces a
   stale session instead of 409-ing; a fresh ready session (heartbeat within 45 s and
   unexpired) still gets 409 `P2P_PRECONDITION_FAILED`.
2. Host listener up → `POST .../<sid>/ready` → first call sets `state: ready` and emits
   `party.p2p.session.changed` (ready) **before** returning 204; then
   `POST .../<sid>/heartbeat` every ~30 s → 200 `{"expiresAt": ...}`.
3. Guest: realtime `party.p2p.session.changed` → `GET /party/<pid>/p2p-session/<sid>`
   (or without sid) → snapshot:
   `{"partyId","sessionId","state","socketId","hostPuid","expiresAt","allowlist":[{"accountId","puid"},...]}`
   → EOS P2P connect to hostPuid/socketId and admission via allowlist.
4. Timeout / exit: `DELETE .../<sid>` → 204 (anything else logs "Social did not confirm
   private session closure (HTTP %d)"), session removed, `state: closed` event sent to
   the party.

Server log lines to watch: `P2P create <pid> by <sub> state=pending`,
`P2P ready ... -> 204`, `P2P heartbeat ... -> 200`, `P2P delete ... -> 204`,
`RT party.p2p.session.changed scope=party/<pid> -> N session(s)`.

Voice chat is intentionally not hosted: `voice-tokens` answers with empty tokens
(logged throttled, first call + every 40th).

## Matchmaking

`/matchmaking/modes` returns the mode list (`standard` matchSize 8, maxPartySize 4,
allowRandomFill, ...). Starting a queue creates a ticket for the caller's party,
marks `STATE["matchmaking"][sub]` `SEARCHING`, and after `MATCH_FOUND_DELAY` seconds
switches to `MATCHED` with `matchId`, `acceptDeadline` (+30 s) and `connectionInfo`,
emitting realtime `match.found` (source `matchmaking`, scope `match`) and a
notification. `accept`/`decline` answer and transition the ticket; an expiry timer
cancels unaccepted matches. Queue/match realtime types the client understands:
`queue.joined`, `queue.left`, `queue.failed`, `queue.timeout`, `match.found`,
`match.ready`, `match.starting`, `match.declined`, `match.cancelled`, `match.failed`,
`match.expired`, `match.reconnect_revoked`, `match.completed`.

## Logs and debugging

- `backend\logs\backend.log`: request line (with a Bearer prefix), body for POST/PUT,
  `-> <status> <json>` (truncated), `RT ...`, `NOTIFY ...`, `P2P ...`, `UNMAPPED ...`.
- `tools\fake_peer.py --code TEST-0002 [--auto-friend] [--auto-party] listen`: mints
  its own JWTs with the backend secret (`sub = uuid5("bigfoot-peer:<code>")`), opens the
  WS, auto-accepts friend requests/party invites, and on `party.p2p.session.changed`
  GETs the snapshot and logs it. Other commands: `whoami friends request accept decline
  remove party party-create party-leave ready invite invites invite-accept mm-start
  mm-status mm-cancel mm-accept mm-decline listen`.
- Typical host-side loop: start backend, start fake_peer with `listen`, launch the game
  (`tools\launch_game.ps1`), in game Friends panel click the online friend → Invite;
  fake_peer auto-joins; `fake_peer ... ready true`; then PLAY → CUSTOM → EXPEDITION
  CLASSIC → map.

## Certificates

`ensure_certs()` creates `certs/ca.pem|ca.key` (10-year CA) and
`certs/server.pem|server.key` (CN `auth.bigfoot-game.com`, SANs
`auth.bigfoot-game.com`, `*.bigfoot-game.com`, `localhost`, `127.0.0.1`, using the
`cryptography` package if available). The CA is self-signed without an AKI extension,
which Python 3.13's strict verifier dislikes — `fake_peer.py` disables verification by
default; the game's own curl bundle accepts it. Regenerate certs by deleting
`certs/*.pem|*.key` and restarting, then re-run `backend\install.ps1` (new CA must be
appended; remove the old `# BIGFOOT local backend CA` block from the game's
`cacert.pem` first or restore `cacert.pem.orig`).
