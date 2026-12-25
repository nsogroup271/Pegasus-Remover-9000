import json, sys, urllib.request

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 13338

def call(name, args=None):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                       "params": {"name": name, "arguments": args or {}}}).encode()
    req = urllib.request.Request(f"http://127.0.0.1:{PORT}/mcp", data=body,
                                 headers={"Content-Type": "application/json"})
    r = urllib.request.urlopen(req, timeout=180)
    j = json.loads(r.read().decode())
    res = j.get("result", {})
    # MCP tool result: content[0].text
    out = []
    for c in res.get("content", []):
        if c.get("type") == "text":
            out.append(c["text"])
    return "\n".join(out) if out else json.dumps(res)[:2000]

if __name__ == "__main__":
    cmd = sys.argv[2] if len(sys.argv) > 2 else "health"
    if cmd == "health":
        print(call("server_health"))
    elif cmd == "findstr":
        pat = sys.argv[3]
        print(call("find_regex", {"pattern": pat, "is_text": True}))
    elif cmd == "search_text":
        pat = sys.argv[3]
        print(call("search_text", {"query": pat}))
    elif cmd == "decompile":
        tgt = sys.argv[3]
        print(call("decompile", {"target": tgt}))
    elif cmd == "xrefs":
        tgt = sys.argv[3]
        print(call("xrefs_to", {"target": tgt}))
    elif cmd == "raw":
        name = sys.argv[3]
        args = json.loads(sys.argv[4]) if len(sys.argv) > 4 else {}
        print(call(name, args))
