"""Fast paired benchmark for user-facing code + text tasks.
Usage: bench_fast.py NAME [env_over_json] [arg_over_json]
Runs warmup, code A1/A2 (500 tok), text T1/T2 (350 tok), prints compact table + trace cpu_ms.
"""
import json, os, sys
sys.path.insert(0, r"D:\AI-Models\halcyon-runtime")
import direct_bench as d

name = sys.argv[1]
env_over = json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}
arg_over = json.loads(sys.argv[3]) if len(sys.argv) > 3 else {}
cfg = json.load(open(r"D:\AI-Models\halcyon-runtime\halcyon-fixed.json", encoding="utf-8"))
args = list(cfg["args"])
for i, a in enumerate(args):
    if a == "--conversation-cache-disk-dir" and i + 1 < len(args):
        args[i + 1] = r"D:/AI-Models/halcyon-runtime/conv-cache-bench-" + name
for k, v in arg_over.items():
    if k in args:
        if v is None:
            args = [a for a in args if a != k]
        else:
            args[args.index(k) + 1] = str(v)
    elif v is not None:
        if v == "__flag__":
            args.append(k)
        else:
            args += [k, str(v)]
env = dict(cfg.get("env") or {})
for k, v in env_over.items():
    if v is None:
        env.pop(k, None)
    else:
        env[k] = str(v)

d.kill_stray_engines()
eng = d.DirectEngine("fast_" + name, args, env)
res = {"name": name, "env_over": env_over, "arg_over": arg_over, "tests": {}}


def trace_done():
    out = None
    for t in eng.traces:
        try:
            j = json.loads(t.split(" ", 1)[1])
        except Exception:
            continue
        if j.get("kind") == "request_done":
            out = {k: j.get(k) for k in ("dur_ms", "cpu_ms", "prompt_ms", "decode_ms", "generated",
                                         "drafts_offered", "drafts_accepted", "htod_bytes")}
    return out


def run(label, messages, effort, max_new):
    eng.traces.clear()
    ids = d.render_ids(messages, effort)
    r = eng.run_gen(label, ids, max_new, temp=1.0, seed=42, timeout=180)
    r["trace"] = trace_done()
    res["tests"][label] = r
    print(f"RESULT {name} {label} tok/s={r.get('decode_tok_s')} ms/step={r.get('ms_per_step')} tok/step={r.get('tokens_per_step')} acc={r.get('draft_acc_pct')} off/step={r.get('offered_per_step')} cpu_ms={r['trace'].get('cpu_ms') if r.get('trace') else None} prompt_ms={r.get('prompt_ms')}", flush=True)


try:
    if not eng.wait_ready(180):
        raise SystemExit("NOT READY")
    for ln in open(eng.elog_path, encoding="utf-8", errors="replace"):
        if any(k in ln for k in ("partial pinned mirror", "loaded in", "VRAM pool", "MTP window", "Leviathan")):
            print("  LOG:", ln.strip()[:200], flush=True)
    ids0 = d.render_ids([{"role": "user", "content": "Say hello in one short sentence."}], "off")
    eng.run_gen("warmup", ids0, 32, temp=0.0, timeout=90)

    sys_prompt = ("You are a senior software engineer working as an autonomous coding agent. "
                  "Think through design, edge cases and correctness before writing code.")
    task = ("Design and implement a self-contained Python 3.11 module `taskledger` for durable task queues on SQLite. "
            "Support transactional enqueue/dequeue with visibility timeouts and priorities, exponential backoff retries "
            "with jitter and dead-lettering, lease heartbeats, crash recovery and idempotent completion with fencing "
            "tokens, a worker-pool helper with graceful shutdown and per-queue rate limiting, migrations and WAL tuning, "
            "and a CLI. Explain key decisions briefly then output the full module.")
    code_msgs = [{"role": "system", "content": sys_prompt}, {"role": "user", "content": task}]
    run("code1", code_msgs, "off", 500)
    run("code2", code_msgs, "off", 500)
    text_msgs = [{"role": "user", "content": "请用中文写一篇约500字的散文，描写杭州西湖四季不同的景色，语言优美自然。"}]
    run("text1", text_msgs, "off", 350)
    run("text2", text_msgs, "off", 350)
finally:
    eng.close()
    d.kill_stray_engines()
    json.dump(res, open(rf"D:\AI-Models\halcyon-runtime\tune_results\fast_{name}.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    print("saved", name, flush=True)
