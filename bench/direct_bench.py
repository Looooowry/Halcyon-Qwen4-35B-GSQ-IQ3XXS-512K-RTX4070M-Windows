import json, os, queue, re, subprocess, sys, threading, time, uuid
from pathlib import Path

import jinja2
import psutil

SRC = r"D:\AI-Models\halcyon-src"
RT = r"D:\AI-Models\halcyon-runtime"
CUDA = r"D:\AI-Models\dev-tools\CUDA\v13.1"
EXE = SRC + r"\engine-poly\strata-poly.exe"
MODEL = r"D:\AI-Models\Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf"
PLE = r"D:\AI-Models\Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00002-of-00002.gguf"

sys.path.insert(0, SRC + r"\terminal")
sys.path.insert(0, SRC + r"\terminal\tools")
from serve.server import load_tokenizer  # noqa: E402

TOK = load_tokenizer(Path(r"D:\AI-Models\tokenizer"))
TEMPLATE_STR = open(SRC + r"\terminal\serve\chat_template.jinja", encoding="utf-8").read()
JENV = jinja2.Environment(trim_blocks=False, lstrip_blocks=False)


def render_ids(messages, effort="xhigh"):
    tpl = JENV.from_string(TEMPLATE_STR)
    if effort in (None, "off", "none"):
        txt = tpl.render(messages=messages, enable_thinking=False, add_generation_prompt=True)
    else:
        txt = tpl.render(messages=messages, enable_thinking=True, reasoning_effort=effort, add_generation_prompt=True)
    try:
        ids = TOK.encode(txt, add_special_tokens=False)
    except TypeError:
        ids = TOK.encode(txt)
    return list(ids)


def make_template_args():
    t = json.load(open(SRC + r"\examples\strata_turbo.example.json", encoding="utf-8"))
    a = list(t["args"])
    repl = {
        "lowbit/Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf": MODEL,
        "lowbit/Qwen4-35B-A3B-ngram-Q8_0.gguf": PLE,
        "lowbit/poly/profiles/qwen4exp-40x256.prof": SRC + "/terminal/data/profiles/qwen4exp-40x256.prof",
        "/path/to/models/draft_vocab.bin": SRC + "/terminal/data/draft_vocab.bin",
        "/path/to/qwen4-8g-turbo/runtime/conv-cache": RT + "/conv-cache",
    }
    a = [repl.get(x, x) for x in a]
    env = dict(t["env"])
    env["STRATA_PLE_CACHE_FILE"] = RT + "/ple-cache-q8.bin"
    return a, env


LINE_DONE = None


def parse_done(line):
    f = line.split()
    # DONE gen ptok prompt_ms decode_ms finish acc off reused hits lookups ram_blobs file_blobs file_mb prompt_read offloaded
    try:
        gen = int(f[1]); ptok = int(f[2]); pms = float(f[3]); dms = float(f[4])
        acc = int(f[6]) if len(f) > 6 else 0
        off = int(f[7]) if len(f) > 7 else 0
        reused = int(f[8]) if len(f) > 8 else 0
        hits = int(f[9]) if len(f) > 9 else 0
        lookups = int(f[10]) if len(f) > 10 else 0
        ram_blobs = int(f[11]) if len(f) > 11 else 0
        file_blobs = int(f[12]) if len(f) > 12 else 0
        file_mb = float(f[13]) if len(f) > 13 else 0.0
        prompt_read = int(f[14]) if len(f) > 14 else max(0, ptok - reused)
        offloaded = int(f[15]) if len(f) > 15 else 0
    except Exception:
        return None
    steps = max(1, gen - acc)
    vram_hit = round(100.0 * hits / lookups, 1) if lookups > 0 else None
    return {
        "gen": gen, "ptok": ptok, "reused": reused, "prompt_read": prompt_read,
        "prompt_ms": pms, "prefill_new_tok_s": round(prompt_read * 1000.0 / pms, 1) if pms > 0 else None,
        "decode_ms": dms, "decode_tok_s": round(gen * 1000.0 / dms, 1) if dms > 0 else None,
        "steps": steps, "ms_per_step": round(dms / steps, 1),
        "tokens_per_step": round(gen / steps, 2),
        "offered_per_step": round(off / steps, 2) if off else None,
        "draft_acc_pct": round(100.0 * acc / off, 1) if off else None,
        "vram_hit_pct": vram_hit, "ram_blobs": ram_blobs, "file_blobs": file_blobs,
        "file_mb": round(file_mb, 1), "offloaded": offloaded,
    }


def kill_stray_engines():
    for p in psutil.process_iter(["pid", "name"]):
        try:
            nm = (p.info["name"] or "").lower()
            if nm in ("strata-poly.exe", "strata-vision.exe"):
                p.kill()
        except Exception:
            pass
    time.sleep(2)


class DirectEngine:
    def __init__(self, name, args, env_over):
        self.name = name
        self.elog_path = os.path.join(RT, "logs", f"direct_{name}.stderr.log")
        self.q = queue.Queue()
        self.elf = open(self.elog_path, "w", encoding="utf-8")
        env = dict(os.environ, PYTHONUTF8="1", NO_PROXY="*")
        env["PATH"] = os.pathsep.join([
            SRC + r"\engine-poly", CUDA + r"\bin\x64", CUDA + r"\bin", CUDA + r"\nvvm\bin", env.get("PATH", "")
        ])
        env.update(env_over)
        cmd = [EXE, "--serve"] + list(args)
        print(f"[{name}] launching strata-poly directly...", flush=True)
        self.p = subprocess.Popen(cmd, cwd=SRC + r"\terminal", env=env,
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self.elf,
                                  text=True, encoding="utf-8", errors="replace", bufsize=1)

        self.traces = []
        self.lines = []

        def reader():
            try:
                for ln in self.p.stdout:
                    ln = ln.rstrip("\n")
                    if ln.startswith("TTRACE"):
                        self.traces.append(ln)
                    self.lines.append(ln)
                    self.q.put(ln)
            except Exception:
                pass
            self.q.put(None)

        self.rt = threading.Thread(target=reader, daemon=True)
        self.rt.start()

    def wait_ready(self, timeout=150):
        t0 = time.time()
        while time.time() - t0 < timeout:
            try:
                ln = self.q.get(timeout=2)
            except queue.Empty:
                if self.p.poll() is not None:
                    return False
                continue
            if ln is None:
                return False
            if ln.startswith("READY"):
                print(f"[{self.name}] engine READY in {time.time()-t0:.1f}s: {ln}", flush=True)
                return True
        return False

    def run_gen(self, label, ids, max_new, temp=1.0, top_p=0.95, top_k=20, seed=42, timeout=180):
        keys = f"temperature={temp} top_p={top_p} top_k={top_k} seed={seed}"
        prompt_ids = ",".join(str(int(x)) for x in ids)
        line = f"GEN {max_new} {keys} {prompt_ids}\n"
        t0 = time.time()
        try:
            self.p.stdin.write(line)
            self.p.stdin.flush()
        except Exception as e:
            print(f"  [{label}] write failed: {e}", flush=True)
            return None
        n_tok_lines = 0
        done_line = None
        first_t = None
        err = None
        while time.time() - t0 < timeout:
            rem = max(0.5, timeout - (time.time() - t0))
            try:
                ln = self.q.get(timeout=rem)
            except queue.Empty:
                err = f"timeout after {timeout}s"
                break
            if ln is None:
                err = "engine stdout closed (died)"
                break
            if ln.startswith("T ") or ln == "T":
                n_tok_lines += 1
                if first_t is None:
                    first_t = time.time() - t0
            elif ln.startswith("DONE"):
                done_line = ln
                break
            elif ln.startswith("ERR") or ln.startswith("FATAL"):
                err = ln[:140]
        wall = time.time() - t0
        if done_line:
            m = parse_done(done_line)
        else:
            m = {"error": err or "no DONE", "wall_s": round(wall, 1), "tok_lines": n_tok_lines}
        m["label"] = label
        m["wall_s"] = round(wall, 2)
        m["client_ttft_s"] = round(first_t, 3) if first_t is not None else None
        print(f"  [{label}] decode={m.get('decode_tok_s')} t/s | {m.get('tokens_per_step')} tok/step ({m.get('ms_per_step')} ms/step, offered {m.get('offered_per_step')}, acc {m.get('draft_acc_pct')}%) | VRAM命中={m.get('vram_hit_pct')}% | SSD专家读={m.get('file_mb')}MB file_blobs={m.get('file_blobs')} ram_blobs={m.get('ram_blobs')} offloaded={m.get('offloaded')} | prefill新读={m.get('prompt_read')}(reused {m.get('reused')}) {m.get('prefill_new_tok_s')} t/s ({(m.get('prompt_ms') or 0)/1000:.2f}s) ttft={m.get('client_ttft_s')}s err={m.get('error')}", flush=True)
        return m

    def close(self):
        try:
            self.p.stdin.write("QUIT\n")
            self.p.stdin.flush()
        except Exception:
            pass
        try:
            self.p.wait(timeout=30)
        except Exception:
            try:
                self.p.kill()
            except Exception:
                pass
        self.elf.close()
        # print key destructor / summary lines from stderr
        if os.path.exists(self.elog_path):
            print(f"[{self.name}] destructor / engine summary lines:", flush=True)
            for ln in open(self.elog_path, encoding="utf-8", errors="replace"):
                if any(k in ln for k in ("PLE table:", "graph", "pass-", "swap", "pinned mirror", "loaded in", "VRAM pool", "expert cache")):
                    s = ln.strip()
                    if len(s) < 260 and "C4819" not in s:
                        print("   ENG:", s, flush=True)


CODE_USER = ("Write a complete, self-contained HTML file implementing an interactive 3D particle galaxy using Three.js "
             "(from CDN), with orbit controls, additive glow, and a control panel for star count, spiral arms, rotation "
             "speed and color palette. Use write tool style output.")

THINK_USER = "Design a multi-agent coding system architecture. Think deeply about concurrency, memory and tool scheduling trade-offs."


def build_32k_context():
    parts = []
    for i in range(720):
        parts.append(
            f"// Module chunk {i}: utility pipeline for processing telemetry records in subsystem {i % 17}\n"
            f"def transform_record_{i}(record, options=None):\n"
            f"    cfg = options or {{}}\n"
            f"    scale = cfg.get('scale', {i+1})\n"
            f"    offset = cfg.get('offset', {i%7})\n"
            f"    if not isinstance(record, dict):\n"
            f"        raise ValueError('expected mapping for chunk {i}')\n"
            f"    total = sum(float(v) for v in record.values() if isinstance(v, (int, float)))\n"
            f"    return {{'id': {i}, 'norm': total * scale + offset, 'tag': record.get('tag', 'default')}}\n\n"
        )
    return "\n".join(parts)


def run_suite(name, args, env_over):
    kill_stray_engines()
    eng = DirectEngine(name, args, env_over)
    res = {"name": name, "tests": {}}
    try:
        if not eng.wait_ready(150):
            res["error"] = "not ready"
            return res
        # Warmup
        w_ids = render_ids([{"role": "user", "content": "Say hello in one sentence."}], "off")
        eng.run_gen("warmup", w_ids, 64, temp=0.0, timeout=90)

        # T1: write-like code task with thinking xhigh (official sampling) - fresh nonce to avoid prompt cache reuse
        nonce = uuid.uuid4().hex[:6]
        m1 = [{"role": "user", "content": CODE_USER + f" (session {nonce})"}]
        ids1 = render_ids(m1, "xhigh")
        res["tests"]["T1_code_xhigh"] = eng.run_gen("T1_code_xhigh(官方t1/xhigh)", ids1, 1200, temp=1.0, timeout=120)

        # T2: fresh non-thinking coding answer
        m2 = [{"role": "user", "content": THINK_USER + f" ({uuid.uuid4().hex[:5]})"}]
        ids2 = render_ids(m2, "xhigh")
        res["tests"]["T2_think_xhigh"] = eng.run_gen("T2_think_xhigh(官方t1/xhigh)", ids2, 800, temp=1.0, timeout=120)

        # T3: 32K context cold read then decode thinking
        ctx = build_32k_context() + f"\n// run tag {uuid.uuid4().hex[:8]}\n"
        m3 = [{"role": "user", "content": "Review this large codebase module:\n\n" + ctx + "\n\nWhat are the main correctness risks in these functions? Explain in detail."}]
        ids3 = render_ids(m3, "xhigh")
        print(f"  [T3 32K] prompt tokens ~{len(ids3)}", flush=True)
        r3 = eng.run_gen("T3_32K_cold_decode", ids3, 700, temp=1.0, timeout=180)
        res["tests"]["T3_32K_cold_decode"] = r3

        # T4: multi-turn continuation on same 32K context (high reuse, like agent task)
        m4 = m3 + [{"role": "assistant", "content": "The main risks are numeric overflow, missing key checks and inconsistent return types."},
                   {"role": "user", "content": "Now write a robust helper function in Python that batches these transforms safely and handles errors, plus explain your design."}]
        ids4 = render_ids(m4, "xhigh")
        r4 = eng.run_gen("T4_32K_reuse_decode", ids4, 900, temp=1.0, timeout=180)
        res["tests"]["T4_32K_reuse_decode"] = r4
        res["avail_ram_gb_end"] = round(psutil.virtual_memory().available / 1e9, 2)
        print(f"  end RAM available: {res['avail_ram_gb_end']} GB", flush=True)
    finally:
        eng.close()
        kill_stray_engines()
        json.dump(res, open(os.path.join(RT, "tune_results", f"direct_{name}.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    return res


if __name__ == "__main__":
    base_args, base_env = make_template_args()

    def variant_args(extra_mod=None, drop_flags=()):
        a = []
        skip_next = False
        val_flags = {"--vram-reserve-mib", "--threads", "--prompt-cache-every", "--prompt-cache", "--mtp-window",
                     "--max-context", "--expert-swaps", "--window", "--conversation-cache-mib"}
        for i, tok in enumerate(base_args):
            if skip_next:
                skip_next = False
                continue
            if tok in drop_flags:
                if tok in val_flags:
                    skip_next = True
                continue
            a.append(tok)
        if extra_mod:
            for k, v in extra_mod.items():
                if k in a and v is not None:
                    a[a.index(k) + 1] = str(v)
                elif v is not None:
                    a.extend([k, str(v)])
        return a

    summary = []

    # A0: exact official template verbatim (original lock_loop + spare slots + stochastic MTP)
    summary.append(run_suite("A0_official_exact", variant_args(), dict(base_env)))

    # A1: official template + Windows WDDM vram reserve 400 + mirror cap 7.2 GiB (original lock_loop active)
    a1_env = dict(base_env, STRATA_POLY_MIRROR_MAX_GIB="7.2", STRATA_POLY_LOCK_HEADROOM_MIB="1536")
    summary.append(run_suite("A1_official_win_mirror72", variant_args({"--vram-reserve-mib": "400"}), a1_env))

    # A2: A1 + Leviathan exact lossless + one-hot proposals (STOCHASTIC_MTP=0) with original lock_loop active
    a2_env = dict(a1_env, STRATA_POLY_LEVIATHAN="1", STRATA_POLY_STOCHASTIC_MTP="0")
    summary.append(run_suite("A2_official_lev_onehot", variant_args({"--vram-reserve-mib": "400"}), a2_env))

    json.dump(summary, open(os.path.join(RT, "tune_results", "direct_roundA.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("\nDIRECT ROUND A COMPLETE", flush=True)
