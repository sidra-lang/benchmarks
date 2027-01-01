#!/usr/bin/env python3
"""
Sidra Roast Native Backend (`--backend=native`) vs LLVM (`-O2` / `--dev`) 4-Dimension Benchmark.

Measures on a clean machine with strict interleaved rounds and 100% output parity gates:
  1. Arena 20 Runtime (20 pure-Sidra jobs x 24 seeds = 480 outputs verified byte-for-byte,
     including stdlib Wave 3C-2 `std.regex` SIMD-prefiltered DFA and `std.bigint` base-2^64)
  2. Cold Compile Speed (`--no-cache`, fresh SIDRA_CACHE_DIR per run: Roast Native vs LLVM -O2 vs LLVM --dev)
  3. Stripped Binary Size (`--strip` executable bytes: Arena 20 & bench_gc)
  4. `bench_gc` Runtime (5 Perceus RC & MT cycle-GC scenarios, 5/5 output parity gate)
"""
import argparse
import csv
import datetime
import json
import math
import os
import platform
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

SIZES = {
    "mix": "1000000",
    "nbody": "20000",
    "matrix": "120",
    "sieve": "1000000",
    "sort": "100000",
    "words": "50000",
    "route": "20000",
    "life": "128 20",
    "trees": "14 4",
    "shapes": "500000",
    "lru": "1000 100000",
    "snapshots": "10000",
    "parse": "4000 40",
    "vm": "50000",
    "markdown": "3000",
    "squeeze": "100000",
    "regex": "20000",
    "bigint": "200 40",
    "json": "5000",
    "digest": "400000 2000",
}
JOBS = list(SIZES.keys())
SEEDS = [(2774813107 + n * 7919) % (2**32) for n in range(24)]

GC_SCENARIOS = [
    (1, "short_lived_alloc", 25000),
    (2, "large_graph_traverse", 15000),
    (3, "large_array_wb", 400),
    (4, "streaming_large_rss", 2000),
    (5, "multicore_par", 12000),
]


def detect_cpu() -> str:
    try:
        if sys.platform == "darwin":
            r = subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True, text=True, timeout=10)
            if r.returncode == 0 and r.stdout.strip():
                return r.stdout.strip()
        elif sys.platform == "linux" and Path("/proc/cpuinfo").exists():
            for ln in Path("/proc/cpuinfo").read_text(errors="replace").splitlines():
                if ln.startswith(("model name", "Hardware")):
                    v = ln.split(":", 1)[1].strip()
                    if v:
                        return v
    except Exception:
        pass
    return platform.processor() or platform.machine()


def parse_sidra_timings(stderr: str) -> dict:
    m = re.search(r"\[sidra-timings\]\s+(.*)", stderr)
    if not m:
        return {}
    out = {}
    for tok in m.group(1).split():
        if "=" in tok:
            k, v = tok.split("=", 1)
            if v.endswith("ms") and v[:-2].isdigit():
                out[k] = int(v[:-2])
            else:
                out[k] = v
    return out


def run_compile(cmd: list, cwd: Path, cache_dir: Path) -> dict:
    env = os.environ.copy()
    env["SIDRA_TIMINGS"] = "1"
    env["SIDRA_CACHE_DIR"] = str(cache_dir)
    if sys.platform == "darwin":
        env["MACOSX_DEPLOYMENT_TARGET"] = "14.0"
    t0 = time.perf_counter()
    p = subprocess.run(cmd, cwd=str(cwd), env=env, capture_output=True, text=True, timeout=300)
    wall_ms = (time.perf_counter() - t0) * 1000.0
    if p.returncode != 0:
        raise RuntimeError(f"Compile failed ({' '.join(cmd)}):\n{p.stdout}\n{p.stderr}")
    return {"wall_ms": wall_ms, "timings": parse_sidra_timings(p.stderr)}


def run_arena_job(bin_path: Path, job: str) -> tuple:
    sz = SIZES[job]
    p = subprocess.Popen(
        [str(bin_path)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1,
    )
    ts = []
    answers = []
    for seed in SEEDS:
        t0 = time.perf_counter()
        p.stdin.write(f"{job} {seed} {sz}\n")
        p.stdin.flush()
        ans = p.stdout.readline().strip()
        dt = (time.perf_counter() - t0) * 1000.0
        answers.append(ans)
        ts.append(dt)
    p.stdin.close()
    p.wait(timeout=120)
    if p.returncode != 0:
        err = p.stderr.read()
        raise RuntimeError(f"Arena job failed ({bin_path.name} {job}): rc={p.returncode}\n{err}")
    # Drop seed 0 as warmup inside the process, median over remaining 23 seeds
    return statistics.median(ts[1:]), answers


def run_gc_scenario(bin_path: Path, sid: int, count: int) -> tuple:
    t0 = time.perf_counter()
    p = subprocess.run([str(bin_path), str(sid), str(count)], capture_output=True, text=True, timeout=120)
    dt = (time.perf_counter() - t0) * 1000.0
    if p.returncode != 0:
        raise RuntimeError(f"bench_gc failed ({bin_path.name} {sid} {count}): {p.stderr}")
    return dt, p.stdout.strip()


def geomean(vals: list) -> float:
    return math.exp(sum(math.log(v) for v in vals) / len(vals))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sidra", default=shutil.which("sidra") or "sidra")
    ap.add_argument("--arena-dir", required=True, help="Path to fighters/sidra Arena 20 project")
    ap.add_argument("--bench-gc", required=True, help="Path to scripts/bench_gc/workload.sdr")
    ap.add_argument("--rounds", type=int, default=3)
    ap.add_argument("--json", required=True)
    ap.add_argument("--csv", required=True)
    ap.add_argument("--summary-md", required=True)
    args = ap.parse_args()

    sidra_bin = str(Path(args.sidra).resolve()) if Path(args.sidra).exists() else args.sidra
    arena_dir = Path(args.arena_dir).resolve()
    bench_gc_sdr = Path(args.bench_gc).resolve()

    sidra_ver = subprocess.run([sidra_bin, "--version"], capture_output=True, text=True, check=True).stdout.strip()
    cpu_model = detect_cpu()
    runner = os.environ.get("BENCH_RUNNER", f"{platform.system()} {platform.machine()}")

    work_dir = Path(tempfile.mkdtemp(prefix="roast_native_bench_"))
    try:
        print(f"=== Sidra Roast Native 4-Dim Benchmark ({sidra_ver} | {runner} | {cpu_model}) ===", flush=True)

        # Ensure Arena deps are fetched once into default package cache
        subprocess.run([sidra_bin, "fetch"], cwd=str(arena_dir), check=True)

        # ------------------------------------------------------------------
        # 1. Cold Compile Speed & Stripped Binary Size (Arena 20)
        # ------------------------------------------------------------------
        print("--- Dimension 2 & 3: Arena 20 Cold Compile & Stripped Binary Size ---", flush=True)
        arena_bins = {
            "roast_native": work_dir / "arena_roast",
            "llvm_o2": work_dir / "arena_llvm_o2",
            "llvm_dev": work_dir / "arena_llvm_dev",
        }
        arena_cmds = {
            "roast_native": [sidra_bin, "build", "--backend=native", "--no-cache", "--strip", "-o", str(arena_bins["roast_native"])],
            "llvm_o2": [sidra_bin, "build", "--backend=llvm", "-O2", "--no-cache", "--strip", "-o", str(arena_bins["llvm_o2"])],
            "llvm_dev": [sidra_bin, "build", "--backend=llvm", "--dev", "--no-cache", "-o", str(arena_bins["llvm_dev"])],
        }
        orders = [
            ["roast_native", "llvm_o2", "llvm_dev"],
            ["llvm_o2", "llvm_dev", "roast_native"],
            ["llvm_dev", "roast_native", "llvm_o2"],
        ]
        compile_runs = {k: [] for k in arena_bins}
        for r in range(args.rounds):
            for k in orders[r % len(orders)]:
                cdir = work_dir / f"cache_{k}_r{r}"
                cdir.mkdir(parents=True, exist_ok=True)
                res = run_compile(arena_cmds[k], arena_dir, cdir)
                compile_runs[k].append(res)
                shutil.rmtree(cdir, ignore_errors=True)
            print(f"  compile round {r+1}/{args.rounds} done", flush=True)

        arena_compile = {
            k: {
                "median_wall_ms": round(statistics.median(x["wall_ms"] for x in compile_runs[k]), 1),
                "median_native_emit_o_ms": round(statistics.median(x["timings"].get("native_emit_o", 0) for x in compile_runs[k]), 1),
                "stripped_bytes": arena_bins[k].stat().st_size,
            }
            for k in arena_bins
        }

        # ------------------------------------------------------------------
        # 2. Arena 20 Runtime (480/480 Exact Output Parity Gate)
        # ------------------------------------------------------------------
        print("--- Dimension 1: Arena 20 Runtime (20 jobs x 24 seeds = 480 outputs) ---", flush=True)
        # Warmup launch
        for k in ("roast_native", "llvm_o2"):
            run_arena_job(arena_bins[k], "mix")

        rt_samples = {"roast_native": {j: [] for j in JOBS}, "llvm_o2": {j: [] for j in JOBS}}
        ref_answers = {}
        for r in range(args.rounds):
            pair = ["roast_native", "llvm_o2"] if r % 2 == 0 else ["llvm_o2", "roast_native"]
            for j in JOBS:
                for k in pair:
                    med_ms, ans = run_arena_job(arena_bins[k], j)
                    if j not in ref_answers:
                        ref_answers[j] = ans
                    elif ans != ref_answers[j]:
                        raise RuntimeError(f"PARITY MISMATCH on {j} ({k})")
                    rt_samples[k][j].append(med_ms)
            print(f"  arena runtime round {r+1}/{args.rounds} done (480/480 parity OK)", flush=True)

        arena_jobs = {}
        for j in JOBS:
            rn = statistics.median(rt_samples["roast_native"][j])
            lo = statistics.median(rt_samples["llvm_o2"][j])
            arena_jobs[j] = {
                "roast_native_ms": round(rn, 3),
                "llvm_o2_ms": round(lo, 3),
                "ratio_vs_o2": round(rn / lo, 3),
            }
        gm_roast = geomean([arena_jobs[j]["roast_native_ms"] for j in JOBS])
        gm_o2 = geomean([arena_jobs[j]["llvm_o2_ms"] for j in JOBS])

        # ------------------------------------------------------------------
        # 3. bench_gc (5 Scenarios, 5/5 Output Parity Gate)
        # ------------------------------------------------------------------
        print("--- Dimension 4: bench_gc (5 Perceus RC / MT Cycle-GC scenarios) ---", flush=True)
        gc_bins = {
            "roast_native": work_dir / "gc_roast",
            "llvm_o2": work_dir / "gc_llvm_o2",
        }
        gc_compile = {}
        for k, flags in [
            ("roast_native", ["--backend=native", "--strip"]),
            ("llvm_o2", ["--backend=llvm", "-O2", "--strip"]),
        ]:
            cdir = work_dir / f"cache_gc_{k}"
            cdir.mkdir(parents=True, exist_ok=True)
            res = run_compile(
                [sidra_bin, "build", *flags, "--no-cache", "--no-project", "-o", str(gc_bins[k]), str(bench_gc_sdr)],
                work_dir,
                cdir,
            )
            gc_compile[k] = {
                "wall_ms": round(res["wall_ms"], 1),
                "stripped_bytes": gc_bins[k].stat().st_size,
            }
            shutil.rmtree(cdir, ignore_errors=True)

        gc_samples = {"roast_native": {name: [] for _, name, _ in GC_SCENARIOS}, "llvm_o2": {name: [] for _, name, _ in GC_SCENARIOS}}
        gc_ref = {}
        for r in range(args.rounds):
            pair = ["roast_native", "llvm_o2"] if r % 2 == 0 else ["llvm_o2", "roast_native"]
            for sid, name, count in GC_SCENARIOS:
                for k in pair:
                    dt, out = run_gc_scenario(gc_bins[k], sid, count)
                    if name not in gc_ref:
                        gc_ref[name] = out
                    elif out != gc_ref[name]:
                        raise RuntimeError(f"PARITY MISMATCH on bench_gc {name} ({k}): {out!r} != {gc_ref[name]!r}")
                    gc_samples[k][name].append(dt)
            print(f"  bench_gc round {r+1}/{args.rounds} done (5/5 parity OK)", flush=True)

        bench_gc = {}
        for _, name, _ in GC_SCENARIOS:
            rn = statistics.median(gc_samples["roast_native"][name])
            lo = statistics.median(gc_samples["llvm_o2"][name])
            bench_gc[name] = {
                "roast_native_ms": round(rn, 2),
                "llvm_o2_ms": round(lo, 2),
                "ratio_vs_o2": round(rn / lo, 3),
            }
        gc_gm_roast = geomean([bench_gc[name]["roast_native_ms"] for _, name, _ in GC_SCENARIOS])
        gc_gm_o2 = geomean([bench_gc[name]["llvm_o2_ms"] for _, name, _ in GC_SCENARIOS])

        payload = {
            "meta": {
                "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "runner": runner,
                "os": platform.system(),
                "arch": platform.machine(),
                "cpu_model": cpu_model,
                "sidra_version": sidra_ver,
                "sidra_ref": os.environ.get("SIDRA_REF", ""),
                "sidra_sha": os.environ.get("SIDRA_SHA", ""),
                "rounds": args.rounds,
                "parity": {"arena": "480/480 exact", "bench_gc": "5/5 exact"},
            },
            "arena_compile": arena_compile,
            "arena_runtime": {
                "jobs": arena_jobs,
                "geomean_roast_native_ms": round(gm_roast, 3),
                "geomean_llvm_o2_ms": round(gm_o2, 3),
                "geomean_ratio_vs_o2": round(gm_roast / gm_o2, 3),
            },
            "bench_gc_compile": gc_compile,
            "bench_gc": {
                "scenarios": bench_gc,
                "geomean_roast_native_ms": round(gc_gm_roast, 2),
                "geomean_llvm_o2_ms": round(gc_gm_o2, 2),
                "geomean_ratio_vs_o2": round(gc_gm_roast / gc_gm_o2, 3),
            },
        }

        Path(args.json).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json).write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

        Path(args.csv).parent.mkdir(parents=True, exist_ok=True)
        with open(args.csv, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["suite", "workload", "roast_native_ms", "llvm_o2_ms", "ratio_vs_o2"])
            for j in JOBS:
                row = arena_jobs[j]
                w.writerow(["arena20", j, row["roast_native_ms"], row["llvm_o2_ms"], row["ratio_vs_o2"]])
            w.writerow(["arena20", "GEOMEAN", payload["arena_runtime"]["geomean_roast_native_ms"], payload["arena_runtime"]["geomean_llvm_o2_ms"], payload["arena_runtime"]["geomean_ratio_vs_o2"]])
            for _, name, _ in GC_SCENARIOS:
                row = bench_gc[name]
                w.writerow(["bench_gc", name, row["roast_native_ms"], row["llvm_o2_ms"], row["ratio_vs_o2"]])
            w.writerow(["bench_gc", "GEOMEAN", payload["bench_gc"]["geomean_roast_native_ms"], payload["bench_gc"]["geomean_llvm_o2_ms"], payload["bench_gc"]["geomean_ratio_vs_o2"]])

        ac_rn = arena_compile["roast_native"]
        ac_o2 = arena_compile["llvm_o2"]
        ac_dev = arena_compile["llvm_dev"]
        compile_spd_o2 = ac_o2["median_wall_ms"] / ac_rn["median_wall_ms"]
        compile_spd_dev = ac_dev["median_wall_ms"] / ac_rn["median_wall_ms"]
        size_ratio = ac_rn["stripped_bytes"] / ac_o2["stripped_bytes"]

        md = [
            f"## Sidra `{sidra_ver}` — Roast Native Backend (Wave N3) vs LLVM `-O2` (4-Dimension Suite)",
            "",
            f"- **Runner**: `{runner}` (`{cpu_model}`, `{platform.machine()}`)",
            f"- **Sidra**: `{sidra_ver}` (`{payload['meta']['sidra_ref']}` @ `{payload['meta']['sidra_sha'][:10]}`)",
            f"- **Parity**: Arena 20 **480/480 exact** (incl. `std.regex` SIMD-prefiltered DFA & `std.bigint` base-2⁶⁴, physical 0-`while`) · `bench_gc` **5/5 exact**",
            f"- **Protocol**: {args.rounds} interleaved rounds (median), isolated `--no-cache` cold builds",
            "",
            "### 4-Dimension Summary",
            "",
            "| Dimension | Roast Native (`--backend=native`) | LLVM `-O2` | Ratio / Speedup |",
            "| --- | ---: | ---: | ---: |",
            f"| **1. Arena 20 Geomean** | **{gm_roast:.2f} ms** | {gm_o2:.2f} ms | **{gm_roast/gm_o2:.2f}×** of `-O2` |",
            f"| **2. Arena 20 Cold Compile** | **{ac_rn['median_wall_ms']:.0f} ms** | {ac_o2['median_wall_ms']:.0f} ms (`--dev`: {ac_dev['median_wall_ms']:.0f} ms) | **{compile_spd_o2:.2f}× faster** vs `-O2` ({compile_spd_dev:.2f}× vs `--dev`) |",
            f"| **3. Arena 20 Stripped Size** | **{ac_rn['stripped_bytes']/1024:.1f} KiB** | {ac_o2['stripped_bytes']/1024:.1f} KiB | {size_ratio:.2f}× of `-O2` |",
            f"| **4. `bench_gc` Geomean (5 scenarios)** | **{gc_gm_roast:.2f} ms** | {gc_gm_o2:.2f} ms | **{gc_gm_roast/gc_gm_o2:.2f}×** of `-O2` |",
            "",
            "### Arena 20 Per-Job Runtime (Median ms)",
            "",
            "| Job | Roast Native | LLVM `-O2` | Roast / `-O2` |",
            "| --- | ---: | ---: | ---: |",
        ]
        for j in JOBS:
            row = arena_jobs[j]
            label = f"**`{j}`** (stdlib Wave 3C-2)" if j in ("regex", "bigint") else f"`{j}`"
            md.append(f"| {label} | {row['roast_native_ms']:.2f} ms | {row['llvm_o2_ms']:.2f} ms | {row['ratio_vs_o2']:.2f}× |")
        md.append(f"| **Geomean (20 jobs)** | **{gm_roast:.2f} ms** | **{gm_o2:.2f} ms** | **{gm_roast/gm_o2:.2f}×** |")
        md.extend([
            "",
            "### `bench_gc` Per-Scenario Runtime (Median ms)",
            "",
            "| Scenario | Roast Native | LLVM `-O2` | Roast / `-O2` |",
            "| --- | ---: | ---: | ---: |",
        ])
        for _, name, _ in GC_SCENARIOS:
            row = bench_gc[name]
            md.append(f"| `{name}` | {row['roast_native_ms']:.2f} ms | {row['llvm_o2_ms']:.2f} ms | {row['ratio_vs_o2']:.2f}× |")
        md.append(f"| **Geomean (5 scenarios)** | **{gc_gm_roast:.2f} ms** | **{gc_gm_o2:.2f} ms** | **{gc_gm_roast/gc_gm_o2:.2f}×** |")

        Path(args.summary_md).parent.mkdir(parents=True, exist_ok=True)
        Path(args.summary_md).write_text("\n".join(md) + "\n", encoding="utf-8")
        print("\n".join(md))
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
