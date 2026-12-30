# Benchmark scripts

These scripts are the actual harnesses used during tuning on `D:/AI-Models`.

- `direct_bench.py` launches `strata-poly.exe --serve` directly, talks to its stdin/stdout protocol (`GEN ...`), parses `DONE` metrics and TTRACE events.
- `bench_long_agent.py` loads `D:/AI-Models/halcyon-runtime/halcyon-fixed.json`, applies environment/argument overrides and runs two workloads: a short reasoning coding task and a 25K-token context coding task. Supports env `BENCH_QUICK=1` to run only the first task.
- `bench_fast.py` runs a shorter paired code/text workload (500-token code task twice, 350-token Chinese prose twice) and reports tok/s plus trace `cpu_ms`.
- `server_long_test.py` exercises a 20K+ context 3-turn session against a running server on `127.0.0.1:8081`.

Paths are hardcoded to `D:/AI-Models`; edit the constants at the top of each script if your layout differs. Run with the Halcyon virtualenv Python:

```powershell
D:/AI-Models/halcyon-src/.venv/Scripts/python.exe -u bench_long_agent.py NAME '{...env json...}' '{...arg json...}'
```

## Result files

- `results/long_B0_onehot.json`: previous one-hot MTP config
- `results/long_B1_stoch.json`: fixed-window stochastic MTP
- `results/long_B10_adaptive_mtp.json`: adaptive MTP + stochastic MTP
- `results/long_N0_newbase.json`, `results/long_FINAL_temp06_long.json`: long benchmark before/after MTP draft temp 0.6
- `results/fast_C0_base55.json`, `fast_C1_temp06.json`, `fast_C1b_temp06.json`, `fast_FINAL_temp06.json`: paired fast benchmarks

Caveat: single-seed microbenchmarks can diverge in generated text when kernels/precision or expert placement changes, which changes draft acceptance. The authoritative end-to-end result is the real harness run in `docs/BENCHMARKS.md`.
