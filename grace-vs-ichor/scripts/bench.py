#!/usr/bin/env python3
"""
3-Way Reproducible Benchmark Suite:
  Pure Sidra (v0.12.0 + official json/crypto/compress v0.3.1)
  vs Grace (v0.3.9) vs Ichor (v0.10.2)
across all 17 workloads (8 Stdlib + 9 Codegen) from egoist/grace bench/vs_ichor.py.

Uses isolated C `vfork() + execvp() + wait4()` (`harness/measure.c`) for exact
wall-clock timing and per-process Peak RSS (`ru_maxrss`) with zero parent floor,
ABBA interleaved rounds, and 100% checksum verification on every single run.
"""

import argparse
import csv
import json
import math
import os
import platform
import shutil
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HARNESS_C = ROOT / "harness" / "measure.c"
SIDRA_DIR = ROOT / "sidra"
SIDRA_SRC = SIDRA_DIR / "src"
PAYLOAD_DIR = Path("/tmp/grace_std_bench")
JSON_PAYLOAD = PAYLOAD_DIR / "payload.json"

# Exact Grace parity ports for the 3 Ichor codegen workloads whose definitions
# differ from bench/grace/*.grace (verbatim from egoist/grace bench/vs_ichor.py).
GRACE_PARITY_SOURCES = {
    "spectral_norm": """use std.math

fn eval_a(i: i64, j: i64) -> f64 {
    let ij = i + j
    let denom = (ij * (ij + 1)) / 2 + i + 1
    1.0 / (denom as f64)
}

fn mult_av(v: Vec[f64], mut out: Vec[f64]) {
    for i in 0..out.len() {
        var sum: f64 = 0.0
        for j in 0..v.len() {
            sum += eval_a(i, j) * v[j]
        }
        out[i] = sum
    }
}

fn mult_atv(v: Vec[f64], mut out: Vec[f64]) {
    for i in 0..out.len() {
        var sum: f64 = 0.0
        for j in 0..v.len() {
            sum += eval_a(j, i) * v[j]
        }
        out[i] = sum
    }
}

fn mult_atav(v: Vec[f64], mut tmp: Vec[f64], mut out: Vec[f64]) {
    mult_av(v, mut tmp)
    mult_atv(tmp, mut out)
}

pub fn main() -> i64 {
    let n: i64 = 2000
    var u = Vec[f64].with_capacity(n)
    var v = Vec[f64].with_capacity(n)
    var tmp = Vec[f64].with_capacity(n)
    for _ in 0..n {
        u.push(1.0)
        v.push(0.0)
        tmp.push(0.0)
    }
    for _ in 0..10 {
        mult_atav(u, mut tmp, mut v)
        mult_atav(v, mut tmp, mut u)
    }
    var vbv: f64 = 0.0
    var vv: f64 = 0.0
    for i in 0..u.len() {
        vbv += u[i] * v[i]
        vv += v[i] * v[i]
    }
    let ans = math.sqrt(vbv / vv)
    println((ans * 1000000000.0) as i64)
    0
}
""",
    "mandelbrot": """pub fn main() -> i64 {
    let size: i64 = 2000
    let max_iter: i64 = 200
    let inv = 2.0 / (size as f64)
    var total_iters: i64 = 0
    for y in 0..size {
        let ci = ((y as f64) * inv) - 1.0
        for x in 0..size {
            let cr = ((x as f64) * inv) - 1.5
            var zr: f64 = 0.0
            var zi: f64 = 0.0
            var it: i64 = 0
            while it < max_iter {
                let zr2 = zr * zr
                let zi2 = zi * zi
                if zr2 + zi2 > 4.0 { break }
                let t = zr * zi
                zi = (t + t) + ci
                zr = zr2 - zi2 + cr
                it += 1
            }
            total_iters += it
        }
    }
    println(total_iters)
    0
}
""",
    "sum_proved": """pub fn main() -> i64 {
    let n: i64 = 100_000_000
    var a: Vec[i64] = Vec.with_capacity(n)
    for i in 0..n {
        a.push((i * 13 + 7) & 255)
    }
    var sum: i64 = 0
    for i in 0..a.len() {
        sum += a[i]
    }
    println(sum)
    0
}
""",
}

# Track 1: 8 Stdlib / Official Package Workloads
STDLIB_WORKLOADS = [
    ("sha256", "SHA-256", "64 MiB digest", "std.sha256", "bench/std_grace/sha256.grace", "bench/std_ichor/sha256.ichor", "c46af5afefd58e2679edfeb6c3823706b8796e6494d8c9c76d3d8dfdde43fc11"),
    ("base64", "Base64", "32 MiB enc+dec", "crypto.sdr v0.3.1", "bench/std_grace/base64.grace", "bench/std_ichor/base64.ichor", "33595392"),
    ("json", "JSON", "100k objs · 7.8 MB", "json.sdr v0.3.1", "bench/std_grace/json.grace", "bench/std_ichor/json.ichor", "100000"),
    ("crc32c", "CRC-32C", "100 MB Castagnoli", "compress.sdr v0.3.1", "bench/std_grace/crc32c.grace", "bench/std_ichor/crc32c.ichor", "2380675165"),
    ("sort", "Sort", "2M i64 ascending", "pure Sidra radix", "bench/std_grace/sort.grace", "bench/std_ichor/sort.ichor", "529663518"),
    ("mapint", "HashMap", "2.5M ops", "std.map", "bench/std_grace/mapint.grace", "bench/std_ichor/mapint.ichor", "1500006000000"),
    ("heap", "BinaryHeap", "2M push+pop", "pure Sidra 4-ary", "bench/std_grace/heap.grace", "bench/std_ichor/heap.ichor", "1701327552"),
    ("churn", "Vec Churn", "4 GB (500×8 MB)", "MutArray + std.simd", "bench/std_grace/churn.grace", "bench/std_ichor/churn.ichor", "248999187750"),
]

# Track 2: 9 Core Codegen Workloads
CODEGEN_WORKLOADS = [
    ("mandelbrot", "Mandelbrot", "2000² · 200 iters", "std.simd 2×F64x4", "PARITY:mandelbrot", "bench/codegen/mandelbrot.ichor", "329048732", "329048732", False),
    ("spectral_norm", "Spectral Norm", "N=2000 · 10 iters", "std.simd F64x4", "PARITY:spectral_norm", "bench/codegen/spectral_norm.ichor", "1274224152", "1274224152", False),
    ("nbody", "N-Body", "5M steps f64", "pure TCO f64", "bench/grace/nbody.grace", "bench/codegen/nbody.ichor", "-338158298", "-33815829", False),
    ("sum_proved", "Sum Proved", "100M i64 · Z3", "Z3 + std.simd", "PARITY:sum_proved", "bench/codegen/sum_proved.ichor", "12750000000", "12750000000", False),
    ("collatz", "Collatz", "1..=1M steps", "pure TCO scalar", "bench/grace/collatz.grace", "bench/codegen/collatz.ichor", "131434424", "131434424", False),
    ("quicksort_2m", "Quicksort", "2M i64 Hoare", "pure TCO in-place", "bench/grace/quicksort_2m.grace", "bench/codegen/quicksort.ichor", "529663518", "529663518", False),
    ("sieve_50m", "Sieve 50M", "50M byte sieve", "std.bytes + std.simd", "bench/grace/sieve_50m.grace", "bench/codegen/sieve_50m.ichor", "72619546875435", "72619546875435", False),
    ("vec_sum", "Vec Sum", "500×1M reads", "all 500 passes", "bench/grace/vec_sum.grace", "bench/codegen/vec_sum.ichor", "248998078500", "248998078500", True),
    ("tail_lcg", "Tail LCG", "50M tail calls", "all 50M TCO steps", "bench/grace/tail_lcg.grace", "bench/codegen/tailcall.ichor", "1042931114", "1042931114", True),
]


def run_cmd(cmd, cwd=None, env=None):
    p = subprocess.run(cmd, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if p.returncode != 0:
        raise RuntimeError(
            f"Command failed ({p.returncode}): {' '.join(map(str, cmd))}\nSTDOUT:\n{p.stdout}\nSTDERR:\n{p.stderr}"
        )
    return p.stdout.strip()


def detect_cpu() -> str:
    sysname = platform.system()
    if sysname == "Darwin":
        try:
            out = run_cmd(["sysctl", "-n", "machdep.cpu.brand_string"])
            if out:
                return out
        except Exception:
            pass
        return "Apple Silicon"
    try:
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor() or platform.machine()


def ensure_json_payload() -> int:
    PAYLOAD_DIR.mkdir(parents=True, exist_ok=True)
    if not (JSON_PAYLOAD.exists() and JSON_PAYLOAD.stat().st_size == 7_827_791):
        print("Generating 100,000-record (7,827,791 B) RFC 8259 JSON payload...")
        parts = ["["]
        for i in range(100_000):
            comma = "," if i > 0 else ""
            active = "true" if (i & 1) == 0 else "false"
            parts.append(
                f'{comma}{{"id":{i},"name":"user_{i:06d}","score":{(i * 37) % 10000},"active":{active},"tags":["a","b"]}}'
            )
        parts.append("]")
        JSON_PAYLOAD.write_text("".join(parts))
    return JSON_PAYLOAD.stat().st_size


def run_measured(measure_bin: Path, capture_file: Path, cmd, cwd=None):
    p = subprocess.run(
        [str(measure_bin), str(capture_file), *[str(c) for c in cmd]],
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=True,
    )
    parts = p.stdout.strip().split()
    ms = float(parts[0])
    rss_bytes = int(parts[1])
    rc = int(parts[2])
    out = capture_file.read_text(errors="replace").strip() if capture_file.exists() else ""
    if rc != 0:
        raise RuntimeError(f"Binary exited {rc}: {cmd}\nSTDOUT:\n{out}\nSTDERR:\n{p.stderr}")
    return ms, rss_bytes, out


def bench_abba(measure_bin: Path, capture_file: Path, candidates, warmups: int, runs: int):
    expected = {}
    times = {k: [] for k, _, _ in candidates}
    rss = {k: [] for k, _, _ in candidates}

    for _ in range(warmups):
        for k, cmd, cwd in candidates:
            _, _, out = run_measured(measure_bin, capture_file, cmd, cwd=cwd)
            expected[k] = out

    for r in range(runs):
        order = candidates if (r % 2 == 0) else list(reversed(candidates))
        for k, cmd, cwd in order:
            ms, rss_bytes, out = run_measured(measure_bin, capture_file, cmd, cwd=cwd)
            if out != expected[k]:
                raise RuntimeError(f"Non-deterministic output on {k}: {out!r} vs {expected[k]!r}")
            times[k].append(ms)
            rss[k].append(rss_bytes)

    res = {}
    for k, cmd, _ in candidates:
        med_rss = int(statistics.median(rss[k]))
        bin_bytes = os.path.getsize(cmd[0]) if os.path.exists(cmd[0]) else 0
        res[k] = {
            "median_ms": round(statistics.median(times[k]), 3),
            "min_ms": round(min(times[k]), 3),
            "max_ms": round(max(times[k]), 3),
            "rss_bytes": med_rss,
            "rss_mib": round(med_rss / (1024.0 * 1024.0), 2),
            "binary_bytes": bin_bytes,
            "output": expected[k],
        }
    return res


def geomean(vals):
    return math.exp(sum(math.log(v) for v in vals) / len(vals))


def write_csv(payload: dict, out_csv: Path) -> None:
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with out_csv.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow([
            "track", "id", "name", "workload", "sidra_impl", "checksum",
            "sidra_ms", "sidra_rss_mib",
            "grace_ms", "grace_rss_mib",
            "ichor_ms", "ichor_rss_mib",
            "ichor_no_alg_opt_ms",
            "sidra_vs_grace", "sidra_vs_ichor", "grace_vs_ichor",
        ])
        for track in ("stdlib", "codegen"):
            for row in payload[track]:
                w.writerow([
                    track,
                    row["id"],
                    row["name"],
                    row["workload"],
                    row["sidra_impl"],
                    row["checksum"],
                    row["sidra"]["median_ms"],
                    row["sidra"]["rss_mib"],
                    row["grace"]["median_ms"],
                    row["grace"]["rss_mib"],
                    row["ichor"]["median_ms"],
                    row["ichor"]["rss_mib"],
                    row.get("ichor_no_alg_opt", {}).get("median_ms", ""),
                    row["sidra_vs_grace"],
                    row["sidra_vs_ichor"],
                    row["grace_vs_ichor"],
                ])


def fmt_ratio(r: float) -> str:
    if r >= 1.0:
        return f"**{r:.2f}×**"
    return f"{r:.2f}×"


def build_summary_md(payload: dict) -> str:
    m = payload["meta"]
    s = payload["summary"]
    lines = [
        f"## Sidra vs Grace vs Ichor — 17-Workload Suite (`{m.get('runner') or m['os']}`)",
        "",
        "| Field | Value |",
        "| --- | --- |",
        f"| **CPU / OS** | `{m['cpu']}` · `{m['os']}` |",
        f"| **Sidra** | `{m['sidra_version']}` (`-O2 --single-cgu`, zero `Cell`/`while`/`unsafe`/C FFI; official `json/crypto/compress v0.3.1` + `std.*`) |",
        f"| **Grace** | `{m['grace_version']}` (`--release`, tag `{m['grace_ref']}` @ `{m['grace_sha'][:7]}`) |",
        f"| **Ichor** | `{m['ichor_version']}` (`--release`, tag `{m['ichor_ref']}` @ `{m['ichor_sha'][:7]}`) |",
        f"| **Methodology** | Isolated C `vfork()+execvp()+wait4()` · {m['runs_stdlib']}-run stdlib / {m['runs_codegen']}-run codegen ABBA medians · 17/17 exact checksums |",
    ]
    if m.get("compliance"):
        for k, v in m["compliance"].items():
            lines.append(f"| **{k}** | {v} |")
    if m.get("github_run_url"):
        lines.append(f"| **CI Run** | {m['github_run_url']} |")
    lines.extend([
        "",
        f"### Summary — Geometric Mean Speedup (higher = Sidra faster)",
        "",
        "| Track | Sidra vs Ichor (default) | Sidra vs Ichor (strict scalar) | Sidra vs Grace (default) | Sidra vs Grace (no-alg-opt 15/17) | Grace vs Ichor (default) |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
        f"| **01 / Stdlib & Packages (8)** | **{s['stdlib_sidra_vs_ichor']:.2f}×** ({s['stdlib_sidra_beats_ichor']}/8) | **{s['stdlib_sidra_vs_ichor']:.2f}×** | **{s['stdlib_sidra_vs_grace']:.2f}×** ({s['stdlib_sidra_beats_grace']}/8) | **{s['stdlib_sidra_vs_grace']:.2f}×** | {s['stdlib_grace_vs_ichor']:.2f}× |",
        f"| **02 / Core Codegen (9)** | **{s['codegen_sidra_vs_ichor']:.2f}×** ({s['codegen_sidra_beats_ichor']}/9) | **{s['codegen_sidra_vs_ichor_strict']:.2f}×** ({s['codegen_sidra_beats_ichor_strict']}/9) | **{s['codegen_sidra_vs_grace']:.2f}×** ({s['codegen_sidra_beats_grace']}/9) | **{s['codegen_sidra_vs_grace_noalg']:.2f}×** ({s['codegen_sidra_beats_grace_noalg']}/7) | {s['codegen_grace_vs_ichor']:.2f}× |",
        f"| **Overall (17 workloads)** | **{s['overall_sidra_vs_ichor']:.2f}×** ({s['overall_sidra_beats_ichor']}/17) | **{s['overall_sidra_vs_ichor_strict']:.2f}×** ({s['overall_sidra_beats_ichor_strict']}/17) | **{s['overall_sidra_vs_grace']:.2f}×** ({s['overall_sidra_beats_grace']}/17) | **{s['overall_sidra_vs_grace_noalg']:.2f}×** ({s['overall_sidra_beats_grace_noalg']}/15) | {s['overall_grace_vs_ichor']:.2f}× |",
        "",
    ])

    for title, rows in (
        ("### 01 / Stdlib & Official Packages (8 Workloads)", payload["stdlib"]),
        ("### 02 / Core Codegen (9 Workloads)", payload["codegen"]),
    ):
        lines.extend([
            title,
            "",
            "| Workload | Sidra Impl | Sidra (ms / MiB) | Grace (ms / MiB) | Ichor (ms / MiB) | Sidra vs Grace | Sidra vs Ichor |",
            "| --- | --- | ---: | ---: | ---: | ---: | ---: |",
        ])
        for row in rows:
            sr = row["sidra"]
            gr = row["grace"]
            ir = row["ichor"]
            ichor_cell = f"{ir['median_ms']:.2f} ms · {ir['rss_mib']:.1f} MiB"
            if "ichor_no_alg_opt" in row:
                na = row["ichor_no_alg_opt"]
                ichor_cell += f" *(strict: {na['median_ms']:.2f} ms)*"
            lines.append(
                f"| **{row['name']}** ({row['workload']}) | `{row['sidra_impl']}` "
                f"| **{sr['median_ms']:.2f} ms** · {sr['rss_mib']:.1f} MiB "
                f"| {gr['median_ms']:.2f} ms · {gr['rss_mib']:.1f} MiB "
                f"| {ichor_cell} "
                f"| {fmt_ratio(row['sidra_vs_grace'])} "
                f"| {fmt_ratio(row['sidra_vs_ichor'])} |"
            )
        lines.append("")

    lines.append(
        "> **Transparency note on `vec_sum` & `tail_lcg`**: Both Grace and Ichor include compiler-specific algebraic passes that hoist the 500-pass loop in `vec_sum` and replace the 50M-step LCG recurrence in `tail_lcg` with O(log N) affine exponentiation. Sidra executes all 500 passes (`4 GB` reads) and all 50,000,000 tail calls honestly; the summary table reports both default and strict-scalar (`--no-alg-opt`) geometric means."
    )
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sidra-bin", default=os.environ.get("SIDRA_BIN", shutil.which("sidra") or "sidra"))
    ap.add_argument("--grace-bin", default=os.environ.get("GRACE_BIN", shutil.which("grace") or "grace"))
    ap.add_argument("--ichor-bin", default=os.environ.get("ICHOR_BIN", shutil.which("ichor") or "ichor"))
    ap.add_argument("--grace-repo", type=Path, default=Path(os.environ.get("GRACE_REPO", "/tmp/grace-repo")))
    ap.add_argument("--ichor-repo", type=Path, default=Path(os.environ.get("ICHOR_REPO", "/tmp/ichor-repo")))
    ap.add_argument("--runs-stdlib", type=int, default=7)
    ap.add_argument("--runs-codegen", type=int, default=5)
    ap.add_argument("--warmup", type=int, default=1)
    ap.add_argument("--json", type=Path, default=ROOT / ".bench_data" / "results.json")
    ap.add_argument("--csv", type=Path, default=ROOT / ".bench_data" / "results.csv")
    ap.add_argument("--summary-md", type=Path, default=ROOT / ".bench_data" / "summary.md")
    ap.add_argument("--chart", action="store_true")
    ap.add_argument("--chart-out", type=Path, default=ROOT / "assets" / "sidra-vs-grace-vs-ichor.png")
    args = ap.parse_args()

    if not args.grace_repo.exists():
        raise SystemExit(f"Grace repo not found at {args.grace_repo}")
    if not args.ichor_repo.exists():
        raise SystemExit(f"Ichor repo not found at {args.ichor_repo}")

    json_bytes = ensure_json_payload()

    build_env = os.environ.copy()
    if platform.system() == "Darwin":
        build_env.setdefault("MACOSX_DEPLOYMENT_TARGET", "14.0")

    sidra_ver = run_cmd([args.sidra_bin, "--version"])
    grace_ver = run_cmd([args.grace_bin, "--version"])
    ichor_ver = run_cmd([args.ichor_bin, "--version"])

    grace_sha = os.environ.get("GRACE_SHA") or run_cmd(["git", "rev-parse", "HEAD"], cwd=args.grace_repo)
    ichor_sha = os.environ.get("ICHOR_SHA") or run_cmd(["git", "rev-parse", "HEAD"], cwd=args.ichor_repo)
    grace_ref = os.environ.get("GRACE_REF") or run_cmd(["git", "describe", "--tags", "--always"], cwd=args.grace_repo)
    ichor_ref = os.environ.get("ICHOR_REF") or run_cmd(["git", "describe", "--tags", "--always"], cwd=args.ichor_repo)
    sidra_ref = os.environ.get("SIDRA_REF") or sidra_ver.split()[-1]
    sidra_sha = os.environ.get("SIDRA_SHA", "")

    cpu = detect_cpu()
    os_str = f"{platform.system()} {platform.release()} ({platform.machine()})"
    runner = os.environ.get("BENCH_RUNNER", "")

    print(f"Sidra : {sidra_ver}")
    print(f"Grace : {grace_ver} ({grace_ref} @ {grace_sha[:7]})")
    print(f"Ichor : {ichor_ver} ({ichor_ref} @ {ichor_sha[:7]})")
    print(f"CPU   : {cpu}")
    print(f"OS    : {os_str}\n")

    # Fetch Sidra dependencies & run Z3 verify on benchmark kernels
    run_cmd([args.sidra_bin, "fetch"], cwd=SIDRA_DIR, env=build_env)
    for vf in ("sort.sdr", "heap.sdr", "sum_proved.sdr"):
        print(run_cmd([args.sidra_bin, "verify", str(SIDRA_SRC / vf)], cwd=SIDRA_DIR, env=build_env))

    tmp_dir = Path(tempfile.mkdtemp(prefix="sidra_grace_ichor_"))
    try:
        measure_bin = tmp_dir / "measure"
        capture_file = tmp_dir / "child_stdout.txt"
        run_cmd(["clang", "-O2", str(HARNESS_C), "-o", str(measure_bin)])

        for pname, psrc in GRACE_PARITY_SOURCES.items():
            (tmp_dir / f"grace_parity_{pname}.grace").write_text(psrc)

        stdlib_rows = []
        print(f"=== TRACK 1: STDLIB & PACKAGES (8 WORKLOADS, {args.runs_stdlib}-ROUND ABBA) ===")
        for wid, name, workload, simpl, gsrc, isrc, chk in STDLIB_WORKLOADS:
            s_bin = tmp_dir / f"std_s_{wid}"
            g_bin = tmp_dir / f"std_g_{wid}"
            i_bin = tmp_dir / f"std_i_{wid}"
            run_cmd([args.sidra_bin, "build", str(SIDRA_SRC / f"{wid}.sdr"), "-O2", "--single-cgu", "-o", str(s_bin)], cwd=SIDRA_DIR, env=build_env)
            run_cmd([args.grace_bin, "build", str(args.grace_repo / gsrc), "--release", "-o", str(g_bin)], cwd=args.grace_repo)
            run_cmd([args.ichor_bin, "build", "--release", isrc, "-o", str(i_bin)], cwd=args.ichor_repo)

            res = bench_abba(
                measure_bin, capture_file,
                [("sidra", [str(s_bin)], None), ("grace", [str(g_bin)], None), ("ichor", [str(i_bin)], None)],
                warmups=args.warmup, runs=args.runs_stdlib,
            )
            for k in ("sidra", "grace", "ichor"):
                if res[k]["output"] != chk:
                    raise RuntimeError(f"Checksum mismatch on {wid}/{k}: got {res[k]['output']!r}, expected {chk!r}")

            s_vs_g = round(res["grace"]["median_ms"] / res["sidra"]["median_ms"], 2)
            s_vs_i = round(res["ichor"]["median_ms"] / res["sidra"]["median_ms"], 2)
            g_vs_i = round(res["ichor"]["median_ms"] / res["grace"]["median_ms"], 2)
            row = {
                "id": wid,
                "name": name,
                "workload": workload,
                "sidra_impl": simpl,
                "checksum": chk,
                "sidra_vs_grace": s_vs_g,
                "sidra_vs_ichor": s_vs_i,
                "grace_vs_ichor": g_vs_i,
                **res,
            }
            stdlib_rows.append(row)
            print(
                f"  {wid:10s} | Sidra {res['sidra']['median_ms']:7.2f} ms ({res['sidra']['rss_mib']:5.1f}M) "
                f"| Grace {res['grace']['median_ms']:7.2f} ms ({res['grace']['rss_mib']:5.1f}M) "
                f"| Ichor {res['ichor']['median_ms']:7.2f} ms ({res['ichor']['rss_mib']:5.1f}M) "
                f"| vsG {s_vs_g:5.2f}x | vsI {s_vs_i:5.2f}x"
            )

        codegen_rows = []
        print(f"\n=== TRACK 2: CORE CODEGEN (9 WORKLOADS, {args.runs_codegen}-ROUND ABBA) ===")
        for wid, name, workload, simpl, gsrc, isrc, g_chk, i_chk, has_noalg in CODEGEN_WORKLOADS:
            s_bin = tmp_dir / f"cg_s_{wid}"
            g_bin = tmp_dir / f"cg_g_{wid}"
            i_bin = tmp_dir / f"cg_i_{wid}"
            g_path = (
                tmp_dir / f"grace_parity_{gsrc.split(':', 1)[1]}.grace"
                if gsrc.startswith("PARITY:")
                else args.grace_repo / gsrc
            )
            run_cmd([args.sidra_bin, "build", str(SIDRA_SRC / f"{wid}.sdr"), "-O2", "--single-cgu", "-o", str(s_bin)], cwd=SIDRA_DIR, env=build_env)
            run_cmd([args.grace_bin, "build", str(g_path), "--release", "-o", str(g_bin)], cwd=args.grace_repo)
            run_cmd([args.ichor_bin, "build", "--release", isrc, "-o", str(i_bin)], cwd=args.ichor_repo)

            cands = [("sidra", [str(s_bin)], None), ("grace", [str(g_bin)], None), ("ichor", [str(i_bin)], None)]
            if has_noalg:
                i_na_bin = tmp_dir / f"cg_ina_{wid}"
                run_cmd([args.ichor_bin, "build", "--release", "--no-alg-opt", isrc, "-o", str(i_na_bin)], cwd=args.ichor_repo)
                cands.append(("ichor_no_alg_opt", [str(i_na_bin)], None))

            res = bench_abba(measure_bin, capture_file, cands, warmups=args.warmup, runs=args.runs_codegen)
            if res["sidra"]["output"] != g_chk:
                raise RuntimeError(f"Checksum mismatch on {wid}/sidra: got {res['sidra']['output']!r}, expected {g_chk!r}")
            if res["grace"]["output"] != g_chk:
                raise RuntimeError(f"Checksum mismatch on {wid}/grace: got {res['grace']['output']!r}, expected {g_chk!r}")
            if res["ichor"]["output"] != i_chk:
                raise RuntimeError(f"Checksum mismatch on {wid}/ichor: got {res['ichor']['output']!r}, expected {i_chk!r}")
            if has_noalg and res["ichor_no_alg_opt"]["output"] != i_chk:
                raise RuntimeError(f"Checksum mismatch on {wid}/ichor_no_alg_opt")

            s_vs_g = round(res["grace"]["median_ms"] / res["sidra"]["median_ms"], 2)
            s_vs_i = round(res["ichor"]["median_ms"] / res["sidra"]["median_ms"], 2)
            strict_i_ms = res["ichor_no_alg_opt"]["median_ms"] if has_noalg else res["ichor"]["median_ms"]
            s_vs_i_strict = round(strict_i_ms / res["sidra"]["median_ms"], 2)
            g_vs_i = round(res["ichor"]["median_ms"] / res["grace"]["median_ms"], 2)
            row = {
                "id": wid,
                "name": name,
                "workload": workload,
                "sidra_impl": simpl,
                "checksum": g_chk if g_chk == i_chk else f"{g_chk} (1e9) / Ichor {i_chk} (1e8)",
                "has_no_alg_opt": has_noalg,
                "sidra_vs_grace": s_vs_g,
                "sidra_vs_ichor": s_vs_i,
                "sidra_vs_ichor_strict": s_vs_i_strict,
                "grace_vs_ichor": g_vs_i,
                **res,
            }
            codegen_rows.append(row)
            extra = f" (strict Ichor: {res['ichor_no_alg_opt']['median_ms']:.2f} ms -> {s_vs_i_strict:.2f}x)" if has_noalg else ""
            print(
                f"  {wid:14s} | Sidra {res['sidra']['median_ms']:7.2f} ms ({res['sidra']['rss_mib']:5.1f}M) "
                f"| Grace {res['grace']['median_ms']:7.2f} ms ({res['grace']['rss_mib']:5.1f}M) "
                f"| Ichor {res['ichor']['median_ms']:7.2f} ms ({res['ichor']['rss_mib']:5.1f}M) "
                f"| vsG {s_vs_g:5.2f}x | vsI {s_vs_i:5.2f}x{extra}"
            )

        # Geometric means
        std_sg = [r["grace"]["median_ms"] / r["sidra"]["median_ms"] for r in stdlib_rows]
        std_si = [r["ichor"]["median_ms"] / r["sidra"]["median_ms"] for r in stdlib_rows]
        std_gi = [r["ichor"]["median_ms"] / r["grace"]["median_ms"] for r in stdlib_rows]

        cg_sg = [r["grace"]["median_ms"] / r["sidra"]["median_ms"] for r in codegen_rows]
        cg_sg_noalg = [r["grace"]["median_ms"] / r["sidra"]["median_ms"] for r in codegen_rows if not r["has_no_alg_opt"]]
        cg_si = [r["ichor"]["median_ms"] / r["sidra"]["median_ms"] for r in codegen_rows]
        cg_si_strict = [
            (r["ichor_no_alg_opt"]["median_ms"] if r["has_no_alg_opt"] else r["ichor"]["median_ms"]) / r["sidra"]["median_ms"]
            for r in codegen_rows
        ]
        cg_gi = [r["ichor"]["median_ms"] / r["grace"]["median_ms"] for r in codegen_rows]

        summary = {
            "stdlib_sidra_vs_grace": round(geomean(std_sg), 2),
            "stdlib_sidra_vs_ichor": round(geomean(std_si), 2),
            "stdlib_grace_vs_ichor": round(geomean(std_gi), 2),
            "stdlib_sidra_beats_grace": sum(1 for x in std_sg if x >= 1.0),
            "stdlib_sidra_beats_ichor": sum(1 for x in std_si if x >= 1.0),
            "codegen_sidra_vs_grace": round(geomean(cg_sg), 2),
            "codegen_sidra_vs_grace_noalg": round(geomean(cg_sg_noalg), 2),
            "codegen_sidra_vs_ichor": round(geomean(cg_si), 2),
            "codegen_sidra_vs_ichor_strict": round(geomean(cg_si_strict), 2),
            "codegen_grace_vs_ichor": round(geomean(cg_gi), 2),
            "codegen_sidra_beats_grace": sum(1 for x in cg_sg if x >= 1.0),
            "codegen_sidra_beats_grace_noalg": sum(1 for x in cg_sg_noalg if x >= 1.0),
            "codegen_sidra_beats_ichor": sum(1 for x in cg_si if x >= 1.0),
            "codegen_sidra_beats_ichor_strict": sum(1 for x in cg_si_strict if x >= 1.0),
            "overall_sidra_vs_grace": round(geomean(std_sg + cg_sg), 2),
            "overall_sidra_vs_grace_noalg": round(geomean(std_sg + cg_sg_noalg), 2),
            "overall_sidra_vs_ichor": round(geomean(std_si + cg_si), 2),
            "overall_sidra_vs_ichor_strict": round(geomean(std_si + cg_si_strict), 2),
            "overall_grace_vs_ichor": round(geomean(std_gi + cg_gi), 2),
            "overall_sidra_beats_grace": sum(1 for x in (std_sg + cg_sg) if x >= 1.0),
            "overall_sidra_beats_grace_noalg": sum(1 for x in (std_sg + cg_sg_noalg) if x >= 1.0),
            "overall_sidra_beats_ichor": sum(1 for x in (std_si + cg_si) if x >= 1.0),
            "overall_sidra_beats_ichor_strict": sum(1 for x in (std_si + cg_si_strict) if x >= 1.0),
        }

        compliance = {}
        if os.environ.get("JSON_SUITE_SUMMARY"):
            compliance["JSONTestSuite (json.sdr v0.3.1)"] = os.environ["JSON_SUITE_SUMMARY"]
        if os.environ.get("CRYPTO_SPEC_SUMMARY"):
            compliance["RFC 4648 (crypto.sdr v0.3.1)"] = os.environ["CRYPTO_SPEC_SUMMARY"]
        if os.environ.get("COMPRESS_SPEC_SUMMARY"):
            compliance["RFC 3720 CRC-32C (compress.sdr v0.3.1)"] = os.environ["COMPRESS_SPEC_SUMMARY"]

        gh_url = ""
        if os.environ.get("GITHUB_SERVER_URL") and os.environ.get("GITHUB_REPOSITORY") and os.environ.get("GITHUB_RUN_ID"):
            gh_url = f"{os.environ['GITHUB_SERVER_URL']}/{os.environ['GITHUB_REPOSITORY']}/actions/runs/{os.environ['GITHUB_RUN_ID']}"

        payload = {
            "meta": {
                "sidra_version": sidra_ver,
                "sidra_ref": sidra_ref,
                "sidra_sha": sidra_sha,
                "grace_version": grace_ver,
                "grace_ref": grace_ref,
                "grace_sha": grace_sha,
                "ichor_version": ichor_ver,
                "ichor_ref": ichor_ref,
                "ichor_sha": ichor_sha,
                "cpu": cpu,
                "os": os_str,
                "runner": runner,
                "runs_stdlib": args.runs_stdlib,
                "runs_codegen": args.runs_codegen,
                "warmup": args.warmup,
                "json_payload_bytes": json_bytes,
                "compliance": compliance,
                "github_run_url": gh_url,
            },
            "stdlib": stdlib_rows,
            "codegen": codegen_rows,
            "summary": summary,
        }

        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        write_csv(payload, args.csv)
        md = build_summary_md(payload)
        args.summary_md.parent.mkdir(parents=True, exist_ok=True)
        args.summary_md.write_text(md, encoding="utf-8")

        print("\n" + "=" * 72)
        print(f"OVERALL GEOMEAN (17/17): Sidra {summary['overall_sidra_vs_ichor']:.2f}x vs Ichor (strict: {summary['overall_sidra_vs_ichor_strict']:.2f}x) | Sidra {summary['overall_sidra_vs_grace']:.2f}x vs Grace (non-alg 15/17: {summary['overall_sidra_vs_grace_noalg']:.2f}x)")
        print(f"Saved JSON -> {args.json}")
        print(f"Saved CSV  -> {args.csv}")
        print(f"Saved MD   -> {args.summary_md}")

        if args.chart:
            render_script = Path(__file__).resolve().parent / "render_chart.py"
            run_cmd([sys.executable, str(render_script), "--input", str(args.json), "--out", str(args.chart_out)])
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
