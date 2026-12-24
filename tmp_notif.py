import json, urllib.request, ssl
body = json.dumps({"subs": ["9c4b6dc9-f973-4a19-bcf0-48993d04bc5b"], "notification": {"title": "probe", "body": "ws probe", "type": "system.test"}}).encode()
c = ssl.create_default_context(); c.check_hostname=False; c.verify_mode=ssl.CERT_NONE
r = urllib.request.Request("https://127.0.0.1:8443/debug/push", data=body, method="POST", headers={"Content-Type":"application/json"})
print(urllib.request.urlopen(r, context=c).read().decode())
