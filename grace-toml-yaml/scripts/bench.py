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
import csv
import json
import os
import platform
import re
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


def probe_version(cmd: list[str]) -> str:
    try:
        p = run_cmd(cmd, check=False)
        out = (p.stdout or p.stderr or "").strip()
        return out.splitlines()[0].strip() if out else ""
    except Exception:
        return ""


def extract_semver(text: str, keep_patch: bool = True) -> str:
    m = re.search(r"(\d+)\.(\d+)(?:\.(\d+))?", text)
    if not m:
        return ""
    if keep_patch and m.group(3) is not None:
        return f"{m.group(1)}.{m.group(2)}.{m.group(3)}"
    return f"{m.group(1)}.{m.group(2)}"


def collect_versions() -> dict:
    sidra_bin = os.environ.get("SIDRA_BIN") or shutil.which("sidra") or "sidra"
    grace_bin = os.environ.get("GRACE_BIN") or shutil.which("grace") or ""
    zig_bin = os.environ.get("ZIG_BIN") or shutil.which("zig") or ""
    odin_bin = os.environ.get("ODIN_BIN") or shutil.which("odin") or ""
    rustc_bin = shutil.which("rustc") or ""
    clang_bin = shutil.which("clang++") or ""

    sidra_raw = probe_version([sidra_bin, "--version"])
    grace_raw = probe_version([grace_bin, "--version"]) if grace_bin else os.environ.get("GRACE_VERSION", "")
    zig_raw = probe_version([zig_bin, "version"]) if zig_bin else ""
    odin_raw = probe_version([odin_bin, "version"]) if odin_bin else ""
    rust_raw = probe_version([rustc_bin, "--version"]) if rustc_bin else ""
    clang_raw = probe_version([clang_bin, "--version"]) if clang_bin else ""

    sidra_ver = extract_semver(sidra_raw, keep_patch=True) or "0.12.0"
    grace_ver = extract_semver(grace_raw, keep_patch=True) or os.environ.get("GRACE_REF", "").lstrip("v") or "0.3.8"
    zig_ver = extract_semver(zig_raw, keep_patch=True) or "0.14.1"
    rust_ver = extract_semver(rust_raw, keep_patch=True) or "1.101"

    return {
        "sidra": sidra_ver,
        "sidra_raw": sidra_raw,
        "sidra_ref": os.environ.get("SIDRA_REF", ""),
        "sidra_sha": os.environ.get("SIDRA_SHA", ""),
        "grace": grace_ver,
        "grace_raw": grace_raw,
        "grace_ref": os.environ.get("GRACE_REF", ""),
        "grace_sha": os.environ.get("GRACE_SHA", ""),
        "zig": zig_ver,
        "zig_raw": zig_raw,
        "odin_raw": odin_raw,
        "rust": rust_ver,
        "rust_short": extract_semver(rust_raw, keep_patch=False) or "1.101",
        "rust_raw": rust_raw,
        "clang_raw": clang_raw,
    }


def cpu_brand() -> str:
    if sys.platform == "darwin":
        try:
            brand = run_cmd(["sysctl", "-n", "machdep.cpu.brand_string"]).stdout.strip()
            if brand:
                return brand
        except Exception:
            pass
    elif sys.platform.startswith("linux"):
        try:
            for ln in Path("/proc/cpuinfo").read_text(errors="ignore").splitlines():
                if ln.lower().startswith("model name"):
                    return ln.split(":", 1)[1].strip()
        except Exception:
            pass
    return platform.processor() or platform.machine()


def github_run_url() -> str:
    server = os.environ.get("GITHUB_SERVER_URL", "").strip()
    repo = os.environ.get("GITHUB_REPOSITORY", "").strip()
    run_id = os.environ.get("GITHUB_RUN_ID", "").strip()
    if server and repo and run_id:
        return f"{server}/{repo}/actions/runs/{run_id}"
    return ""


def build_harness() -> None:
    BIN.mkdir(parents=True, exist_ok=True)
    cc = shutil.which("clang") or shutil.which("cc") or shutil.which("gcc")
    if not cc:
        raise RuntimeError("C compiler (clang/cc) required to build wait4() measure harness")
    run_cmd([cc, "-O3", "-Wno-deprecated-declarations", str(HARNESS_SRC), "-o", str(MEASURE_BIN)])


def build_sidra() -> dict:
    info = {}
    sidra_bin = os.environ.get("SIDRA_BIN") or shutil.which("sidra") or "sidra"
    # 0. Fetch pinned official `toml.sdr` v0.3.1 & `yaml.sdr` v0.3.1 packages
    run_cmd([sidra_bin, "fetch"], cwd=SIDRA_DIR)

    # 1. Z3 verification on benchmark entrypoints & official packages
    for name in ("bench_toml.sdr", "bench_yaml.sdr"):
        p = run_cmd([sidra_bin, "verify", f"src/{name}"], cwd=SIDRA_DIR)
        out_lines = [ln.strip() for ln in p.stdout.splitlines() if ln.strip()]
        info[f"verify_{name}"] = out_lines[-1] if out_lines else "OK"

    # 2. Spec smoke tests against official `toml` & `yaml` packages
    pt = run_cmd([sidra_bin, "run", "tests/spec_tests.sdr"], cwd=SIDRA_DIR)
    info["spec_tests"] = [ln.strip() for ln in pt.stdout.splitlines() if ln.strip()]

    # 3. Release builds with L1/L2 effect tier report
    for key, src in (("sidra_toml", "src/bench_toml.sdr"), ("sidra_yaml", "src/bench_yaml.sdr")):
        out_bin = BIN / key
        pb = run_cmd(
            [sidra_bin, "build", src, "-O3", "--single-cgu", "--report-effects", "-o", str(out_bin)],
            cwd=SIDRA_DIR,
        )
        info[f"effects_{key}"] = [ln.strip() for ln in pb.stdout.splitlines() if ln.strip()]
    return info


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
                raise RuntimeError(
                    f"PARITY MISMATCH: {name} != {ref_name}\n  {ref_name}: {ref_out}\n  {name}: {out_map[name]}"
                )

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


def write_csv(path: Path, toml_res: dict, yaml_res: dict, toml_order: list, yaml_order: list) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["format", "key", "label", "e2e_ms", "pure_ms", "pure_gbps", "rss_mib", "vs_sidra_e2e", "vs_sidra_rss"])
        for fmt, res, order in (("toml", toml_res, toml_order), ("yaml", yaml_res, yaml_order)):
            s_e2e = res["sidra"]["e2e_ms"]
            s_rss = res["sidra"]["rss_mib"]
            for key, label in order:
                if key not in res:
                    continue
                r = res[key]
                w.writerow([
                    fmt,
                    key,
                    label,
                    f"{r['e2e_ms']:.3f}",
                    f"{r['pure_ms']:.3f}",
                    f"{r['pure_gbps']:.3f}",
                    f"{r['rss_mib']:.2f}",
                    f"{r['e2e_ms'] / s_e2e:.2f}",
                    f"{r['rss_mib'] / s_rss:.2f}",
                ])


def format_summary_md(payload: dict, toml_order: list, yaml_order: list) -> str:
    v = payload["versions"]
    c = payload["corpora"]
    sv = payload.get("sidra_verification", {})

    def fmt_ver(raw: str, sha: str = "", extra: str = "") -> str:
        s = raw or "n/a"
        # Strip leading absolute path from tools like `/Users/runner/.../odin version ...`
        if s.startswith("/") and " version " in s:
            s = "odin version " + s.split(" version ", 1)[1]
        parts = []
        if sha:
            parts.append(f"`{sha[:10]}`")
        if extra:
            parts.append(extra)
        suffix = f" ({', '.join(parts)})" if parts else ""
        return f"`{s}`{suffix}"

    lines = [
        "## Sidra vs Grace / TOML v1.0.0 & YAML 1.2 Benchmark",
        "",
        "| Metadata | Value |",
        "| --- | --- |",
        f"| **Runner / OS** | `{payload.get('runner') or payload['os']}` (`{payload['os']}`) |",
        f"| **CPU** | `{payload['cpu']}` |",
        f"| **Protocol** | Isolated C `vfork() + execvp() + wait4()`, `{payload['runs']}`-run ABBA interleaved median, `100%` byte-for-byte stdout parity |",
        f"| **Sidra** | {fmt_ver(v.get('sidra_raw') or v.get('sidra', ''), v.get('sidra_sha', ''), '`-O3 --single-cgu`, official `toml.sdr v0.3.1` / `yaml.sdr v0.3.1`')} |",
        f"| **Grace** | {fmt_ver(v.get('grace_raw') or v.get('grace', ''), v.get('grace_sha', ''), '`--release`')} |",
        f"| **C++** | {fmt_ver(v.get('clang_raw') or 'clang++', '', '`-O3`, `toml++` / `rapidyaml 0.16`')} |",
        f"| **Zig** | {fmt_ver(v.get('zig_raw') or v.get('zig', ''), '', '`-OReleaseFast`, `zig-toml` / `kubkon/zig-yaml`')} |",
        f"| **Odin** | {fmt_ver(v.get('odin_raw') or 'odin', '', '`-o:speed`, `Up05/toml_parser` / `libyaml`')} |",
        f"| **Rust** | {fmt_ver(v.get('rust_raw') or v.get('rust', ''), '', '`--release lto=true`, `toml 0.8` / `yaml-rust2`')} |",
    ]
    if payload.get("github_run_url"):
        lines.append(f"| **CI Run** | {payload['github_run_url']} |")
    lines.append("")

    for sec_title, res, order in (
        (f"### 01 / TOML v1.0.0 (`{c['toml_mib']:.2f} MiB` · `{c['toml_bytes']:,} B` · `50,000 [[services]]`)", payload["toml"], toml_order),
        (f"### 02 / YAML 1.2 (`{c['yaml_mib']:.2f} MiB` · `{c['yaml_bytes']:,} B` · `50,000 services`)", payload["yaml"], yaml_order),
    ):
        lines.append(sec_title)
        lines.append("")
        lines.append("| Implementation | End-to-End (`wait4()`) | Pure Parse | Pure Throughput | Peak RSS (`ru_maxrss`) | Sidra Advantage |")
        lines.append("| --- | ---: | ---: | ---: | ---: | ---: |")
        s_e2e = res["sidra"]["e2e_ms"]
        s_rss = res["sidra"]["rss_mib"]
        for key, label in order:
            if key not in res:
                continue
            r = res[key]
            if key == "sidra":
                rel = "**1.00× (baseline)**"
            else:
                e_ratio = r["e2e_ms"] / s_e2e
                m_ratio = r["rss_mib"] / s_rss
                e_txt = f"{e_ratio:.2f}× faster" if e_ratio >= 1.0 else f"{1.0 / e_ratio:.2f}× slower"
                m_txt = f"{m_ratio:.2f}× less RAM" if m_ratio >= 1.0 else f"{1.0 / m_ratio:.2f}× more RAM"
                rel = f"**{e_txt} · {m_txt}**"
            lines.append(
                f"| {label} | {r['e2e_ms']:.2f} ms | {r['pure_ms']:.2f} ms | {r['pure_gbps']:.2f} GB/s | {r['rss_mib']:.2f} MiB | {rel} |"
            )
        lines.append("")

    lines.append("### Verification & Official Compliance Gate")
    lines.append("")
    if sv.get("verify_bench_toml.sdr"):
        lines.append(f"- **Z3 TOML**: `{sv['verify_bench_toml.sdr']}`")
    if sv.get("verify_bench_yaml.sdr"):
        lines.append(f"- **Z3 YAML**: `{sv['verify_bench_yaml.sdr']}`")
    for line in sv.get("spec_tests", []):
        lines.append(f"- **Spec Suite**: `{line}`")
    comp = payload.get("compliance", {})
    if comp.get("toml_test"):
        lines.append(f"- **Official BurntSushi `toml-test` v2.2.0 (`-toml=1.0`)**: `{comp['toml_test']}`")
    if comp.get("yaml_test_suite"):
        lines.append(f"- **Official `yaml-test-suite` (`data` branch)**: `{comp['yaml_test_suite']}`")
    sample_out = payload["toml"]["sidra"].get("stdout", "")
    lines.append(f"- **Byte-for-Byte Parity**: `PASS` across all implementations (`{sample_out}`)")
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=5, help="Timed runs per binary (default: 5)")
    ap.add_argument("--warmup", type=int, default=1, help="Warmup runs per binary (default: 1)")
    ap.add_argument("--quick", action="store_true", help="Fast smoke run (3 runs, 1 warmup)")
    ap.add_argument("--skip-build", action="store_true", help="Reuse prebuilt binaries in .bench_data/bin")
    ap.add_argument("--chart", action="store_true", help="Also render assets/sidra-vs-grace-toml-yaml.png after benchmarking")
    ap.add_argument("--json", type=str, default=None, help="Output JSON path")
    ap.add_argument("--csv", type=str, default=None, help="Output CSV path")
    ap.add_argument("--summary-md", type=str, default=None, help="Write Markdown summary table to file")
    ap.add_argument("--toml-test-summary", type=str, default="", help="Optional official toml-test pass summary")
    ap.add_argument("--yaml-suite-summary", type=str, default="", help="Optional official yaml-test-suite pass summary")
    args = ap.parse_args()
    if args.quick:
        args.runs = 3
        args.warmup = 1

    versions = collect_versions()
    print(f"CPU: {cpu_brand()} ({platform.system()} {platform.machine()})")
    print(f"Sidra: {versions['sidra_raw'] or versions['sidra']}")
    if versions["grace_raw"] or versions["grace"]:
        print(f"Grace: {versions['grace_raw'] or versions['grace']}")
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

    s_ver = versions["sidra"]
    g_ver = versions["grace"]
    z_ver = versions["zig"]
    r_ver = versions["rust_short"]

    # Discover all available prebuilt / freshly built binaries
    toml_candidates = [
        ("sidra", f"Sidra {s_ver} (toml.sdr v0.3.1)", BIN / "sidra_toml"),
        ("grace", f"Grace {g_ver} (std.toml)", BIN / "grace_toml_nat" if (BIN / "grace_toml_nat").exists() else BIN / "grace_toml"),
        ("zig", f"Zig {z_ver} (zig-toml)", BIN / "zig_toml"),
        ("cpp", "C++ (toml++)", BIN / "cpp_toml"),
        ("odin", "Odin (Up05/toml_parser)", BIN / "odin_toml"),
        ("rust", f"Rust {r_ver} (toml 0.8)", BIN / "rust_toml"),
    ]
    yaml_candidates = [
        ("sidra", f"Sidra {s_ver} (yaml.sdr v0.3.1)", BIN / "sidra_yaml"),
        ("grace", f"Grace {g_ver} (std.yaml)", BIN / "grace_yaml_nat" if (BIN / "grace_yaml_nat").exists() else BIN / "grace_yaml"),
        ("cpp", "C++ (rapidyaml 0.16)", BIN / "cpp_yaml"),
        ("zig", f"Zig {z_ver} (zig-yaml)", BIN / "zig_yaml"),
        ("odin", "Odin (libyaml)", BIN / "odin_yaml"),
        ("rust", f"Rust {r_ver} (yaml-rust2)", BIN / "rust_yaml"),
    ]

    toml_active = [(k, p) for k, _, p in toml_candidates if p.exists()]
    yaml_active = [(k, p) for k, _, p in yaml_candidates if p.exists()]

    toml_res = measure_interleaved(toml_active, toml_corpus, args.runs, args.warmup)
    yaml_res = measure_interleaved(yaml_active, yaml_corpus, args.runs, args.warmup)

    toml_order = [(k, lbl) for k, lbl, _ in toml_candidates]
    yaml_order = [(k, lbl) for k, lbl, _ in yaml_candidates]

    print_section(
        f"01 / TOML v1.0.0 ({toml_corpus.stat().st_size/1048576:.2f} MiB · 50,000 [[services]])",
        toml_res,
        toml_order,
    )
    print_section(
        f"02 / YAML 1.2 ({yaml_corpus.stat().st_size/1048576:.2f} MiB · 50,000 services)",
        yaml_res,
        yaml_order,
    )
    print("\nPARITY: 100% byte-for-byte identical stdout across all implementations!")

    out_json = Path(args.json) if args.json else (DATA / "results.json")
    out_csv = Path(args.csv) if args.csv else (DATA / "results.csv")
    payload = {
        "cpu": cpu_brand(),
        "os": f"{platform.system()} {platform.machine()}",
        "runner": os.environ.get("BENCH_RUNNER", ""),
        "github_run_url": github_run_url(),
        "runs": args.runs,
        "warmup": args.warmup,
        "versions": versions,
        "corpora": {
            "toml_bytes": toml_corpus.stat().st_size,
            "toml_mib": round(toml_corpus.stat().st_size / 1048576.0, 2),
            "toml_sha256": sha256_file(toml_corpus),
            "yaml_bytes": yaml_corpus.stat().st_size,
            "yaml_mib": round(yaml_corpus.stat().st_size / 1048576.0, 2),
            "yaml_sha256": sha256_file(yaml_corpus),
        },
        "sidra_verification": sidra_info,
        "compliance": {
            "toml_test": args.toml_test_summary or os.environ.get("TOML_TEST_SUMMARY", ""),
            "yaml_test_suite": args.yaml_suite_summary or os.environ.get("YAML_SUITE_SUMMARY", ""),
        },
        "toml": toml_res,
        "yaml": yaml_res,
    }
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(payload, indent=2) + "\n")
    write_csv(out_csv, toml_res, yaml_res, toml_order, yaml_order)
    print(f"Results saved to: {out_json} and {out_csv}")

    if args.summary_md:
        md_path = Path(args.summary_md)
        md_path.parent.mkdir(parents=True, exist_ok=True)
        md_path.write_text(format_summary_md(payload, toml_order, yaml_order) + "\n", encoding="utf-8")
        print(f"Summary saved to: {md_path}")

    if args.chart:
        render_py = ROOT / "scripts" / "render_chart.py"
        out_png = ROOT / "assets" / "sidra-vs-grace-toml-yaml.png"
        run_cmd([sys.executable, str(render_py), "--input", str(out_json), "--out", str(out_png)])
        print(f"Chart rendered to: {out_png}")


if __name__ == "__main__":
    main()
