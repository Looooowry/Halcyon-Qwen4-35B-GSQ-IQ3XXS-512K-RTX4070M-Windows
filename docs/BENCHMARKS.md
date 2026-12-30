# Benchmarks and measurements

All numbers below were measured on the target machine:

- RTX 4070 Laptop 8 GB (Windows WDDM reports about 6.9 GB usable)
- AMD Ryzen 7 8845H, 16 GB RAM
- Windows 11, CUDA 13.1
- Qwen4-35B-A3B GSQ-RCO IQ3_XXS, 512K NVFP4 KV
- Sampling: temperature 1.0, top_p 0.95, top_k 20, Leviathan exact rejection sampling

## 1. Real coding-agent session (authoritative)

Product: DeepSeek Harness, long multi-turn coding task, run on 2026-12-30 starting at 01:27 local time with `config/halcyon-fixed.json`.

| # | Prompt tokens | Reused | Generated | Decode time | Speed | Draft accepted | Notes |
|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | 11,158 | 0 | 5,906 | 101.94 s | 57.9 tok/s | 2,687 / 5,911 (45.5%) | long reasoning |
| 2 | 17,111 | 17,063 | 467 | 8.14 s | 57.3 tok/s | 285 / 463 (61.6%) | follow-up |
| 3 | 17,606 | 17,579 | 119 | 1.85 s | 64.2 tok/s | 74 / 99 (74.7%) | short turn |
| 4 | 11,166 | 0 | 7,682 | 95.08 s | 80.8 tok/s | 5,177 / 7,332 (70.6%) | coding output |
| 5 | 18,846 | 10,058 | 20,838 | 245.81 s | 84.8 tok/s | 14,440 / 20,279 (71.2%) | long generation |
| 6 | 39,732 | 18,432 | 107 | 2.06 s | 52.0 tok/s | 67 / 85 (78.8%) | 39K context |
| 7 | 39,853 | 39,838 | 231 | 4.24 s | 54.5 tok/s | 129 / 203 (63.5%) | 39K context |
| **Total** | — | — | **35,350** | **459.1 s** | **77.0 tok/s** | — | weighted decode average |

Additional accounting:

- Prompt read time across the 7 requests: **47.5 s**. Including prompt reads, 35,350 tokens / 506.6 s = **69.8 tok/s**.
- Monitor dashboard displayed **77 tok/s**, matching the weighted decode average.
- Chat header displayed **81 tok/s**; it uses a different sliding display window.

Previous configuration on the same harness: 12 requests, 33,065 generated tokens, 504.9 s decode = 65.5 tok/s (56.3 tok/s including 82.6 s prompt reads). The new configuration improved weighted decode speed by **+17.6%**.

Main changes responsible:

- `STRATA_POLY_STOCHASTIC_MTP=1` + `STRATA_POLY_LEVIATHAN=1`
- adaptive MTP window restored (removed `STRATA_SPEC_FIXED` and `STRATA_POLY_MTP_CUM=0`)
- decode checkpoints restored (`--prompt-cache-every 2048`, `--prompt-cache 4`, `--park-checkpoints 2`)

## 2. Direct-engine microbenchmarks

These runs bypass the Python server and drive `strata-poly` through the benchmark protocol. Single-seed runs have noticeable content variance because draft acceptance changes when tokens diverge, and Windows page-cache state changes load/CPU-expert latency. Use them as directional evidence, not exact guarantees.

| Case | Previous one-hot MTP (`B0`) | Fixed stochastic MTP (`B1`) | Upstream adaptive MTP + stochastic (`B10`) |
|---|---:|---:|---:|
| Short reasoning coding task, 1000 output tokens | 42.6 tok/s | **63.6 tok/s** | 57.4 tok/s |
| 25K-context coding task, 600 output tokens | 81.1 tok/s | 72.9 tok/s | **80.4 tok/s** |
| 25K decode step time | 57.8 ms/step | 61.4 ms/step | **41.0 ms/step** |

`B10` was chosen for the fixed configuration because real long coding-agent sessions contain many large-context follow-up turns, where the adaptive window kept step time low and matched or beat one-hot throughput while improving short reasoning substantially over the old one-hot setup.

Raw result files are in `bench/results/`.

## 3. Prompt reading bottleneck (PLE table)

The PLE / ngram table is a 20.3 GiB Q8_0 shard read on demand from SSD. Measured examples:

- 43,162-token cold prompt: **104.3 s** total prompt time at 414 tok/s, including **341,648 SSD reads (1.44 GB)** and **64.4 s** of `collect` wait in the PLE reader.
- After those rows are cached, a similar 25K prompt took about 15-20 s (1.3-1.6K tok/s).
- `STRATA_PLE_THREADS=24` did not improve the warmed case and is not enabled in the final config.

This affects time-to-first-token on novel long prompts and is the largest remaining prefill bottleneck.

## 4. Other experiments (not enabled)

| Experiment | Result |
|---|---|
| `STRATA_SPEC_FIXED_MAX=1` (force full 7-draft window) | Worse: 41.5 / 50.6 tok/s on the long benchmark; extra rejected drafts cost more than they gain |
| `STRATA_POLY_CARD_FAR=1` (GPU pulls cold experts from mirror) | Worse on this config; PCIe wait dominates |
| `STRATA_POLY_CPU_IQ8_MIN_M=1` | Worse: more CPU kernel work and lower acceptance |
| `--threads 12` | Mixed: one long-context run reached 79.6 tok/s, but short reasoning dropped; kept 8 |
| `STRATA_POLY_WIN_TRIM=0` | No clear gain, kept `1` |
| `code_v1.prof` retrained on long source context | 72.3 tok/s vs 72.9 baseline on the same test; kept `train1.prof` |
| Raise pinned mirror to 7.1 GiB | Direct test dropped to 52.7 / 54.1 tok/s because free RAM collapsed; kept 5.7 GiB |
| Dense `q4_k+head` / T-MAC cold LUT | Slower or not better; cold LUT cache was removed |

## 5. Gap to 100 tok/s

On Linux with the same class of hardware, the Halcyon author reports long-task averages around 104 tok/s. Their machine can keep all 10,496 experts in VRAM + locked RAM (about 4,390 in VRAM + 6,106 in RAM, roughly 7.1 GiB) and uses an 8 GiB zram swap device.

On this Windows machine:

- WDDM exposes only about 6.9 GB usable VRAM; the expert pool settles around 3,800-3,950 experts after the VRAM pressure guard.
- Only about 4,800-4,850 cold experts fit in the pinned RAM mirror safely; the rest depend on the OS page cache / SSD.
- CPU expert execution therefore takes close to half of decode step time on long-context work.
- Windows has no zram equivalent; the 16 GB physical RAM is shared with the OS and the coding harness.

Closing the rest of the gap requires making CPU experts faster (for example AVX-512 VNNI kernels for Zen 4, which this build does not use) or increasing expert coverage without starving the OS. Those are future work; this repository reports the measured 77.0 tok/s result honestly.

## 4. 2026-12-30 evening update: MTP draft temperature 0.6 and 6.3 GiB mirror

Current `config/halcyon-fixed.json` differs from the 77.0 tok/s configuration above by:
`STRATA_POLY_MTP_DRAW_TEMP=0.6` (was default 0.4), `STRATA_POLY_MIRROR_MAX_GIB=6.3` (was 5.7),
`STRATA_POLY_MIRROR_HEADROOM_MIB=1024` (new), and removal of `--draft-head-q4` (native zero-copy draft head;
VRAM experts 3,948 -> 4,051). Launch preflight (`scripts/preflight_ram.py`) requires >= 8.2 GiB free RAM;
6.8 GiB mirror experiments hung under 16 GB RAM and were rejected.

Paired fast benchmark (`bench/bench_fast.py`, fixed 5.5 GiB mirror for the temperature comparison):

| Draft temp | code1 | code2 | text1 | text2 | avg |
|---|---:|---:|---:|---:|---:|
| 0.4 (old) | 59.8 | 77.0 | 58.5 | 81.4 | 69.2 tok/s |
| 0.6 run A | 71.1 | 86.6 | 79.5 | 74.2 | 77.9 tok/s |
| 0.6 run B | 64.1 | 79.9 | 86.5 | 80.1 | 77.7 tok/s |
| 0.8 | 66.7 | 83.1 | 60.0 | 79.8 | 72.4 tok/s |

Final configuration (6.30 GiB mirror, 5,381 pinned cold experts, 4,051 VRAM experts):

- `bench_fast.py`: code 74.8 / 102.3 tok/s, Chinese prose 63.5 / 77.3 tok/s (first / second run, 500/350 tokens).
- `bench_long_agent.py`: T1 1000-token agent reasoning **82.0 tok/s** (was 66.1), draft acceptance 77.4% (was 44.4%);
  T2 25K cold prompt + 600 tokens **90.4 tok/s** (was 71.4), acceptance 93.1%, prompt read 15.6 s (was 17.1 s).

Why quality is unchanged: `STRATA_POLY_MTP_DRAW_TEMP` only sets `dctx.temperature` for the MTP draft-proposal
context (`main.cpp`). Target tokens are always verified by `Sampler::verify_leviathan` (`sampler.hpp`):
accept with probability `min(1, p(d)/q(d))`, otherwise reject and sample from the residual `max(0, p-q)`.
The resulting output distribution equals the target distribution at the requested sampling settings (temp 1.0,
top_p 0.95, top_k 20) regardless of the draft temperature. No weights are modified or re-quantized.
