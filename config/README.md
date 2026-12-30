# Configuration notes

`halcyon-fixed.json` is the current tuned configuration (2026-12-30 evening): 6.3 GiB pinned expert mirror, native zero-copy MTP draft head, stochastic MTP drafting with exact Leviathan rejection sampling, and `STRATA_POLY_MTP_DRAW_TEMP=0.6`.

Key configuration groups:

- **Engine/model**: `strata-poly.exe`, 512K context, NVFP4 KV, `--dense-requant q6_k`, native MTP draft head (no `--draft-head-q4`), `--draft-vocab-file`.
- **Memory**: `--vram-reserve-mib 192`, `--prompt-batch 1024`, `STRATA_POLY_MIRROR_MAX_GIB=6.3`, `STRATA_POLY_MIRROR_HEADROOM_MIB=1024`, `STRATA_POLY_LOCK_HEADROOM_MIB=1024`, `STRATA_POLY_LOCK_STATIC=1`, `STRATA_POLY_WIN_TRIM=1`. Keep at least 8.2 GiB free RAM at launch (`scripts/preflight_ram.py` checks this); do not raise the mirror beyond ~6.3 GiB on a 16 GB machine (6.8 GiB hung in testing).
- **Expert placement**: `--expert-profile profiles/train1.prof`, `STRATA_POLY_PROFILE_RO=1`.
- **Speculative decoding**: `--mtp-window 8`, `--window 8`, `STRATA_POLY_STOCHASTIC_MTP=1`, `STRATA_POLY_LEVIATHAN=1`, `STRATA_POLY_MTP_DRAW_TEMP=0.6` (draft proposal sharpness only; target sampling stays exact via Leviathan), adaptive MTP gates (no `STRATA_SPEC_FIXED`, no `STRATA_POLY_MTP_CUM=0`).
- **Prompt/conversation reuse**: `--prompt-cache 4`, `--prompt-cache-every 2048`, `--park-checkpoints 2`, `--radix-prefix`, conversation memory/disk cache enabled.
- **CPU**: `--threads 8`, `STRATA_PLE_THREADS=8`, `STRATA_POLY_CPU_IQ8_MIN_M=2`, `STRATA_POLY_CPU_TASKS_PER_TH=2`.
- **Vision**: `elastic: true`, CPU encoder starts only when an image is actually sent.
- **API**: port 8081, key `local`, OpenAI/Anthropic/Responses compatible.

The config contains absolute paths rooted at `D:/AI-Models`; update them if you use another directory.
