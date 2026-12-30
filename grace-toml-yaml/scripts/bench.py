#!/usr/bin/env python3
"""
Sidra vs Grace / TOML v1.0.0 & YAML 1.2 Benchmark Runner
========================================================
Reproduces the isolated C `vfork() + execvp() + wait4()` 5-run median benchmark
comparing pure high-level Sidra against Grace, C++ (toml++ / rapidyaml 0.16),
Zig 0.14 (zig-toml / kubkon/zig-yaml), Odin (Up05/toml_parser / libyaml), and
Rust (toml 0.8 / yaml-rust2) on the exact same 50,000-service corpora.
"""
import argparse
import json
import os
import platform
import shutil
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

from gen_corpus import generate_corpora, sha256_file

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / ".bench_data"
BIN = DATA / "bin"
CORPORA = DATA / "corpora"
SIDRA_DIR = ROOT / "sidra"
HARNESS_SRC = ROOT / "harness" / "measure.c"
MEASURE_BIN = BIN / "measure"


def make_env() -> dict:
    env = dict(os.environ)
    if sys.platform == "darwin" and "MACOSX_DEPLOYMENT_TARGET" not in env:
        env["MACOSX_DEPLOYMENT_TARGET"] = "14.0"
    return env


def run_cmd(cmd: list[str], cwd: Path | None = None, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=str(cwd) if cwd else None, env=make_env(), capture_output=True, text=True, check=check)


def cpu_brand() -> str:
    if sys.platform == "darwin":
        try:
            return run_cmd(["sysctl", "-n", "machdep.cpu.brand_string"]).stdout.strip()
        except Exception:
            pass
    return platform.processor() or platform.machine()


def build_harness() -> None:
    BIN.mkdir(parents=True, exist_ok=True)
    cc = shutil.which("clang") or shutil.which("cc") or shutil.which("gcc")
    if not cc:
        raise RuntimeError("C compiler (clang/cc) required to build wait4() measure harness")
    run_cmd([cc, "-O3", "-Wno-deprecated-declarations", str(HARNESS_SRC), "-o", str(MEASURE_BIN)])


def build_sidra() -> dict:
    info = {}
    # 1. Z3 verification with zero-orphan check
    for name in ("bench_toml.sdr", "bench_yaml.sdr"):
        p = run_cmd(["sidra", "verify", "--check-wired", "--src-root", "src", f"src/{name}"], cwd=SIDRA_DIR)
        info[f"verify_{name}"] = p.stdout.strip().splitlines()[-1] if p.stdout.strip() else "OK"

    # 2. Exhaustive TOML v1.0.0 & YAML 1.2 compliance tests
    pt = run_cmd(["sidra", "run", "--src-root", "src", "tests/spec_tests.sdr"], cwd=SIDRA_DIR)
    info["spec_tests"] = pt.stdout.strip().splitlines()

    # 3. Release builds with L1/L2 effect tier report
    for key, src in (("sidra_toml", "src/bench_toml.sdr"), ("sidra_yaml", "src/bench_yaml.sdr")):
        out_bin = BIN / key
        pb = run_cmd(
            ["sidra", "build", src, "-O3", "--single-cgu", "--report-effects", "-o", str(out_bin)],
            cwd=SIDRA_DIR,
        )
        info[f"effects_{key}"] = [ln.strip() for ln in pb.stdout.splitlines() if ln.strip()]
    return info


def measure_one(bin_path: Path, corpus: Path, runs: int, warmup: int) -> dict:
    with tempfile.NamedTemporaryFile(prefix="bench_out_", suffix=".txt", delete=False) as tf:
        out_path = Path(tf.name)
    try:
        for _ in range(warmup):
            p = run_cmd([str(MEASURE_BIN), str(out_path), str(bin_path), str(corpus)])
            _, _, rc = p.stdout.strip().split()
            if int(rc) != 0:
                raise RuntimeError(f"{bin_path.name} failed warmup rc={rc}")

        e2e_ms, rss_mib = [], []
        stdout_text = ""
        for _ in range(runs):
            p = run_cmd([str(MEASURE_BIN), str(out_path), str(bin_path), str(corpus)])
            ms_s, rss_s, rc_s = p.stdout.strip().split()
            if int(rc_s) != 0:
                raise RuntimeError(f"{bin_path.name} failed rc={rc_s}")
            e2e_ms.append(float(ms_s))
            rss_mib.append(int(rss_s) / 1048576.0)
            stdout_text = out_path.read_text().strip()

        pure_ms = []
        for _ in range(runs):
            p = run_cmd([str(bin_path), str(corpus), "--pure"])
            for line in p.stderr.splitlines():
                if line.startswith("pure_ms="):
                    pure_ms.append(float(line.split("=", 1)[1]))
                    break

        size_bytes = corpus.stat().st_size
        med_e2e = statistics.median(e2e_ms)
        med_pure = statistics.median(pure_ms) if pure_ms else 0.0
        med_rss = statistics.median(rss_mib)
        gbps = (size_bytes / 1e9) / (med_pure / 1e3) if med_pure > 0 else 0.0
        return {
            "e2e_ms": round(med_e2e, 3),
            "e2e_runs": [round(x, 3) for x in e2e_ms],
            "pure_ms": round(med_pure, 3),
            "pure_runs": [round(x, 3) for x in pure_ms],
            "pure_gbps": round(gbps, 3),
            "rss_mib": round(med_rss, 2),
            "stdout": stdout_text,
        }
    finally:
        out_path.unlink(missing_ok=True)


def measure_interleaved(entries: list[tuple[str, Path]], corpus: Path, runs: int, warmup: int) -> dict:
    """Interleave all binaries round-by-round (alternating order) for fair comparison."""
    with tempfile.NamedTemporaryFile(prefix="bench_out_", suffix=".txt", delete=False) as tf:
        out_path = Path(tf.name)
    try:
        # Warmup each binary once
        for name, bin_path in entries:
            for _ in range(warmup):
                p = run_cmd([str(MEASURE_BIN), str(out_path), str(bin_path), str(corpus)])
                _, _, rc = p.stdout.strip().split()
                if int(rc) != 0:
                    raise RuntimeError(f"{name} warmup failed rc={rc}")

        e2e_map = {n: [] for n, _ in entries}
        rss_map = {n: [] for n, _ in entries}
        pure_map = {n: [] for n, _ in entries}
        out_map = {}

        for r in range(runs):
            order = entries if (r % 2 == 0) else list(reversed(entries))
            for name, bin_path in order:
                p = run_cmd([str(MEASURE_BIN), str(out_path), str(bin_path), str(corpus), "--pure"])
                ms_s, rss_s, rc_s = p.stdout.strip().split()
                if int(rc_s) != 0:
                    raise RuntimeError(f"{name} failed rc={rc_s}")
                e2e_map[name].append(float(ms_s))
                rss_map[name].append(int(rss_s) / 1048576.0)
                out_map[name] = out_path.read_text().strip()
                for line in p.stderr.splitlines():
                    if line.startswith("pure_ms="):
                        pure_map[name].append(float(line.split("=", 1)[1]))
                        break

        # 100% byte-for-byte parity gate across every single binary!
        ref_name = entries[0][0]
        ref_out = out_map[ref_name]
        for name, _ in entries[1:]:
            if out_map[name] != ref_out:
                raise RuntimeError(f"PARITY MISMATCH: {name} != {ref_name}\n  {ref_name}: {ref_out}\n  {name}: {out_map[name]}")

        size_bytes = corpus.stat().st_size
        results = {}
        for name, _ in entries:
            med_e2e = statistics.median(e2e_map[name])
            med_pure = statistics.median(pure_map[name]) if pure_map[name] else 0.0
            med_rss = statistics.median(rss_map[name])
            gbps = (size_bytes / 1e9) / (med_pure / 1e3) if med_pure > 0 else 0.0
            results[name] = {
                "e2e_ms": round(med_e2e, 3),
                "e2e_runs": [round(x, 3) for x in e2e_map[name]],
                "pure_ms": round(med_pure, 3),
                "pure_runs": [round(x, 3) for x in pure_map[name]],
                "pure_gbps": round(gbps, 3),
                "rss_mib": round(med_rss, 2),
                "stdout": out_map[name],
            }
        return results
    finally:
        out_path.unlink(missing_ok=True)


def print_section(title: str, results: dict, order: list[tuple[str, str]]) -> None:
    print(f"\n=== {title} ===")
    print(f"{'Implementation':28s} | {'E2E (ms)':>9s} | {'Pure (ms)':>9s} | {'GB/s':>6s} | {'RSS (MiB)':>9s} | {'vs Sidra':>16s}")
    print("-" * 92)
    s_e2e = results["sidra"]["e2e_ms"]
    s_rss = results["sidra"]["rss_mib"]
    for key, label in order:
        if key not in results:
            continue
        r = results[key]
        if key == "sidra":
            rel = "1.00x (baseline)"
        else:
            rel = f"{r['e2e_ms']/s_e2e:.2f}x / {r['rss_mib']/s_rss:.2f}x RAM"
        print(f"{label:28s} | {r['e2e_ms']:9.2f} | {r['pure_ms']:9.2f} | {r['pure_gbps']:6.2f} | {r['rss_mib']:9.2f} | {rel:>16s}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=5, help="Timed runs per binary (default: 5)")
    ap.add_argument("--warmup", type=int, default=1, help="Warmup runs per binary (default: 1)")
    ap.add_argument("--quick", action="store_true", help="Fast smoke run (3 runs, 1 warmup)")
    ap.add_argument("--skip-build", action="store_true", help="Reuse prebuilt binaries in .bench_data/bin")
    ap.add_argument("--chart", action="store_true", help="Also render assets/sidra-vs-grace-toml-yaml.png after benchmarking")
    ap.add_argument("--json", type=str, default=None, help="Output JSON path")
    args = ap.parse_args()
    if args.quick:
        args.runs = 3
        args.warmup = 1

    print(f"CPU: {cpu_brand()} ({platform.system()} {platform.machine()})")
    toml_corpus, yaml_corpus = generate_corpora(CORPORA)
    print(f"TOML corpus: {toml_corpus.stat().st_size:,} B ({toml_corpus.stat().st_size/1048576:.2f} MiB)")
    print(f"YAML corpus: {yaml_corpus.stat().st_size:,} B ({yaml_corpus.stat().st_size/1048576:.2f} MiB)")

    build_harness()
    sidra_info = {}
    if not args.skip_build:
        sidra_info = build_sidra()
        print("Sidra verify (TOML):", sidra_info.get("verify_bench_toml.sdr"))
        print("Sidra verify (YAML):", sidra_info.get("verify_bench_yaml.sdr"))
        for line in sidra_info.get("spec_tests", []):
            print(" ", line)

    # Discover all available prebuilt / freshly built binaries
    toml_candidates = [
        ("sidra", "Sidra 0.9.0 (8B tape)", BIN / "sidra_toml"),
        ("grace", "Grace 0.2.17 (std.toml)", BIN / "grace_toml_nat" if (BIN / "grace_toml_nat").exists() else BIN / "grace_toml"),
        ("zig", "Zig 0.14.1 (zig-toml)", BIN / "zig_toml"),
        ("cpp", "C++ (toml++)", BIN / "cpp_toml"),
        ("odin", "Odin (Up05/toml_parser)", BIN / "odin_toml"),
        ("rust", "Rust 1.101 (toml 0.8)", BIN / "rust_toml"),
    ]
    yaml_candidates = [
        ("sidra", "Sidra 0.9.0 (8B tape)", BIN / "sidra_yaml"),
        ("grace", "Grace 0.2.17 (std.yaml)", BIN / "grace_yaml_nat" if (BIN / "grace_yaml_nat").exists() else BIN / "grace_yaml"),
        ("cpp", "C++ (rapidyaml 0.16)", BIN / "cpp_yaml"),
        ("zig", "Zig 0.14.1 (zig-yaml)", BIN / "zig_yaml"),
        ("odin", "Odin (libyaml)", BIN / "odin_yaml"),
        ("rust", "Rust 1.101 (yaml-rust2)", BIN / "rust_yaml"),
    ]

    toml_active = [(k, p) for k, _, p in toml_candidates if p.exists()]
    yaml_active = [(k, p) for k, _, p in yaml_candidates if p.exists()]

    toml_res = measure_interleaved(toml_active, toml_corpus, args.runs, args.warmup)
    yaml_res = measure_interleaved(yaml_active, yaml_corpus, args.runs, args.warmup)

    print_section(
        f"01 / TOML v1.0.0 ({toml_corpus.stat().st_size/1048576:.2f} MiB · 50,000 [[services]])",
        toml_res,
        [(k, lbl) for k, lbl, _ in toml_candidates],
    )
    print_section(
        f"02 / YAML 1.2 ({yaml_corpus.stat().st_size/1048576:.2f} MiB · 50,000 services)",
        yaml_res,
        [(k, lbl) for k, lbl, _ in yaml_candidates],
    )
    print("\nPARITY: 100% byte-for-byte identical stdout across all implementations!")

    out_json = Path(args.json) if args.json else (DATA / "results.json")
    payload = {
        "cpu": cpu_brand(),
        "os": f"{platform.system()} {platform.machine()}",
        "runs": args.runs,
        "warmup": args.warmup,
        "corpora": {
            "toml_bytes": toml_corpus.stat().st_size,
            "toml_mib": round(toml_corpus.stat().st_size / 1048576.0, 2),
            "toml_sha256": sha256_file(toml_corpus),
            "yaml_bytes": yaml_corpus.stat().st_size,
            "yaml_mib": round(yaml_corpus.stat().st_size / 1048576.0, 2),
            "yaml_sha256": sha256_file(yaml_corpus),
        },
        "sidra_verification": sidra_info,
        "toml": toml_res,
        "yaml": yaml_res,
    }
    out_json.write_text(json.dumps(payload, indent=2) + "\n")
    print(f"Results saved to: {out_json}")
    if args.chart:
        render_py = ROOT / "scripts" / "render_chart.py"
        out_png = ROOT / "assets" / "sidra-vs-grace-toml-yaml.png"
        run_cmd([sys.executable, str(render_py), "--input", str(out_json), "--out", str(out_png)])
        print(f"Chart rendered to: {out_png}")


if __name__ == "__main__":
    main()
