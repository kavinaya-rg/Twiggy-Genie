import httpx

TOKEN = "PASTE_TOKEN"
body = {
    "jsonrpc": "2.0", "id": 1, "method": "initialize",
    "params": {"protocolVersion": "2025-03-26", "capabilities": {},
               "clientInfo": {"name": "debug", "version": "0"}},
}
headers = {
    "Content-Type": "application/json",
    "Accept": "application/json, text/event-stream",
    "Authorization": "Bearer " + TOKEN,
}
for url in ["http://localhost:8000/mcp", "http://localhost:8000/mcp/"]:
    r = httpx.post(url, json=body, headers=headers, follow_redirects=False)
    print(url, r.status_code)
    print(r.text[:500])
    print("-----")
