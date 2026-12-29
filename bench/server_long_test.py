import json, time, urllib.request, sys, os, re

BASE = "http://127.0.0.1:8081"
KEY = "local"
SRC = r"D:\AI-Models\halcyon-src"

def gather(files, budget):
    parts, total = [], 0
    for rel, off, length in files:
        p = os.path.join(SRC, rel)
        with open(p, "r", encoding="utf-8", errors="replace") as f:
            f.seek(off); txt = f.read(length)
        if not txt: continue
        parts.append(f"// FILE: {rel}\n" + txt); total += len(txt)
        if total >= budget: break
    return "\n".join(parts)

CTX = gather([
    ("engine/src/poly/main.cpp", 35000, 30000),
    ("terminal/serve/server_parts/http_api.py", 0, 25000),
    ("terminal/serve/web/monitor.js", 0, 15000),
    ("terminal/serve/structured.py", 0, 20000),
], 90000)

SYS = "You are a senior software engineer working as an autonomous coding agent. Think carefully, then write complete production-quality code."

def chat(messages, max_tokens, effort):
    body = {"model": "qwen4-35b", "messages": messages, "max_tokens": max_tokens, "temperature": 1.0}
    if effort: body["reasoning_effort"] = effort
    req = urllib.request.Request(BASE + "/v1/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", "Authorization": "Bearer " + KEY})
    t = time.time()
    r = urllib.request.urlopen(req, timeout=300).read().decode()
    wall = time.time() - t
    j = json.loads(r)
    msg = j["choices"][0]["message"]
    return wall, j.get("usage"), msg, j.get("timings")

m = [{"role": "system", "content": SYS},
     {"role": "user", "content": "Here is a codebase excerpt:\n\n" + CTX + "\n\nReview the architecture, identify the top correctness and concurrency risks, and propose a prioritized fix list."}]
wall, usage, msg, tim = chat(m, 400, "xhigh")
print("REQ1", round(wall, 2), usage, "timings", json.dumps(tim, ensure_ascii=False)[:300], flush=True)
ans = (msg.get("content") or "").strip() or "I reviewed the codebase and identified the main risks."
ans = ans[:4000]
m2 = m + [{"role": "assistant", "content": ans}, {"role": "user", "content": "Now implement the highest-priority fix in Python with unit tests. Output the full code only."}]
wall, usage, msg, tim = chat(m2, 500, "off")
print("REQ2", round(wall, 2), usage, "timings", json.dumps(tim, ensure_ascii=False)[:300], flush=True)
ans2 = (msg.get("content") or "").strip()[:4000] or "Implemented the fix."
m3 = m2 + [{"role": "assistant", "content": ans2}, {"role": "user", "content": "Add error handling and a CLI wrapper, then summarize the changes briefly."}]
wall, usage, msg, tim = chat(m3, 500, "off")
print("REQ3", round(wall, 2), usage, "timings", json.dumps(tim, ensure_ascii=False)[:300], flush=True)
