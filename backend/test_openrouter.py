from app.config import get_settings
import urllib.request, urllib.error, json, sys
s=get_settings()
url=f"{s.openai_api_base.rstrip('/')}/embeddings"
payload=json.dumps({"model": s.embedding_model, "input":["hello world"]}).encode()
req=urllib.request.Request(url,data=payload, headers={
    "Authorization": f"Bearer {s.openai_api_key}",
    "Content-Type":"application/json",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "HTTP-Referer": "http://localhost:5173",
    "X-Title": "AI Knowledge Inbox",
})
try:
    with urllib.request.urlopen(req, timeout=30) as resp:
        body=resp.read().decode()
        print("STATUS", resp.status)
        print("URL", url)
        print("BODY", body[:2000])
except urllib.error.HTTPError as e:
    print("HTTPError", e.code)
    try:
        print(e.read().decode()[:2000])
    except Exception as ex:
        print("Error reading body", ex)
except Exception as ex:
    print("Exception", ex)
