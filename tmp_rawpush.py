import json, datetime, urllib.request, ssl
now = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
exp = (now + datetime.timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%S")
deliv = (now + datetime.timedelta(hours=25)).strftime("%Y-%m-%dT%H:%M:%S")
peer = "33b1c54f-5097-5f30-a6e5-99e102553a43"
pid = "ec94bde8-94a6-48ab-9080-badc458aa9db"
env = {
  "event": "realtime:event",
  "data": {
    "eventId": "11111111-2222-3333-4444-555555555555",
    "type": "Party.Realtime.MemberLeft",
    "schemaVersion": 1,
    "scopeId": pid,
    "source": "social",
    "scope": "party",
    "timestamp": now.strftime("%Y-%m-%dT%H:%M:%S"),
    "payload": {
      "partyId": pid, "inviteToken": "tok-test-1234",
      "inviterUsername": "Ranger-TEST", "inviterAccountId": peer,
      "expiresAt": exp, "deliverUntil": deliv,
      "accountId": peer, "userId": peer, "memberId": peer, "memberAccountId": peer,
      "username": "Ranger-TEST"
    }
  }
}
body = json.dumps({"subs": ["9c4b6dc9-f973-4a19-bcf0-48993d04bc5b"], "raw": env}).encode()
c = ssl.create_default_context(); c.check_hostname=False; c.verify_mode=ssl.CERT_NONE
r = urllib.request.Request("https://127.0.0.1:8443/debug/push", data=body, method="POST", headers={"Content-Type":"application/json"})
print(urllib.request.urlopen(r, context=c).read().decode())
print("sent dates:", exp, deliv)
