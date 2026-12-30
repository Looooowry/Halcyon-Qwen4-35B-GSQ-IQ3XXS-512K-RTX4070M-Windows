"""Pre-launch check: the engine pins as many cold experts in RAM as fit; too little free
RAM at startup means fewer pinned experts and a much slower decode (measured 33 vs 63 tok/s).
Wait briefly for background apps to release memory before launching."""

import sys
import time

try:
    import psutil
except Exception:
    sys.exit(0)


def avail_mib():
    return psutil.virtual_memory().available // (1024 * 1024)


need_mib = 8200
a = avail_mib()
print(f"[preflight] available RAM: {a} MiB (need >= {need_mib} MiB for a full 6.3 GiB pinned mirror)")
if a < need_mib:
    print("[preflight] RAM is low: close extra browser tabs / chat apps / games now.")
    print("[preflight] Waiting up to 45 s for memory to free up (Ctrl+C to cancel)...")
    t0 = time.time()
    while time.time() - t0 < 45:
        time.sleep(5)
        a = avail_mib()
        print(f"[preflight] available RAM: {a} MiB", flush=True)
        if a >= need_mib:
            break
    if a < need_mib:
        print("[preflight] WARNING: still below threshold; the pinned mirror will be smaller and decode slower.")
