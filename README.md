# Halcyon Qwen4-35B on RTX 4070 Laptop (Windows)

Windows 11 deployment notes, source patches, tuned run config, benchmark results and a localized original PolyStrata web chat UI for **Qwen4-35B-A3B GSQ-RCO IQ3_XXS** on **Halcyon / PolyStrata**.

- Model weights are **not included** in this repository. See `models/README.md`.
- Target machine: RTX 4070 Laptop 8 GB (WDDM), Ryzen 7 8845H, 16 GB RAM, Windows 11.
- Context: **512K**, KV cache NVFP4.
- Measured on a real long coding-agent session (DeepSeek Harness): **77.0 tok/s** weighted decode (previous configuration: 65.5 tok/s, +17.6%).

## Results

Real harness run on 2026-12-30, starting from the committed `config/halcyon-fixed.json`:

| Metric | Value |
|---|---:|
| Requests | 7 |
| Generated tokens | 35,350 |
| Decode time | 459.1 s |
| Weighted decode speed | **77.0 tok/s** |
| Prompt read time | 47.5 s |
| Overall tokens / (decode + prompt read) | 69.8 tok/s |
| Peak request | 84.8 tok/s |
| First long reasoning request | 57.9 tok/s |

Per-request details and benchmark caveats are in `docs/BENCHMARKS.md`. The built-in monitor shows 77 tok/s (exact weighted decode); the chat header showed 81 tok/s because of its own sliding-window display.

This is a tuned Windows result, not a claim of 100+ tok/s. The upstream Halcyon reference reaches higher numbers on Linux where all experts can stay in VRAM + locked RAM and zram provides swap headroom. Windows WDDM limits usable VRAM to about 6.9 GB and there is no zram here; `docs/WINDOWS-NOTES.md` explains the gap and the remaining bottlenecks.

## What was optimized

1. **Random MTP drafting with exact Leviathan rejection sampling**
   `STRATA_POLY_STOCHASTIC_MTP=1` + `STRATA_POLY_LEVIATHAN=1`. Output distribution remains exactly the target model's distribution; no quality trade-off.
2. **Upstream adaptive MTP window**
   Removed the old `STRATA_SPEC_FIXED` / `STRATA_POLY_MTP_CUM=0` overrides and let Halcyon's adaptive MTP gate choose the draft window. This helped long-context requests substantially.
3. **Decode checkpoints for long agent sessions**
   `--prompt-cache-every 2048`, `--prompt-cache 4`, `--park-checkpoints 2` restore more of the conversation prefix between tool calls.
4. **Trained and frozen expert profile**
   `profiles/train1.prof` with `STRATA_POLY_PROFILE_RO=1` keeps expert placement stable across turns.
5. **Windows-safe memory configuration**
   Static pinned expert mirror capped at 5.7 GiB, `--prompt-batch 1024` to return VRAM to the expert pool, `vision.elastic=true` to avoid loading the CPU vision encoder before it is needed, and `STRATA_POLY_LOCK_STATIC=1` to avoid a Windows deadlock in the upstream background lock thread.
6. **Original Strata web chat UI, localized to Chinese**
   Full PolyStrata v0.2.19 web UI (saved chats, search, rename, delete, edit/rewind/branch, send while answering, KaTeX math, HTML/SVG preview, Load/Unload, dark theme) running at `/chat`. See `docs/WEB-UI.md`.

## Repository layout

```text
config/
  halcyon-fixed.json            Winning run configuration (edit paths for your machine)
patches/
  halcyon-engine-windows.patch  Engine fixes for Windows, built on Skyrayss/halcyon 1416947
  halcyon-server-chat-route.patch  Adds /chat route to the Halcyon server
web-overlay/
  terminal/serve/web/           Original PolyStrata chat UI assets, flattened as web/stc-*
scripts/
  start-halcyon.cmd             Windows launcher
  open_chat_when_ready.py       Opens /chat when the server is ready
bench/
  direct_bench.py               Direct stdin/stdout engine benchmark harness
  bench_long_agent.py           Long-context coding-agent benchmark
  server_long_test.py           Multi-turn HTTP server test
  results/                      Raw result JSON for three key benchmark cases
docs/
  SETUP.md                      Step-by-step deployment
  BENCHMARKS.md                 Measurements, methodology and caveats
  WINDOWS-NOTES.md              Source patches and Windows-specific findings
  WEB-UI.md                     Web chat UI notes
models/README.md                Model files to download (not bundled)
screenshots/chat-ui.png         Screenshot of the Chinese chat UI
```

## Quick start

1. Download the model files listed in `models/README.md` (about 36 GB).
2. Clone Halcyon at commit `1416947217f53ec5cb2c674aaba0964e45ac8bb2`, apply the two patches and copy `web-overlay` into the source tree.
3. Build `strata-poly.exe` and place it with its runtime DLLs in `engine-poly/`.
4. Copy `config/halcyon-fixed.json` and `scripts/` into your `D:/AI-Models` layout and edit paths if your folder differs.
5. Double-click `start-halcyon.cmd`.
6. Open `http://127.0.0.1:8081/chat` for the Chinese web chat UI, or `http://127.0.0.1:8081/` for the English monitor dashboard.

Full commands and coding-tool configuration are in `docs/SETUP.md`.

## Important notes

- **Quality**: stochastic drafting is guarded by Leviathan exact rejection sampling, so outputs follow the target model distribution. No model weights were modified or re-quantized.
- **First prompt can be slow**: the PLE/ngram table is 20.3 GiB on SSD and is read on demand. A cold 43K-token prompt measured 104 s, of which 64 s was waiting for 341K random PLE SSD reads. This is prefill latency, not decode speed.
- **Page cache matters**: the first run after a reboot is slower than subsequent runs because Windows page cache must warm up. Benchmark comparisons should warm up first.
- **512K context** is configured and starts on this machine, but the measured coding sessions used up to ~40K context.
- **Service binds to 127.0.0.1 only** and uses API key `local` by default.

## Attribution and license

- [Halcyon](https://github.com/Skyrayss/halcyon) by skyrayss and contributors (MIT).
- [PolyStrata](https://github.com/simplexai-labs/PolyStrata) by VecSzn, Niko1221 and contributors (MIT).
- The web chat page is adapted from PolyStrata tag `v0.2.19-poly.1` (commit `d1f711e11651ef1ff6824af33cf896534120bd17`), MIT license.
- KaTeX is MIT licensed; see `NOTICE.md`.
- Model weights are distributed separately by their publishers; nothing in this repository relicenses them.

See `LICENSE` and `NOTICE.md` for details.
