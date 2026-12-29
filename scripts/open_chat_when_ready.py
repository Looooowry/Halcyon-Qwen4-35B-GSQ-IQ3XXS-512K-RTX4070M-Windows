import time, urllib.request, os, sys
url = "http://127.0.0.1:8081/health"
for _ in range(90):
    try:
        req = urllib.request.Request(url, headers={"Authorization": "Bearer local"})
        with urllib.request.urlopen(req, timeout=3) as r:
            if r.status == 200:
                import json
                if json.loads(r.read().decode("utf-8", "ignore")).get("loaded", True) is not False:
                    break
    except Exception:
        pass
    time.sleep(2)
os.startfile("http://127.0.0.1:8081/chat")
