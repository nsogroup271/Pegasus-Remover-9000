import json, urllib.request, ssl
env = {"event": "realtime:event", "data": {"eventId": "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee", "type": "Party.Realtime.MemberJoined", "schemaVersion": 1, "scopeId": "ec94bde8-94a6-48ab-9080-badc458aa9db", "source": "social", "scope": "party", "timestamp": "2026-12-21T21:38:00"}}
body = json.dumps({"subs": ["9c4b6dc9-f973-4a19-bcf0-48993d04bc5b"], "raw": env}).encode()
c = ssl.create_default_context(); c.check_hostname=False; c.verify_mode=ssl.CERT_NONE
r = urllib.request.Request("https://127.0.0.1:8443/debug/push", data=body, method="POST", headers={"Content-Type":"application/json"})
print(urllib.request.urlopen(r, context=c).read().decode())
