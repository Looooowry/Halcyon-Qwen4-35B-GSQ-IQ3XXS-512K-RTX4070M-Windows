# Windows notes and source patch summary

Patches target Skyrayss/halcyon commit `1416947217f53ec5cb2c674aaba0964e45ac8bb2`.

## Why patches are needed

The upstream engine is tuned around Linux conventions. On Windows 11 with WDDM and 16 GB RAM, several behaviors differ or deadlock:

1. **`VirtualUnlock` cannot trim ordinary mapped pages**
   The upstream `drop_pages()` calls `VirtualUnlock` on mmap pages that were never locked. On Windows that call fails and moves nothing, while upstream still counts the bytes as freed. The patch makes the working-set trim opt-in via `STRATA_POLY_WIN_TRIM=1` using `SetProcessWorkingSetSize(GetCurrentProcess(), -1, -1)`, rate-limited to once per 100 ms. The final config keeps this enabled.

2. **Background lock thread deadlock**
   With `--lock-experts`, the upstream `lock_loop()` repeatedly allocates/releases pinned host memory and VirtualLocks pages. On Windows this caused decode to freeze. `STRATA_POLY_LOCK_STATIC=1` skips the background lock thread and finishes the initial mirror synchronously. Trade-off: no dynamic refill of released experts while running; the frozen profile is relied on instead.

3. **Host RAM shrink inside the token loop**
   `main.cpp` can call `maybe_shrink_host_ram(false)` during the per-token loop, triggering stream synchronization and buffer churn. The patch adds the opt-in `STRATA_POLY_IDLE_RAM_SHRINK=1` to restrict maintenance to forced calls between requests. This option is not enabled in the final config; it is kept as a switch.

4. **Pinned mirror headroom override**
   `STRATA_POLY_MIRROR_HEADROOM_MIB` can override the estimated free-memory headroom used when building the mirror. Not enabled in the final config.

5. **MSVC link fix for `poly_silu_span_avx2`**
   The `__restrict` qualifier is part of the MSVC decorated symbol name. The declaration in `cpu_experts.cpp` now matches the definition in `cpu_experts.hpp` so the Windows build links.

6. **CPU IQ8 dispatch controls**
   Runtime environment knobs already present/added around the CPU expert path (`STRATA_POLY_CPU_IQ8_MIN_M`, `STRATA_POLY_CPU_TASKS_PER_TH`) allow tuning the 8-row AVX2 IQ kernel. The final config uses `IQ8_MIN_M=2` and `TASKS_PER_TH=2`; higher thread counts or `MIN_M=1` were slower.

7. **Experimental guards that default off**
   The patch also contains opt-in experimental paths used during tuning (`STRATA_POLY_OWN_GPU`, `STRATA_POLY_STAGE_MIN_ROWS`, `STRATA_SPEC_FIXED_MAX` in `guesses.hpp`). They default to off and are not in the final config. They are left in the patch for transparency/reference.

8. **Server `/chat` route**
   `terminal/serve/server.py` gains a plain `/chat` and `/chat.html` route that serves `serve/web/chat.html`. Everything else (monitor at `/`, `/v1/*` APIs) is unchanged.

## Configuration rationale on Windows 11

| Setting | Value | Reason |
|---|---|---|
| `STRATA_POLY_MIRROR_MAX_GIB` | `5.7` | Keeps enough free RAM for the OS, Python server and host buffers. 7.1 GiB measured slower due RAM starvation. |
| `STRATA_POLY_LOCK_STATIC` | `1` | Prevents Windows lock-thread deadlock. |
| `STRATA_POLY_LOCK_HEADROOM_MIB` | `1024` | Reduces pressure-induced evictions during decode. |
| `--prompt-batch` | `1024` | VRAM pool rose from ~4312 to ~4376 MiB; ~50-60 more experts fit in VRAM. |
| `--vram-reserve-mib` | `192` | Engine adds graph/draft reserve; effective reserve about 336 MiB. The WDDM pressure guard still trims when DXGI usage approaches the ~6.9 GB budget. |
| `vision.elastic` | `true` | Otherwise the CPU vision encoder is loaded at startup, eats RAM and triggers multi-GB host-buffer releases, dropping speed to 36-44 tok/s. |
| `STRATA_POLY_PROFILE_RO` | `1` | Prevents the expert profile file from being rewritten every ~10 s during a long run. |
| `STRATA_POLY_STOCHASTIC_MTP` + `LEVIATHAN` | `1` + `1` | Random draft distribution with exact Leviathan rejection sampling. Must enable Leviathan explicitly because `STOCHASTIC_MTP=0` can disable its default dependency. |
| `STRATA_SPEC_FIXED` / `STRATA_POLY_MTP_CUM=0` | removed | Use Halcyon's adaptive MTP window; long-context step time improved from ~61 ms to ~41 ms in the best clean run. |
| `--prompt-cache-every 2048`, `--prompt-cache 4`, `--park-checkpoints 2` | on | Restores decode checkpoints so agent follow-up turns can reuse conversation prefixes. |
| `--max-context 524288`, `--kv nvfp4` | on | Full 512K context with compressed KV; tested stable on sm_89. |

## Memory layout observed

Startup with the final config (typical, depends on free RAM / page cache):

- VRAM pool claimed: about 4,376 MiB, pressure guard settles around 4,100 MiB; about 3,800-3,950 experts resident.
- Pinned host mirror: about 4,850 / 6,548 cold experts (~5.7 GiB).
- Remaining experts are read from the memory-mapped model file by the CPU path; when the Windows page cache is cold they fault from SSD, which explains the large run-to-run variation (same config can drop from ~64 to ~38 tok/s until warmed).
- PLE row cache file grows up to about 0.2-0.3 GB; keep `ple-cache-q8.bin`.

## Known remaining bottlenecks

1. **CPU expert kernel lacks AVX-512 VNNI on Zen 4**
   The PolyStrata CPU path uses AVX2/AVX-VNNI 8-row kernels. Ryzen 7 8845H (Zen 4) does not support the VEX-encoded AVX-VNNI path, so it falls back to AVX2 multiply-add. The repository already contains AVX-512 VNNI IQ3_XXS kernels for the core engine path; integrating them into `poly/cpu_experts.cpp` is the most promising route to further speed, but was not completed here.

2. **PLE cold-prompt SSD latency**
   New long prompts can issue hundreds of thousands of random PLE row reads. `docs/BENCHMARKS.md` records 341,648 reads / 64 s wait on a 43K prompt.

3. **WDDM VRAM budget**
   Windows leaves about 6.9 GB usable on an 8 GB card. More VRAM for experts would require reducing KV/scratch or using lower-context settings; 512K context was kept as a requirement.

4. **16 GB RAM without zram**
   A pinned mirror large enough to hold all cold experts (~7.7 GiB) starves the OS and was slower in testing. The 5.7 GiB mirror is the best measured compromise.

## Memory headroom clamp and preflight (2026-12-30 evening)

`Engine` builds the pinned cold-expert mirror with `cap = min(STRATA_POLY_MIRROR_MAX_GIB, ram_available() - kHeadroom)`.
With `STRATA_POLY_PREFILL_FAST=1` the default `kHeadroom` is 2 GiB, so a launch with only ~7.1 GiB available clamped
the mirror to 5.1 GiB (4,362 pinned experts) and dropped decode from 77 to 64.9 tok/s. Setting
`STRATA_POLY_MIRROR_HEADROOM_MIB=1024` and requiring >= 8.2 GiB free RAM at launch (`scripts/preflight_ram.py`)
keeps the full 6.3 GiB mirror (5,381 experts). Measured limits: ~7.6 GiB available -> 5.5 GiB mirror;
6.8 GiB mirror starved the 16 GB host and hung; 6.3 GiB is the safe maximum.
