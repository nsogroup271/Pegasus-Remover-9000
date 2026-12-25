# BIGFOOT 6.0.3 (Build 3949) co-op — local backend fix

This is the current co-op setup for the **new (Dec 2026) build**. It replaces the old
"downgrade to the 2023 build" workaround. Nobody needs to own the game; nobody needs
Steam running.

How it works, in one paragraph: `OnlineFix.dll` (injected by `harness\injector.exe`)
logs the game into Epic's real EOS servers with an anonymous device identity, lets the
Steam emulator's ticket get past the game's login, and redirects everything addressed
to `*.bigfoot-game.com` to a local backend (`backend\server.py`). That backend fakes
profiles, friends, parties, realtime notifications, the private-match P2P session
handshake and matchmaking. Actual gameplay packets flow **peer-to-peer through EOS
(LibRTC relays)** — the backend only carries auth/social/party/session signalling, so
only the backend host needs a reachable address.

---

## 1. What everyone needs

- The same game install: **BIGFOOT 6.0.3 | Build 3949**
  (`...\steamapps\common\BigfootContent`).
- The `bigfootfix` folder (this folder): `OnlineFix.dll`, `backend\`,
  `harness\injector.exe`, `tools\`.
- The game's Steam emulator DLL already in place:
  `BigfootContent\Engine\Binaries\ThirdParty\Steamworks\Steamv161\Win64\steam_api64.dll`
  (gbe_fork, ~11 MB; original kept as `steam_api64.dll.orig`).
- One person (the **host**) runs the backend. Everybody's game talks to that one
  backend, so everybody sees the same friends/parties.

Ports used by the backend: **TCP 443 and TCP 8443** (TLS) plus **TCP 8085** (plain
HTTP PUID control endpoint the injected DLL reports to). Don't launch the game via
Steam — it won't have `OnlineFix.dll` injected and will hit the real backend and fail.

---

## 2. Host setup (one time)

1. Find the host's address that friends will use:
   - same house / LAN: the Wi-Fi/Ethernet IPv4, e.g. `192.168.1.232`
     (`Get-NetIPAddress -AddressFamily IPv4`);
   - over the internet: easiest is a virtual LAN — install **Tailscale** (or ZeroTier)
     on the host and every friend, use the host's `100.x.y.z` Tailscale IP. Otherwise
     port-forward TCP 443 and 8443 on the router to the host PC and use the public IP.
2. Run the setup script on the host with that address and `-HostMode`:

   ```powershell
   powershell -ExecutionPolicy Bypass -File tools\setup_friend.ps1 -BackendHost 192.168.1.232 -HostMode -PlayerName "YourName"
   ```

   It appends the local CA to the game's `cacert.pem`, writes the backend URLs in
   `%LOCALAPPDATA%\BIGFOOT\Saved\Config\Windows\Game.ini`, writes
   `bigfoot_backend.ini` (`server=<address>`) next to `OnlineFix.dll`, gives this
   machine its own emulator SteamID in `%APPDATA%\GSE Saves\settings\configs.user.ini`,
   and (with `-HostMode`, as admin) opens inbound TCP 443/8443/8085 in Windows Firewall.
   If the firewall rule fails, allow Python in the firewall prompt when the backend
   first starts.
3. Start the backend **on all interfaces** and leave the window open:

   ```powershell
   C:\Windows\py.exe -3 backend\server.py --host 0.0.0.0
   ```

   (`--host` defaults to `127.0.0.1`, which only works for a single-player local test.)
4. Launch the game:

   ```powershell
   powershell -ExecutionPolicy Bypass -File tools\launch_game.ps1
   ```

5. In the main menu, bottom bar → the friends icon (two people with a `+`) →
   Friends panel. Click **INVITE CODE** to reveal your Friend Code and give it to your
   friends, or search for theirs.

## 3. Friend setup (every other player)

1. Get this folder and the same build 3949 install. Run once as Administrator if
   Windows blocks it:

   ```powershell
   powershell -ExecutionPolicy Bypass -File tools\setup_friend.ps1 -BackendHost 192.168.1.232 -PlayerName "YourName"
   ```

   Use **the same `-BackendHost` value** the host used. The friend does not run
   `backend\server.py` and does not need `-HostMode`.
   If a friend previously used a different fix on this PC and ends up sharing an
   account with someone, re-run with `-NewSteamId` to get a fresh account and friend code.
2. Launch the game:

   ```powershell
   powershell -ExecutionPolicy Bypass -File tools\launch_game.ps1
   ```
3. Friends panel → search the host's Friend Code → add → the host clicks your name →
   **Invite** (this creates the host's party and the invite lands in your notifications;
   open the Friends panel / notification and accept). You should appear together in the
   party bar at the bottom of the main menu.

## 4. Playing together

1. Everyone is in the host's party (party bar shows both/more icons).
2. Host clicks **PLAY** → **CUSTOM** → **EXPEDITION CLASSIC** → map (e.g. **REDWOOD
   NATIONAL PARK**). The host sees **WAITING FOR PLAYERS** ("Character selection
   starts when everyone connects", 2:00 timer). Under the hood the backend creates the
   P2P session, marks it ready, and pushes `party.p2p.session.changed` to every party
   member. Each client's injected DLL reports its real EOS ProductUserId to the
   backend (`POST http://<host>:8085/eos/puid`) right after EOS device login, so the
   host's private-match allowlist carries every member's true PUID.
3. Guests' games receive that event, fetch the session snapshot
   (`GET /party/<id>/p2p-session/<sid>` — socketId, hostPuid, allowlist), and connect
   to the host over **EOS P2P**. Once everyone is in, character selection starts.
4. If the timer runs out, the host returns to the main menu; the backend closes the
   session cleanly (`DELETE .../p2p-session/<sid>` → 204).

Voice chat: not hosted. The backend answers the game's voice-token requests with empty
tokens; the game continues normally. Use Discord/Steam voice.

---

## 5. What is verified and what is not

Verified live on this machine (build 3949, game + REST/WS peer against the backend):

- login, profile, friends (online status, request/accept), presence
- party create / invite / accept / ready / leave
- PLAY → Custom → Expedition Classic → Redwood → host "WAITING FOR PLAYERS 1/2",
  120 s timer + heartbeat, clean timeout back to menu
- backend → peer realtime events: `friend.status.changed`,
  `party.member.joined`, `party.invite.accepted`, `party.member.ready.changed`,
  `party.ready`, `party.p2p.session.changed` (pending and ready) and the peer reading
  the full session snapshot (socketId, hostPuid, allowlist)
- the same flow with the game pointed at a **non-loopback address**
  (`bigfoot_backend.ini server=<LAN IP>`, backend on `0.0.0.0`), proving the remote
  friend path (`NetRedirect` + cert trust + login identity from the Steam ticket)

Verified live with **two real game clients** (two instances on one machine, distinct
emulator SteamIDs, distinct EOS PUIDs) playing Expedition Classic on Redwood_Map:
guest EOS P2P connect -> host admission accepted -> `ConnectedCount=2` / `All expected
players are connected` -> both clients in the match, cross-visible teammate, mission
timer running for several minutes with no disconnects.

Not verified here (needs a second real PC): the same flow across two separate machines
behind a LAN/Tailscale link (the backend reachability part was already tested with a
non-loopback address). If a guest stays on "Connecting" while the host shows
"WAITING FOR PLAYERS":

- both machines need working internet access to Epic's EOS relays (TCP/UDP 443 +
  UDP 3478–3479/49152+ outbound; EOS P2P is UDP with relay fallback), and a valid EOS
  login in the payload log (`device-id login OK`);
- check both games were started with `tools\launch_game.ps1` (DLL injected) and both
  `bigfoot_backend.ini` files name the same host;
- check the host and guest accounts are different (Friends panel should show two
  different names; if both PCs show the same friend code, re-run setup on one with
  `-NewSteamId`).

---

## 6. Troubleshooting

| Symptom | Check |
| --- | --- |
| Game says login failed / online subsystems never load | backend running with `--host 0.0.0.0`? `backend\logs\backend.log` should show `POST /auth/steam/login` followed by `login steamid=... -> account ...` and `WS connected`. |
| Friend can't reach the backend | From the friend PC: `Test-NetConnection <host> -Port 8443` must succeed. Same LAN → host IP + firewall rule `BIGFOOT local backend`. Over internet → use Tailscale/ZeroTier IP or port-forward 443+8443. |
| Friend logs in but is offline / a different account each launch | `bigfoot_backend.ini` missing or wrong on the friend PC (must sit next to `OnlineFix.dll` in the folder the injector loads). Payload log (`C:\Program Files (x86)\Steam\opensteamtool\payload\<pid>.log`) prints `NetRedirect: remote backend target ...`. |
| Two players show the same name / friend code | Both machines have the same Steam emulator SteamID. Run `setup_friend.ps1 -BackendHost <ip> -NewSteamId` on one of them. |
| "Private host ... not confirmed (HTTP 409)" or returns to menu | A stale session was still open; it now expires/replaces automatically on the next PLAY. Check `backend.log` for the p2p lines. |
| Host logs "Private match admission denied" / guest never joins | The host's allowlist lacks the guest's real EOS PUID. Check the guest payload log for `puid-report: ... status=200` and `backend.log` for `EOS puid report: steamid=... account=...`; if status is not 200, TCP 8085 to the host is blocked (firewall) or the guest's emulator SteamID isn't in the backend account table yet. |
| `puid-report` missing in payload log | The client is using an old `OnlineFix.dll`; rebuild with `build_onlinefix.cmd` and copy the new DLL. |
| Game updated itself past 3949 | The fix targets build 3949. Block updates in Steam (only update when launched) and launch via `tools\launch_game.ps1`; if the exe changed, re-check offsets. |
| Error 4 / `Self-protection failed` | That's the old 2023 `OnlineFix64.dll` / `winmm.dll` files. This fix uses none of them — make sure none are in `Bigfoot\Binaries\Win64`. |

Logs:
- backend: `backend\logs\backend.log` (every request, realtime pushes, P2P session state)
- injected DLL: `C:\Program Files (x86)\Steam\opensteamtool\payload\<game pid>.log`
- game: `%LOCALAPPDATA%\BIGFOOT\Saved\Logs\BIGFOOT.log` (timestamps are local +8h)
- persisted accounts/parties: `backend\state.json`

## 7. Files

| Path | Purpose |
| --- | --- |
| `backend\server.py` | local HTTPS + WSS backend (single process, ports 8443 + 443) |
| `backend\install.ps1` | CA + Game.ini + optional `bigfoot_backend.ini` writer |
| `tools\setup_friend.ps1` | one-shot host/friend setup (calls install.ps1, GSE identity, firewall) |
| `tools\launch_game.ps1` | starts the game with `OnlineFix.dll` injected |
| `tools\fake_peer.py` | REST/WS test client (acts as a second player) |
| `OnlineFix.dll` + `OnlineFix-src\` | injected bridge (EOS anon login, ticket redirect, NetRedirect) |
| `harness\injector.exe` | suspended-process DLL injector |
| `backend\README.md` | backend details, routes, state, dev notes |
| `RE_FINDINGS.md` | reverse-engineering notes for the client protocol |
