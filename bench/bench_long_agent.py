import json, os, sys, time, uuid
sys.path.insert(0, r"D:\AI-Models\halcyon-runtime")
import direct_bench as d
import psutil

name = sys.argv[1]
env_over = json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}
arg_over = json.loads(sys.argv[3]) if len(sys.argv) > 3 else {}
cfg = json.load(open(r"D:\AI-Models\halcyon-runtime\halcyon-fixed.json", encoding="utf-8"))
args = list(cfg["args"])
# isolate conversation disk cache per run so earlier runs cannot pollute reuse
for i,a in enumerate(args):
    if a == "--conversation-cache-disk-dir" and i+1 < len(args):
        args[i+1] = r"D:/AI-Models/halcyon-runtime/conv-cache-bench-" + name
for k, v in arg_over.items():
    if k in args:
        if v is None:
            args = [a for i, a in enumerate(args) if a != k and not (i > 0 and args[i - 1] == k)]
        else:
            args[args.index(k) + 1] = str(v)
    elif v is not None:
        args += [k, str(v)]
env = dict(cfg.get("env") or {})
for k, v in env_over.items():
    if v is None:
        env.pop(k, None)
    else:
        env[k] = str(v)

d.kill_stray_engines()
print(f"=== LONG AGENT {name} env_over={env_over} arg_over={arg_over}", flush=True)
print("mem before:", psutil.virtual_memory().available // (1024 * 1024), "MiB avail", flush=True)
eng = d.DirectEngine(f"long_{name}", args, env)
res = {"name": name, "env_over": env_over, "arg_over": arg_over, "tests": {}}


def agg_trace(traces):
    out = None
    for t in traces:
        try:
            j = json.loads(t.split(" ", 1)[1])
        except Exception:
            continue
        if j.get("kind") == "request_done":
            out = {k: j.get(k) for k in ("dur_ms", "cpu_ms", "route_wait_ms", "stage_wait_ms", "gpu_experts",
                                         "cpu_experts", "swapped_experts", "htod_bytes", "htod_count",
                                         "prompt_ms", "decode_ms", "generated", "drafts_offered", "drafts_accepted",
                                         "reused", "prompt_read", "prompt_tokens")}
    return out


def run(label, messages, effort, max_new, timeout=240):
    eng.traces.clear()
    ids = d.render_ids(messages, effort)
    r = eng.run_gen(label, ids, max_new, temp=1.0, seed=42, timeout=timeout)
    r["trace_done"] = agg_trace(eng.traces)
    res["tests"][label] = r
    print("  TRACE:", json.dumps(r["trace_done"], ensure_ascii=False), flush=True)
    print("  MEM avail:", psutil.virtual_memory().available // (1024 * 1024), "MiB", flush=True)
    return r


try:
    if not eng.wait_ready(180):
        raise SystemExit("NOT READY")
    for ln in open(eng.elog_path, encoding="utf-8", errors="replace"):
        if any(k in ln for k in ("VRAM pool", "pinned mirror", "loaded in", "Leviathan", "MTP window")):
            print("  LOG:", ln.strip()[:260], flush=True)
    ids0 = d.render_ids([{"role": "user", "content": "Say hello in one short sentence."}], "off")
    eng.run_gen("warmup", ids0, 32, temp=0.0, timeout=90)

    sys_prompt = ("You are a senior software engineer working as an autonomous coding agent. "
                  "Think through design, edge cases and correctness before writing code. "
                  "Produce complete, runnable, well-structured code with no placeholders.")
    task = ("Design and implement a self-contained Python 3.11 module `taskledger` for durable task queues on SQLite. "
            "It must support: (1) transactional enqueue/dequeue with visibility timeouts and priorities plus fair scheduling; "
            "(2) exponential backoff retries with max attempts, jitter and dead-lettering; (3) lease heartbeats, crash recovery "
            "and idempotent completion using fencing tokens; (4) worker-pool helper with graceful shutdown, concurrency limits "
            "and per-queue rate limiting; (5) migrations, WAL tuning, indexes and thread-safe connections; "
            "(6) a CLI to enqueue, run workers, inspect and requeue dead letters. "
            "Explain key design decisions briefly, then output the full module. Target about 900-1300 tokens.")
    m1 = [{"role": "system", "content": sys_prompt}, {"role": "user", "content": task}]
    r1 = run("T1_agent_think", m1, "xhigh", 1000)

    if os.environ.get("BENCH_QUICK") == "1":
        print("quick mode: skipping T2", flush=True)
        raise SystemExit(0)
    # Long-context coding continuation with real project-style source context (~16k tokens).
    ctx = "\n".join(d.build_32k_context().split("\n\n")[:180])
    m2 = [{"role": "system", "content": sys_prompt},
          {"role": "user", "content": "Here is an existing codebase module for review:\n\n" + ctx + "\n\nRefactor it: add strict validation, structured error handling, and unit tests. Output the revised code and concise notes."}]
    r2 = run("T2_16k_cold_think", m2, "xhigh", 600)

    m3 = m2 + [{"role": "assistant", "content": "I reviewed the module and will refactor validation, error handling and tests."},
               {"role": "user", "content": f"Continue with the implementation of the first three files. (turn {uuid.uuid4().hex[:6]})"}]
    res["avail_mb_end"] = psutil.virtual_memory().available // (1024 * 1024)
finally:
    eng.close()
    d.kill_stray_engines()
    out = os.path.join(r"D:\AI-Models\halcyon-runtime\tune_results", f"long_{name}.json")
    json.dump(res, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("saved", out, flush=True)
