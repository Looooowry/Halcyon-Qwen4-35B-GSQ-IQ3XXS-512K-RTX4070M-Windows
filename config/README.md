# Configuration notes

`halcyon-fixed.json` is the exact winning configuration behind the 77.0 tok/s real harness run.

Key configuration groups:

- **Engine/model**: `strata-poly.exe`, 512K context, NVFP4 KV, `--dense-requant q6_k`, `--draft-head-q4`, `--draft-vocab-file`.
- **Memory**: `--vram-reserve-mib 192`, `--prompt-batch 1024`, `STRATA_POLY_MIRROR_MAX_GIB=5.7`, `STRATA_POLY_LOCK_HEADROOM_MIB=1024`, `STRATA_POLY_LOCK_STATIC=1`, `STRATA_POLY_WIN_TRIM=1`.
- **Expert placement**: `--expert-profile profiles/train1.prof`, `STRATA_POLY_PROFILE_RO=1`.
- **Speculative decoding**: `--mtp-window 8`, `--window 8`, `STRATA_POLY_STOCHASTIC_MTP=1`, `STRATA_POLY_LEVIATHAN=1`, adaptive MTP gates (no `STRATA_SPEC_FIXED`, no `STRATA_POLY_MTP_CUM=0`).
- **Prompt/conversation reuse**: `--prompt-cache 4`, `--prompt-cache-every 2048`, `--park-checkpoints 2`, `--radix-prefix`, conversation memory/disk cache enabled.
- **CPU**: `--threads 8`, `STRATA_PLE_THREADS=8`, `STRATA_POLY_CPU_IQ8_MIN_M=2`, `STRATA_POLY_CPU_TASKS_PER_TH=2`.
- **Vision**: `elastic: true`, CPU encoder starts only when an image is actually sent.
- **API**: port 8081, key `local`, OpenAI/Anthropic/Responses compatible.

The config contains absolute paths rooted at `D:/AI-Models`; update them if you use another directory.
