# Deployment guide

This package reproduces the working Windows 11 deployment on:

- RTX 4070 Laptop 8 GB (Ada, sm_89)
- AMD Ryzen 7 8845H (8 cores / 16 threads)
- 16 GB RAM
- Windows 11
- CUDA 13.1, MSVC 14.44, Ninja

All working files live under `D:/AI-Models/` in this deployment. You can use another drive; update the paths in the config and scripts.

## 1. Directory layout used on this machine

```text
D:/AI-Models/
  Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf   main weights
  Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00002-of-00002.gguf   renamed PLE / engram shard
  mmproj-Qwen4-35B-A3B-BF16.gguf                        optional vision projector
  tokenizer/                                            tokenizer files
  start-halcyon.cmd                                     launcher
  halcyon-src/                                          Skyrayss/halcyon source + build + runtime
    engine-poly/
      strata-poly.exe
      cublas64_13.dll, cublasLt64_13.dll, cudart64_13.dll, MSVC runtime DLLs
    terminal/
      serve/server.py
      serve/web/                                        monitor + Chinese chat UI
      data/draft_vocab.bin
  halcyon-runtime/
    halcyon-fixed.json                                  run config
    profiles/train1.prof                                frozen expert profile
    open_chat_when_ready.py
    logs/engine_fixed.log
    conv-cache/                                         conversation disk snapshots
```

## 2. Get the model files

See `models/README.md`. The important naming points:

- The main model is the IQ3_XXS GSQ-RCO build of Qwen4-35B-A3B.
- The PLE / engram Q8_0 shard is renamed to `...-00002-of-00002.gguf` so it looks like a second model shard.
- `--ple-gguf` in `config/halcyon-fixed.json` must point to that renamed shard.
- Download or copy `terminal/data/draft_vocab.bin` from the Halcyon repository.
- Copy `config/train1.prof` from this repository to `D:/AI-Models/halcyon-runtime/profiles/train1.prof`.

Upstream model notes: Halcyon `docs/models/qwen4.md` and PolyStrata model setup.

## 3. Prepare the Halcyon source

```powershell
git clone https://github.com/Skyrayss/halcyon.git D:/AI-Models/halcyon-src
cd D:/AI-Models/halcyon-src
git checkout 1416947217f53ec5cb2c674aaba0964e45ac8bb2

git apply <package>/patches/halcyon-engine-windows.patch
git apply <package>/patches/halcyon-server-chat-route.patch
Copy-Item -Recurse -Force <package>/web-overlay/* .
```

The build on this machine used the Halcyon Windows build flow (`build-poly` with Ninja) and MSVC/CUDA 13.1. The built binary was copied to `engine-poly/strata-poly.exe` together with the CUDA/MSVC runtime DLLs. Follow Halcyon's build section for your compiler; the patches only change engine and server sources, not the build system.

If you already have a working `engine-poly/` folder from this deployment, no rebuild is needed for running.

## 4. Install config and launcher

```powershell
$root = "D:/AI-Models"
New-Item -ItemType Directory -Force "$root/halcyon-runtime/profiles","$root/halcyon-runtime/logs","$root/halcyon-runtime/conv-cache","$root/tokenizer" | Out-Null
Copy-Item config/halcyon-fixed.json "$root/halcyon-runtime/halcyon-fixed.json"
Copy-Item config/train1.prof          "$root/halcyon-runtime/profiles/train1.prof"
Copy-Item scripts/start-halcyon.cmd   "$root/start-halcyon.cmd"
Copy-Item scripts/open_chat_when_ready.py "$root/halcyon-runtime/open_chat_when_ready.py"
Copy-Item <model files> "$root/"
Copy-Item <tokenizer files> "$root/tokenizer/"
```

If you use a path other than `D:/AI-Models`, replace it in:

- `config/halcyon-fixed.json` (`exe`, `--model`, `--ple-gguf`, `--expert-profile`, `--draft-vocab-file`, `lib_dirs`, `log`, cache paths)
- `scripts/start-halcyon.cmd`
- `scripts/open_chat_when_ready.py` (URL stays `127.0.0.1:8081`)

## 5. Start and verify

Double-click `D:/AI-Models/start-halcyon.cmd`. Keep the command window open.

- Chat UI: `http://127.0.0.1:8081/chat`
- Monitor dashboard: `http://127.0.0.1:8081/`
- API base: `http://127.0.0.1:8081/v1`
- API key: `local`

Health check:

```powershell
Invoke-RestMethod http://127.0.0.1:8081/health
```

The first load takes roughly 15-30 seconds depending on page cache state. The chat page opens automatically once `/health` is ready.

## 6. Use with coding agents

| Setting | Value |
|---|---|
| API | OpenAI-compatible (`/v1/chat/completions`); Anthropic `/v1/messages` and Responses `/v1/responses` are also served |
| Base URL | `http://127.0.0.1:8081/v1` |
| API key | `local` |
| Model | any non-empty name, recommended `qwen4-35b` |
| Context window | `524288` |
| Max output | start with 8192-16384 |
| Reasoning effort | off/low for edits, medium/high for reasoning |

For Claude Code also add `"anthropic_thinking": "on_request"` to the run config and restart. For Codex CLI use the Responses API (`wire_api = "responses"`, `base_url = "http://127.0.0.1:8081/v1"`).

## 7. Key configuration choices

| Item | Value | Why |
|---|---|---|
| `--max-context` | `524288` | 512K context |
| `--kv` | `nvfp4` | fits 512K KV on 8 GB VRAM |
| `--vram-reserve-mib` | `192` | engine adds graph/draft reserve, effective ~336 MiB |
| `--prompt-batch` | `1024` | frees VRAM for more resident experts than 2048 |
| `--threads` / `STRATA_PLE_THREADS` | `8` | best balance on 8-core CPU; 16 was slower |
| `--expert-profile` + `PROFILE_RO=1` | `profiles/train1.prof` | stable hot-expert placement |
| `STRATA_POLY_MIRROR_MAX_GIB` | `5.7` | pinned host mirror under 16 GB Windows |
| `STRATA_POLY_LOCK_STATIC` | `1` | avoids Windows lock-thread deadlock |
| `STRATA_POLY_STOCHASTIC_MTP` + `LEVIATHAN` | `1` + `1` | random draft proposals with exact rejection sampling |
| `STRATA_SPEC_FIXED` / `MTP_CUM=0` | removed | use upstream adaptive MTP window |
| `--prompt-cache-every` / `--prompt-cache` / `--park-checkpoints` | `2048` / `4` / `2` | long agent session reuse |
| `vision.elastic` | `true` | avoid prefetching CPU vision encoder at startup |
| `--dense-requant` | `q6_k` | dense layers in VRAM |
| `--draft-head-q4` + `--draft-vocab-file` | on | smaller/faster MTP draft head |

## 8. Troubleshooting

- **Server exits immediately**: check `halcyon-runtime/logs/engine_fixed.log`; usually a wrong path in the config or missing `train1.prof`.
- **OOM / extreme slowness**: close browser tabs and large background programs. On 16 GB RAM the pinned mirror is the largest fixed allocation.
- **First response after reboot is slow**: Windows page cache is cold. Run a small warm-up prompt once.
- **Old conversation reload is slow**: conversation disk snapshots live in `conv-cache/`; deleting that folder only loses resume caches, not the model or config.
- **Port 8081 in use**: stop the old `start-halcyon.cmd` window or the leftover `strata-poly.exe` process.
