# BIGFOOT online-fix 2023 loader — reverse engineering findings
Date: 2026-12-18. Target: OnlineFix64.dll (Online-Fix.Me, Nov 2023, BuildId 12663725)
against BIGFOOT build 27484175 (2026-12-17 update, UE5).

## Architecture of the fix stack
- `winmm.dll` (proxy, 512KB) -> loads `OnlineFix64.dll` (10.7MB)
- `OnlineFix64.dll` = Steam emulator (RTTI: OnlineFixInterface, OnlineFixSteamInterfaceImpl,
  client010, user019, ISteamUtils008, ugc014, ISteamInventory001) + cURL + OpenSSL
  (statically linked) + custom packer ("Self-protection")
- Packed layout: .text/.rdata/.data/.of0 raw-empty; all payload in .of2 (RWX), unpacked at load
- `EOSSDK-Win64-Shipping.dll` (8.5MB, "EOS Auth Wrapper" v1.0.1.0) = replacement EOS SDK,
  624 exports, full EOS C API + `OnlineFix` export + `src_*` (libsamplerate)
- Handshake: wrapper does GetModuleHandleA("OnlineFix64.dll") + resolves the loader's
  interface ("Failed to get OnlineFix interface." if absent)
- Data dir: C:\Users\Public\Documents\OnlineFix\509980\ (Saves, Stats)
- Steam WebAPI key baked in: 601537ADF3EFEFEEFE45CF7FD37A5C66 (GetSchemaForGame)

## The check (error 4)
- MessageBoxA text built at runtime in heap: "Self-protection failed.\nError code: 4"
- Box call site: loader RVA 0x7F011C; ExitProcess call: RVA 0x7F0122 (6 bytes later)
- Failure path: ~9128 instructions from box to ExitProcess
- Check inputs: reads at most the FIRST 4KB of the host process image
  (proven by zero-fill bisection on the real old exe: keep[0,4KB) passes, content
  beyond is irrelevant; append/mid-file-flip/time-stamp/checksum flips all pass)
- TimeDateStamp and CheckSum of the host are NOT checked
- ini [Hashes] are not plain SHA512 of any tested construction (salted or unrelated)
- hash[1337] in the ini gets rewritten on install; correlates with Steam's
  steamapprun_pipeline_cache in memory
- The check does NOT read the host file at check time (ETW: no file I/O in the window)
  -> reads the mapped image headers in memory

## Behavior under instrumentation
- Frida (any hooks): silent stall, no box, threads park
- NtProtectVirtualMemory tracing: stalls
- Single-step tracing from before unpack: ~500x slowdown, ring survives,
  check still reaches the box (no visible timing divergence)
- After box-skip + ExitProcess-skip: DllMain continues, then freezes itself
  (blocked call at loader RVA ~0x47B037 region, thread parks in UserRequest wait)
- Loader module stays in PEB list; LoadLibrary never returns; loader lock held

## Captured artifacts (this machine)
- Documents\bigfootfix\refold\              - reference copy of the working 2023 install
- eosharness\loader_mem.bin                 - full unpacked loader image (failing env, base 0x7FFFD3DD0000)
- eosharness\live_loader.bin                - unpacked loader from the WORKING live game
- eosharness\live_wrapper.bin               - unpacked EOS wrapper from the live game
- eosharness\livepriv_*.bin                 - loader/wrapper runtime heaps (interface, tokens)
- eosharness\fulltrace.bin                  - single-step ring of DllMain (partial)
- eosharness\conttrace.rip                  - failure-path continuation trace (11265 steps)
- eosharness\exe_scan\                      - export lists, EOS name diffs
- quarantine-2023fix\                       - pristine 2023 fix files

## Compatibility gaps for the 2026 build (beyond the check)
1. Steam emu interface era: loader implements utils008/user019/client010-era;
   the new UE5 exe requests SteamUtils010, SteamFriends017, SteamNetworkingSockets012,
   SteamNetworkingMessages002, STEAMAPPS008, SteamController008, SteamGameServer015...
2. EOS wrapper (2023 SDK ~1.15) missing 6 functions the new game imports:
   EOS_Connect_Logout, EOS_Sanctions_CreatePlayerSanctionAppeal, EOS_UI_SetToggleFriendsButton,
   EOS_UserInfo_BestDisplayName_Release, EOS_UserInfo_CopyBestDisplayName,
   EOS_UserInfo_CopyBestDisplayNameWithPlatform
   (a forwarding shim + 6 stubs would close this)
3. online-fix.me has no updated BIGFOOT fix (page untouched since 2023-11-24)

## Bypasses that WORK (runtime, via injected DLL + VEH + hardware breakpoints)
- DR0 on user32!MessageBoxA: skip the loader's box (fake IDOK return)
- DR1 on kernel32!ExitProcess: refuse the protection's suicide
- Result: loader stays loaded and alive, but its DllMain freezes itself afterwards;
  the fix never initializes. The check decision itself sits in VM-obfuscated code
  that needs a dedicated tracing/patching effort (see conttrace.rip as the entry point).

## Harness tooling (rebuildable)
- injector.exe: CreateProcess(suspended) + remote LoadLibrary(watcher dll) + resume
- watcher*.c: VEH + DR-based tracing/skipping variants (5..10 = progression)
- probe2log.py: staged loader/wrapper load with file logging
- rpmdump.py / fulldump.py / exedump.py: cross-process memory capture (no frida)
- ETW file-I/O capture: etw_capture2.ps1 (admin) -> cap2.csv

## The interface artery (phase-2 findings, 2026-12-18 later)
- The LOADER exports 60 functions at runtime (live export dir at RVA 0xDCCD08), including
  `OnlineFix` (RVA 0x5E0F0) and `CreateInterface` (RVA 0x5E2A0).
- The WRAPPER continuously calls `OnlineFix(ctx, self, 6, 13)` — 888,306 times in 75s
  (~12K/s, a blocking event pump). rcx = constant context ptr, rdx = the export's own
  address (callback registration), r8/r9 = 6/13 constants.
- `CreateInterface` is never called in a normal session — Steamworks emulation does not
  go through it (the loader patches the SteamAPI layer at load).
- The wrapper's thread lives INSIDE the OnlineFix pump; loader events (network packets,
  lobby events, identity) are delivered via the callback in rdx. The event vocabulary is
  the wrapper-side callback at that address (findable in live_wrapper.bin).
- C++ RTTI: OnlineFixInterface vtable found (64 slots, vftable RVA 0x234498, COL 0x2356E8,
  TD 0x29D940) — internal impl class, not the export-level contract.

## Continuation roadmap (for the next sessions)
Milestone A — map the pump protocol:
  - instrument the wrapper's callback (rdx target) in the WORKING pair; log event ids,
    payloads over a real game session (menu, lobby, in-game movement)
  - deliverable: the event vocabulary table
Milestone B — replacement loader skeleton:
  - clean OnlineFix64.dll exporting the same 60 exports; OnlineFix() pump backed by
    our own event queue; identity/session events synthesized locally
  - wrapper binds to it (no protection, no check)
Milestone C — transport:
  - LAN UDP transport behind the pump events (ZeroTier for internet; L2 broadcast works)
Milestone D — Steam layer for the new build:
  - gbe_fork (Goldberg fork) supports SDK 1.61 interfaces (SteamUtils010 etc.);
    deploy as Steamv161\Win64\steam_api64.dll replacement
Milestone E — EOS shim for the new build:
  - forwarding shim named EOSSDK-Win64-Shipping.dll: forward 618 exports to the 2023
    wrapper (renamed), implement the 6 missing functions locally
Milestone F — integrate on build 27484175 and iterate until multiplayer works.

## NEW-BUILD CLEAN LAUNCH TEST (2026-12-18, build 27484175)
Tested with ZERO fix files, real 2026 EOSSDK absent, Steam client running,
steam_appid.txt (509980) present — the dev ships it in the depot:

- The game BOOTS CLEANLY to the main menu. No fix, no loader, no error 4.
- "Failed to load EOSSDK... SDKHandle=nullptr" is handled GRACEFULLY (game continues).
- Steam layer: SteamAPI init OK, "Steam User is subscribed 1", OSS default = STEAM.
- The morning "error 4" was CAUSED by the 2023 fix files themselves (winmm ->
  OnlineFix64 -> self-protection dies on the new exe). Without them: no error.
- SOLO PLAY on the new build works with zero modifications.

## The new-build multiplayer wall
Login chain (from BIGFOOT.log):
  LogAuth: Login started: Platform=Steam
  LogAuthSteam: Error: Failed to request auth ticket!
  LogEosConnectLogin: Warning: EOS Connect authentication failed during Steam ticket request.
  LogAuth: Login failed: Reason=Failed to request Steam authentication ticket
  -> all OnlineServices subsystems (Party, Matchmaking, Friends, Inventory, Store,
     Wallet, Notification, Payment, Profile, Progression) stay NotStarted.

- Steam will not issue a valid auth ticket for an app the account does not own
  (steam_appid.txt covers API init, not ticket issuance).
- A faked ticket (Goldberg) would be rejected by Epic's EOS Connect servers.
- The new game's online layer is UE5 OnlineServices over EOS GS with TEN backend
  subsystems — an order of magnitude larger surface than the 2023 wrapper covered.

VERDICT (final, after the full bypass attempt):
The EOS Connect wall was CROSSED: Ran-Mewo/OnlineFix's EosBridge (built from source,
plus our added mapping hooks) logged the game into EOS as an anonymous Epic identity
("Successfully logged in as [Epic:1 000211ef...]") on Epic's real servers. A second
wall remained: the SDK's internal product-user <-> Steam mapping resolve
(FConnectClient::ResolveProductUserIdMappingPrivate) fails for anonymous users —
patched at EOSSDK+0x488EF1 (jle->nop, pattern FF 92 28 01 00 00 83 7D 17 01 7E 34) —
and the game STILL logged out, because the game's OWN backend (POST /auth/steam/login,
statically-linked OpenSSL) rejects any Steam ticket that Valve's backend did not issue
for a real license. Goldberg tickets fail. Injected-license tickets fail
("Invalid session ticket" from EOSAuth TokenGrant).

The game's own server is the ownership enforcement point. Client-side work cannot
cross a server-side license check. New-build co-op without buying = not achievable
by any file-level or injection-level fix. New-build SOLO works with zero modifications.

The complete working stack we built (preserved in this folder):
- OnlineFix.dll (built from Ran-Mewo/OnlineFix + our mapping-fabrication + mapping-
  resolve patch) — logs into EOS anonymously, gets an Epic identity
- gbe_fork steam_api64 (Steamv161 replacement) — makes the Steam ticket request
  succeed so the game reaches the EOS layer
- injector.exe + the watcher series — VEH/DR instrumentation that defeated the
  2023 loader's protection for analysis
The 2023 build + online-fix remains the only practical co-op path without ownership.




## BACKEND HOST IDENTIFIED (2026-12-20)
- POST /auth/steam/login -> Host: auth.bigfoot-game.com (the developer's own license server)
- Ticket validation happens THERE, server-side: any client-forged or injected-license
  ticket is rejected (401). Verified across: gbe_fork tickets, OST injected-license
  tickets, raw appid-trick runs.
- Client-side chain status at end of session:
  1. game boots clean (no fix)                     OK
  2. Steam layer via steam_appid.txt               OK (solo playable)
  3. gbe_fork fake ticket -> game proceeds         OK
  4. EOS anonymous device-ID login (OnlineFix hook) OK - Epic identity granted
  5. product-user mapping resolve                  PATCHED (EOSSDK+0x488EF1)
  6. game's own backend /auth/steam/login          BLOCKED - server-side license gate
- Tooling preserved: zword 0.2.3 (backend API RE), OnlineFix.dll v2 (EOS hooks +
  mapping fabrication + resolve patch), injector, full harness.

## 2026-12-21/22 — build 3949 online protocol (client `sub_1466xxxxx` cluster)

Offsets are RVAs in `BIGFOOT-Win64-Shipping.exe` (image base `0x140000000`).

### Realtime envelope
- WS frame: `{"event":"realtime:event","data":{...envelope...}}`; envelope keys:
  `eventId`, `type`, `schemaVersion`, `scopeId`, `source`, `scope`, `timestamp`,
  `payload`.
- `source` selects the client bus queue: `profile`=0, `social`=1, `economy`=2,
  `matchmaking`=3, `notification`=4. There is no `party` source — party events ride
  `source="social"`, `scope="party"`, `scopeId=<partyId>`.
- Type names are **lowercase** and match notification-style names. The party table
  lives in `.data` at rva `0xb454a20..0xb454ad8` (12 entries):
  `party.invite.accepted`, `party.disbanded`, `party.leader.changed`,
  `party.member.joined`, `party.member.left`, `party.member.kicked`,
  `party.member.removed`, `party.member.ready.changed`, `party.ready`,
  `party.queue.started`, `party.queue.stopped`, `party.p2p.session.changed`.
  (Dumped from the live process with `tools/readproc.py <pid> 0xb454a20:12`.)
- `party.invite.received` takes the envelope parser's special payload-meta path
  (`sub_1466d7220`): flat payload keys `partyId`, `inviteToken`, `inviterUsername`,
  `inviterAccountId`, `expiresAt`, `deliverUntil`; both dates must parse and be in the
  future. Invites are also delivered as `notification:new` with `type:"party.invite"`
  and the same data keys.
- Timestamps are compared against the client's UTC clock (`sub_141233db0` date
  parser → UTC ticks; party realtime high-water at subsystem+0x480). Naive UTC
  `YYYY-MM-DDTHH:MM:SS` is required; local (+8) timestamps are dropped as stale.

### Private match P2P session
- Guest trigger: realtime `party.p2p.session.changed` (12th party type).
  `sub_1462f02c0` at rva `0x62f036d` calls handler `sub_1466c9030`, which reads payload
  `partyId` + `sessionId` and GETs `/party/<pid>/p2p-session/<sid>`.
  - URL builder `sub_1466e64b0` (`/party/%s/p2p-session/%s`, `/ready`, `/heartbeat`);
  - snapshot parser `sub_1466c4400` → `sub_1466db5a0` → `sub_1466dccd0`.
- Snapshot validation: `partyId` == party id; `sessionId` a dashed GUID; `state` one
  of `pending|ready`; `socketId`/`hostPuid` exactly 32 hex chars (`iswxdigit`);
  `expiresAt` a parseable future datetime; `allowlist` array of
  `{accountId, puid}` with 2..5 entries matching party members. `hostPuid` is compared
  against the local player's EOS PUID (the `sub` claim of the EOS `idToken` posted to
  `/auth/eos/attestation`).
- Host create: `POST /party/<pid>/p2p-session` → 201 `state=pending`; listener up →
  `POST .../<sid>/ready`: **first call expects HTTP 204** (0xcc) — logged as
  "Social confirmed the private host is ready." — later heartbeat calls via `/ready`
  or `/heartbeat` return 200 `{"expiresAt": ...}`. Host runs a 120 s "waiting for
  players" timer; on exit it calls `DELETE .../<sid>` and only treats **HTTP 204**
  as confirmed (`sub_1466c1080`; else "Social did not confirm private session closure
  (HTTP %d). Continuing local exit."). `sub_1466c4620` is the runner called on close.
- Host startup validation strings: "Verified private host: the selected map is
  listening via EOS P2P.", "Private host startup failed: the pending session, map or
  EOS listener is invalid. Returning to menu.", "Private host %s was not confirmed
  (HTTP %d). Closing the local session."
- Voice: `POST .../<sid>/voice-tokens` is called ~every 2 s during the match; empty
  `requests` is accepted and the match continues ("Private match voice request
  rejected (HTTP %d)" only on errors). `voice-tokens` is skipped as a feature.
- No dedicated close/leave route exists beyond DELETE; party changes clear the
  session server-side.

### Matchmaking
- `GET /matchmaking/modes` → `{modes:[{modeId, id, name, displayName, matchSize,
  maxPartySize, allowRandomFill, ...}]}`.
- Match realtime types: `queue.joined`, `queue.left`, `queue.failed`, `queue.timeout`,
  `match.found`, `match.ready`, `match.starting`, `match.declined`, `match.cancelled`,
  `match.failed`, `match.expired`, `match.reconnect_revoked`, `match.completed`
  (`source="matchmaking"`, `scope="match"`). Status objects carry `ticketId`, `modeId`,
  `serverRegion`, `queuePosition`, `elapsedTime`, `estimatedWait`, and when matched
  `matchId`, `playerSessionId`, `acceptDeadline`.

### Login / identity (shared-backend work)
- `POST /auth/steam/login` (`auth.bigfoot-game.com`) body `{"ticket": "<hex>"}` — no
  Authorization header. The ticket is a gbe_fork `GetAuthTicketForWebApi` blob
  (114 bytes here): the 64-bit SteamID64 sits little-endian at offset **+12** and again
  at **+64** (e.g. `2d58ca33 01001001` = `0x0110000133CA582D` =
  `76561198829164589`, matching `%APPDATA%\GSE Saves\settings\configs.user.ini`
  `account_steamid`). Ticket bytes at +20/+40 are timestamps and +92/+100 is a random
  session id, so the ticket itself is not stable across launches — use the SteamID.
- EOS anonymous login: `idToken` `sub` = EOS ProductUserId (32 hex), stable per
  machine + EOS local storage. `EOS_Connect_Login` is rerouted to
  `CreateDeviceId("PC")` + `Login(DEVICEID_ACCESS_TOKEN)` in `EosBridge.cpp`.
- `NetRedirect.cpp` now supports a remote backend: `server=` in `bigfoot_backend.ini`
  (next to OnlineFix.dll, then next to the exe) or env `BIGFOOT_BACKEND_HOST`;
  `getaddrinfo` of `*.bigfoot-game.com` returns that address, and loopback connects on
  ports 443/8443 are remapped to it while the URL host (and cert SAN check) stays
  unchanged.

### Backend notes
- Paths like `/party/me/eos-presence` must return `{"expiresAt": iso_now(3600),
  "expiresIn": 3600}` or the client logs "Private match presence failed:
  Stage=Presence".
- Party invite `POST /party/<pid>/invites` expects **204** (only 204 is treated as
  "Party invitation sent"; any other 2xx logs send failure).
- Unknown routes: answer 200 `{}` (`[]` for `/store/items`) — every non-mapped route
  is logged as `UNMAPPED` so gaps are visible.
- Live verified end-to-end on 2026-12-22 with backend on `0.0.0.0` and the game
  redirected to `192.168.1.232`: login → friend online → party create/invite/accept
  → ready → Custom/Expedition Classic/Redwood → WAITING FOR PLAYERS 1/2, peer receives
  `party.p2p.session.changed` pending+ready and reads the snapshot; session delete
  answers 204.


## Private-match admission (`sub_1466e47e0`) and the PUID allowlist

Discovered 2026-12-23 while getting a real second client through PreLogin on Expedition
Classic. Guest EOS P2P connected and reached `Login request:
?PrivateSessionId=<sid>?Name=...`, then the host refused with `PreLogin failure:
Private match admission denied.` from `sub_1466e47e0` (called from the PreLogin
wrapper `sub_1466b0bc0` at `0x1466b0ed8`).

Record lookup: `sub_1466c2610(rcx)` returns the host's private-match record (at
`rcx+0x150`), which stores the session GUID FString at `+0x10`, host PUID FString at
`+0x30`, and the allowlist TMap at `+0x58` (element size 0x28: key FString at +0, value
FString at +0x10). Checks, in order:

1. `rdx` (session GUID) == record `+0x10`.
2. Record/subsystem state checks, plus `sub_1466d0240(record+0x30)` (host PUID valid).
3. The joining address string must start with `EOS:`.
4. The address must NOT equal the host's own PUID.
5. Strip `EOS:`, hash the raw PUID, look it up in the allowlist TMap at `record+0x58`.
6. `sub_1466cccf0(rcx, entry) == 0` and `sub_1466c0970(rcx+0x650, entry) == 0`.
7. Connection count below the cap (`*(u32*)(sub_1466c2d90(rcx)+0x88)`).

The allowlist is built from the `p2p-session` snapshot's `allowlist` array
(`[{"accountId","puid"}]`, one per party member). Before the fix the backend only
knew the host's PUID (captured in `/auth/eos/attestation` from the idToken `sub`); the
guest never attests, so `puid_of(guest)` fell back to the guest account GUID with
dashes removed and the allowlist map held `f3b7739bb2645a2a9648f7acbda2d4db` instead of
the guest's real EOS PUID. The host's lookup of `EOS:0002a94c...` missed and admission
returned 0.

Fix: `EosBridge.cpp` reports each client's own PUID after `EOS_Connect_Login` succeeds
via `POST http://<backend>:8085/eos/puid` (`{"steamid","puid"}`, plain HTTP, retried
until 200), and `server.py` stores it in `state["puids"][accountId]`. On the local
machine `PuidReportThread` reads the PUID directly from the `EOS_ProductUserId` handle
(`{ wchar_t* data; int32 count; int32 max }`); calling `EOS_ProductUserId_ToString`
from the worker thread crashed the SDK (`EXCEPTION_ACCESS_VIOLATION reading 0x40`).

Verified 2026-12-24 with two real clients (distinct emulator SteamIDs via the ticket
rewrite, distinct EOS PUIDs via `EOS_Connect_DeleteDeviceId("PC")`/`CreateDeviceId`):
host log `NotifyAcceptingConnection accepted from: EOS:<guestPuid>`,
`ConnectedCount=2 ExpectedCount=2`, `All expected players are connected`,
`Join succeeded`, guest `Welcomed by server` and `LoadMap(...Redwood_Map)`, both in the
match seeing each other as teammates (`@gse orca`) with the mission bar live for
several minutes.
