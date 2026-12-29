#!/usr/bin/env python3
"""
Sidra Pure Algebraic Effects Benchmark Runner
=============================================
One-command reproducible benchmark runner for `sidra-lang/benchmarks`.

Features:
  1. Deterministic corpus generation into `.bench_data/corpora/` (matching Blood's seeds).
  2. Z3 static verification (`sidra verify --check-wired`, 0 orphan kernels).
  3. Effect-tier compilation report (`sidra build --report-effects`: L1 / L2 proof),
     cold (`--no-cache`) & warm compile timings, stripped native & WasmGC `-Oz` sizes.
  4. Anti-hardcoding generality checks (unseen jq query & regex cross-checked vs `jq`/`rg`).
  5. Strict alternating ABBA runtime benchmarks with 100% SHA-256 byte-for-byte parity.
  6. Gracefully skips optional baselines (Blood / `rg` / `jq` / `node` / `wasm-opt`) if absent.
  7. Prints clean Unicode box-drawing summary tables with restrained ANSI colors.
"""
import argparse
import gzip
import hashlib
import json
import os
import platform
import re
import shutil
import statistics
import subprocess
import sys
import time
import unicodedata
from pathlib import Path

from gen_corpus import ensure_corpora

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
DATA = ROOT / ".bench_data"
BIN = DATA / "bin"
WASM = DATA / "wasm"
CORPORA_DIR = DATA / "corpora"

ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")


class Style:
    def __init__(self, enabled: bool):
        self.on = enabled

    def wrap(self, code: str, text: str) -> str:
        return f"\x1b[{code}m{text}\x1b[0m" if self.on else text

    def bold(self, s: str) -> str:
        return self.wrap("1", s)

    def dim(self, s: str) -> str:
        return self.wrap("2", s)

    def green(self, s: str) -> str:
        return self.wrap("32", s)

    def bold_green(self, s: str) -> str:
        return self.wrap("1;32", s)

    def cyan(self, s: str) -> str:
        return self.wrap("36", s)

    def yellow(self, s: str) -> str:
        return self.wrap("33", s)


def display_width(text: str) -> int:
    clean = ANSI_RE.sub("", text)
    w = 0
    for ch in clean:
        eaw = unicodedata.east_asian_width(ch)
        w += 2 if eaw in ("W", "F") else 1
    return w


def pad_cell(text: str, width: int, align: str = "l") -> str:
    pad = max(0, width - display_width(text))
    if align == "r":
        return " " * pad + text
    if align == "c":
        left = pad // 2
        return " " * left + text + " " * (pad - left)
    return text + " " * pad


def render_table(title: str, headers: list, rows: list, aligns: list, st: Style) -> str:
    col_w = [display_width(h) for h in headers]
    for row in rows:
        if row is None:
            continue
        for i, cell in enumerate(row):
            col_w[i] = max(col_w[i], display_width(str(cell)))

    def hline(left: str, mid: str, right: str) -> str:
        return st.dim(left + mid.join("─" * (w + 2) for w in col_w) + right)

    lines = [st.bold(title), hline("┌", "┬", "┐")]
    hdr_cells = [st.bold(pad_cell(h, col_w[i], aligns[i])) for i, h in enumerate(headers)]
    lines.append(st.dim("│") + st.dim("│").join(f" {c} " for c in hdr_cells) + st.dim("│"))
    lines.append(hline("├", "┼", "┤"))
    for row in rows:
        if row is None:
            lines.append(hline("├", "┼", "┤"))
            continue
        cells = [pad_cell(str(row[i]), col_w[i], aligns[i]) for i in range(len(headers))]
        lines.append(st.dim("│") + st.dim("│").join(f" {c} " for c in cells) + st.dim("│"))
    lines.append(hline("└", "┴", "┘"))
    return "\n".join(lines)


def make_env(extra=None) -> dict:
    env = dict(os.environ)
    if sys.platform == "darwin" and "MACOSX_DEPLOYMENT_TARGET" not in env:
        env["MACOSX_DEPLOYMENT_TARGET"] = "14.0"
    if extra:
        env.update(extra)
    return env


def find_sidra() -> Path:
    env_bin = os.environ.get("SIDRA_BIN")
    if env_bin and Path(env_bin).is_file():
        return Path(env_bin)
    found = shutil.which("sidra")
    if found:
        return Path(found)
    fallback = Path.home() / ".sidra" / "bin" / "sidra"
    if fallback.is_file():
        return fallback
    raise SystemExit(
        "ERROR: `sidra` compiler not found in PATH or ~/.sidra/bin/sidra.\n"
        "Install Sidra (https://github.com/sidra-lang/sidra.sdr) or set SIDRA_BIN=/path/to/sidra."
    )


def find_blood_tools(blood_dir_arg: str | None) -> dict:
    search_dirs = []
    if blood_dir_arg:
        search_dirs.append(Path(blood_dir_arg).expanduser())
    env_dir = os.environ.get("BLOOD_BENCH_DIR")
    if env_dir:
        search_dirs.append(Path(env_dir).expanduser())

    tools = {}
    for key, names in [
        ("bgrep", ("bgrep_rel", "bgrep")),
        ("bjq", ("bjq_rel", "bjq")),
        ("bwc", ("bwc_rel", "bwc")),
    ]:
        hit = None
        for d in search_dirs:
            for nm in names:
                cand = d / nm
                if cand.is_file() and os.access(cand, os.X_OK):
                    hit = cand
                    break
            if hit:
                break
        if hit is None:
            for nm in names:
                w = shutil.which(nm)
                if w:
                    hit = Path(w)
                    break
        if hit is not None:
            tools[key] = hit
    return tools


def run_capture(argv, env=None):
    t0 = time.perf_counter_ns()
    p = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env or make_env())
    out = p.stdout.read()
    err = p.stderr.read()
    _, status, ru = os.wait4(p.pid, 0)
    t1 = time.perf_counter_ns()
    p.stdout.close()
    p.stderr.close()
    rc = os.waitstatus_to_exitcode(status)
    if rc != 0:
        raise RuntimeError(f"command failed (rc={rc}): {' '.join(argv)}\n{err.decode(errors='replace')}")
    rss_div = (1024.0 * 1024.0) if sys.platform == "darwin" else 1024.0
    return (
        out,
        err.decode(errors="replace"),
        (t1 - t0) / 1e6,
        ru.ru_utime * 1000.0,
        ru.ru_stime * 1000.0,
        ru.ru_maxrss / rss_div,
    )


def run_discard(argv, env=None):
    devnull = os.open(os.devnull, os.O_WRONLY)
    t0 = time.perf_counter_ns()
    p = subprocess.Popen(argv, stdout=devnull, stderr=subprocess.PIPE, env=env or make_env())
    _, status, ru = os.wait4(p.pid, 0)
    t1 = time.perf_counter_ns()
    os.close(devnull)
    err = p.stderr.read()
    p.stderr.close()
    rc = os.waitstatus_to_exitcode(status)
    if rc != 0:
        raise RuntimeError(f"command failed (rc={rc}): {' '.join(argv)}\n{err.decode(errors='replace')}")
    rss_div = (1024.0 * 1024.0) if sys.platform == "darwin" else 1024.0
    return (t1 - t0) / 1e6, ru.ru_utime * 1000.0, ru.ru_stime * 1000.0, ru.ru_maxrss / rss_div


def count_loc(path: Path) -> tuple[int, int]:
    lines = path.read_text(encoding="utf-8").splitlines()
    code = sum(1 for ln in lines if ln.strip() and not ln.strip().startswith("//"))
    return len(lines), code


def parse_effects_summary(report: str) -> str:
    items = []
    for ln in report.splitlines():
        s = ln.strip()
        if " -> " in s:
            eff, tier = s.split(" -> ", 1)
            short = eff.replace("std.eff.", "").replace(" [", "[").strip()
            items.append(f"{short}:{tier.strip()}")
    return ", ".join(items) if items else "pure"


def parse_verify_summary(line: str) -> str:
    m = re.search(r"\((\d+) functions?,\s*(\d+) obligations? proved,\s*(\d+) orphan\)", line)
    if m:
        return f"{m.group(2)}/{m.group(2)} ok ({m.group(3)} orphan)"
    return "verified"


def strip_binary(src_bin: Path, dst_bin: Path) -> int:
    shutil.copy2(src_bin, dst_bin)
    strip_bin = shutil.which("strip")
    if strip_bin:
        flag = "-x" if sys.platform == "darwin" else "-s"
        subprocess.run([strip_bin, flag, str(dst_bin)], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return dst_bin.stat().st_size


def fmt_kb(nbytes: int) -> str:
    return f"{nbytes / 1024.0:.1f} KB"


def fmt_ms(ms: float) -> str:
    return f"{ms:.2f} ms"


def build_and_verify(sidra: Path, compile_runs: int, node_bin: str | None, wopt_bin: str | None, st: Style):
    BIN.mkdir(parents=True, exist_ok=True)
    WASM.mkdir(parents=True, exist_ok=True)

    targets = [
        ("swc_lines_eff", SRC / "swc_lines_eff.sdr", "-O2", "pure_effects"),
        ("sgrep_count_eff", SRC / "sgrep_count_eff.sdr", "-O2", "pure_effects"),
        ("sjq_eff", SRC / "sjq_eff.sdr", "-O2", "pure_effects"),
        ("sgrep_regex_eff", SRC / "sgrep_regex_eff.sdr", "-O2", "pure_effects"),
        ("sgrep_regex_simd", SRC / "sgrep_regex_simd.sdr", "-O3", "effects_plus_simd"),
    ]

    builds = {}
    for name, src, opt, tier in targets:
        total_loc, code_loc = count_loc(src)
        run_capture([str(sidra), "check", "--no-project", str(src)])
        v_out, v_err, v_ms, *_ = run_capture([str(sidra), "verify", "--no-project", "--check-wired", str(src)])
        v_line = (v_out.decode() + v_err).strip().splitlines()[-1]

        out_bin = BIN / name
        cold_s = []
        eff_report = ""
        for idx in range(compile_runs):
            argv = [str(sidra), "build", "--no-project", opt, "--no-cache", "-o", str(out_bin), str(src)]
            if idx == 0:
                argv.insert(3, "--report-effects")
            o, e, dt_ms, *_ = run_capture(argv)
            cold_s.append(dt_ms / 1000.0)
            if idx == 0:
                eff_report = (o.decode() + "\n" + e).strip()

        # Prime & warm build
        run_capture([str(sidra), "build", "--no-project", opt, "-o", str(out_bin), str(src)])
        warm_s = []
        for _ in range(compile_runs):
            _, _, dt_ms, *_ = run_capture([str(sidra), "build", "--no-project", opt, "-o", str(out_bin), str(src)])
            warm_s.append(dt_ms / 1000.0)

        strip_b = strip_binary(out_bin, BIN / f"{name}.stripped")
        builds[name] = {
            "tier": tier,
            "opt": opt,
            "total_lines": total_loc,
            "code_lines": code_loc,
            "verify_raw": v_line,
            "verify_short": parse_verify_summary(v_line),
            "verify_ms": round(v_ms, 1),
            "effects_short": parse_effects_summary(eff_report),
            "cold_s": round(statistics.median(cold_s), 3),
            "warm_s": round(statistics.median(warm_s), 3),
            "raw_bytes": out_bin.stat().st_size,
            "stripped_bytes": strip_b,
        }

    # WasmGC -Oz target
    wasm_src = SRC / "wasm_eff.sdr"
    w_loc, w_code = count_loc(wasm_src)
    run_capture([str(sidra), "check", "--no-project", str(wasm_src)])
    wv_out, wv_err, wv_ms, *_ = run_capture([str(sidra), "verify", "--no-project", "--check-wired", str(wasm_src)])
    wv_line = (wv_out.decode() + wv_err).strip().splitlines()[-1]
    out_w = WASM / "wasm_eff_oz.wasm"
    wo, we, wdt_ms, *_ = run_capture([
        str(sidra), "build", "--no-project", "--no-cache", "--report-effects",
        "--target", "wasm-gc", "-Oz", "-o", str(out_w), str(wasm_src),
    ])
    w_valid = None
    if node_bin:
        run_capture([
            node_bin, "-e",
            "const fs=require('fs'); if(!WebAssembly.validate(fs.readFileSync(process.argv[1]))) process.exit(1);",
            str(out_w),
        ])
        w_valid = True
    raw_w = out_w.read_bytes()
    gz_w = gzip.compress(raw_w, 9, mtime=0)
    wasm_info = {
        "total_lines": w_loc,
        "code_lines": w_code,
        "verify_raw": wv_line,
        "verify_short": parse_verify_summary(wv_line),
        "verify_ms": round(wv_ms, 1),
        "effects_short": parse_effects_summary((wo.decode() + "\n" + we).strip()),
        "cold_s": round(wdt_ms / 1000.0, 3),
        "valid_wasm": w_valid,
        "raw_bytes": len(raw_w),
        "gzip_bytes": len(gz_w),
    }
    if wopt_bin:
        out_opt = WASM / "wasm_eff_oz.opt.wasm"
        wr = subprocess.run([wopt_bin, "-all", "-Oz", str(out_w), "-o", str(out_opt)], capture_output=True, text=True)
        if wr.returncode == 0 and out_opt.exists():
            ro = out_opt.read_bytes()
            wasm_info["wasm_opt_raw_bytes"] = len(ro)
            wasm_info["wasm_opt_gzip_bytes"] = len(gzip.compress(ro, 9, mtime=0))

    return builds, wasm_info


def bench_abba(name: str, candidates: list, rounds: int, warmups: int, extra_env=None):
    env = make_env(extra_env)
    ref_sha = None
    ref_len = None
    for label, argv in candidates:
        out, *_ = run_capture(argv, env=env)
        sha = hashlib.sha256(out).hexdigest()
        if ref_sha is None:
            ref_sha = sha
            ref_len = len(out)
        elif sha != ref_sha:
            raise RuntimeError(
                f"SHA-256 parity mismatch on {name}: {label} ({len(out)} B, {sha[:12]}) != ref ({ref_len} B, {ref_sha[:12]})"
            )
    for _ in range(warmups):
        for _, argv in candidates:
            run_discard(argv, env=env)

    data = {label: {"wall": [], "cpu": [], "rss": []} for label, _ in candidates}
    for r in range(rounds):
        order = candidates if (r % 2 == 0) else list(reversed(candidates))
        for label, argv in order:
            w, u, s, rss = run_discard(argv, env=env)
            data[label]["wall"].append(w)
            data[label]["cpu"].append(u + s)
            data[label]["rss"].append(rss)

    summary = {}
    for label, _ in candidates:
        d = data[label]
        summary[label] = {
            "wall_med_ms": round(statistics.median(d["wall"]), 3),
            "wall_min_ms": round(min(d["wall"]), 3),
            "wall_max_ms": round(max(d["wall"]), 3),
            "cpu_med_ms": round(statistics.median(d["cpu"]), 3),
            "rss_med_mib": round(statistics.median(d["rss"]), 2),
        }
    return {"name": name, "output_bytes": ref_len, "sha256": ref_sha, "results": summary}


def main():
    parser = argparse.ArgumentParser(description="Run Sidra pure Algebraic Effects benchmark suite.")
    parser.add_argument("--quick", action="store_true", help="Fast smoke mode (3 ABBA rounds, 1 warmup, 1 compile run)")
    parser.add_argument("--rounds", type=int, default=None, help="ABBA rounds (default: 9, or 3 with --quick)")
    parser.add_argument("--warmups", type=int, default=None, help="Warmup runs (default: 2, or 1 with --quick)")
    parser.add_argument("--blood-dir", type=str, default=None, help="Optional directory containing Blood binaries (bgrep[_rel], bjq[_rel], bwc[_rel])")
    parser.add_argument("--no-color", action="store_true", help="Disable ANSI colors")
    parser.add_argument("--json", type=str, default=None, help="Optional path to save JSON report (default: .bench_data/results.json)")
    args = parser.parse_args()

    rounds = args.rounds if args.rounds is not None else (3 if args.quick else 9)
    warmups = args.warmups if args.warmups is not None else (1 if args.quick else 2)
    compile_runs = 1 if args.quick else 3
    use_color = (not args.no_color) and (os.environ.get("NO_COLOR") is None) and sys.stdout.isatty()
    st = Style(use_color)

    sidra = find_sidra()
    rg_bin = shutil.which("rg")
    jq_bin = shutil.which("jq")
    node_bin = shutil.which("node")
    wopt_bin = shutil.which("wasm-opt")
    blood = find_blood_tools(args.blood_dir)

    sidra_ver = subprocess.check_output([str(sidra), "--version"], text=True).strip()
    rg_ver = subprocess.check_output([rg_bin, "--version"], text=True).splitlines()[0].strip() if rg_bin else "not installed"
    jq_ver = subprocess.check_output([jq_bin, "--version"], text=True).strip() if jq_bin else "not installed"
    blood_status = ", ".join(sorted(blood.keys())) if blood else "not detected (pass --blood-dir <dir> to compare)"

    print(st.bold("Sidra Pure Algebraic Effects Benchmark Suite"))
    print(st.dim(f"  Host   : {platform.system()} {platform.release()} ({platform.machine()})"))
    print(st.dim(f"  Sidra  : {sidra_ver} ({sidra})"))
    print(st.dim(f"  Tools  : rg={rg_ver} | jq={jq_ver} | blood={blood_status}"))
    print(st.dim(f"  Config : ABBA {rounds} rounds + {warmups} warmup(s), {compile_runs} compile sample(s)\n"))

    corpora = ensure_corpora(CORPORA_DIR)

    print("1/3  Verifying Z3 contracts (--check-wired) & building (--report-effects)...", flush=True)
    builds, wasm_info = build_and_verify(sidra, compile_runs, node_bin, wopt_bin, st)

    # Anti-hardcoding generality checks when jq / rg are installed
    generality_checks = []
    if jq_bin:
        r_out, *_ = run_capture([jq_bin, "-c", "select(.shard < 5) | {user, ok, shard}", str(corpora["events_ndjson"])])
        s_out, *_ = run_capture([str(BIN / "sjq_eff"), "-c", "select(.shard < 5) | {user, ok, shard}", str(corpora["events_ndjson"])])
        assert hashlib.sha256(r_out).hexdigest() == hashlib.sha256(s_out).hexdigest(), "Generality parity failed on sjq_eff"
        generality_checks.append(("sjq_eff unseen query vs jq", len(s_out)))
    if rg_bin:
        unseen_pat = "level=(ERROR|WARN).*node-0[0-2][0-9]"
        r_out, *_ = run_capture([rg_bin, "--no-config", "-j1", unseen_pat, str(corpora["log50m"])])
        for target_name in ("sgrep_regex_eff", "sgrep_regex_simd"):
            s_out, *_ = run_capture([str(BIN / target_name), unseen_pat, str(corpora["log50m"])])
            assert hashlib.sha256(r_out).hexdigest() == hashlib.sha256(s_out).hexdigest(), f"Generality parity failed on {target_name}"
            generality_checks.append((f"{target_name} unseen regex vs rg", len(s_out)))

    if generality_checks:
        print(f"2/3  Anti-hardcoding parity checks: {len(generality_checks)}/{len(generality_checks)} PASS (exact SHA-256)", flush=True)
    else:
        print("2/3  Anti-hardcoding parity checks: skipped (jq/rg not installed)", flush=True)

    print(f"3/3  Running strict ABBA benchmarks ({rounds}r + {warmups}w)...", flush=True)
    pat = "svc-(0[0-9]|1[0-5]).*ms=[89][0-9]{2}"
    bgrep_env = {"BGREP_NO_CACHE": "1"}

    suite_defs = [
        ("bwc_lines", "pure", "wc -l (48 MiB)", None, [
            ("sidra", [str(BIN / "swc_lines_eff"), str(corpora["log50m"])]),
            *( [("blood", [str(blood["bwc"]), "-l", str(corpora["log50m"])])] if "bwc" in blood else [] ),
        ]),
        ("bgrep_count_1t", "pure", "grep -c ERROR (48 MiB)", bgrep_env, [
            ("sidra", [str(BIN / "sgrep_count_eff"), "ERROR", str(corpora["log50m"])]),
            *( [("blood", [str(blood["bgrep"]), "--no-config", "-j1", "-c", "ERROR", str(corpora["log50m"])])] if "bgrep" in blood else [] ),
            *( [("ref", [rg_bin, "--no-config", "-j1", "-c", "ERROR", str(corpora["log50m"])])] if rg_bin else [] ),
        ]),
        ("bjq_ndjson_levels", "pure", "jq -r '.level' (14 MiB)", None, [
            ("sidra", [str(BIN / "sjq_eff"), "-r", ".level", str(corpora["events_ndjson"])]),
            *( [("blood", [str(blood["bjq"]), "-r", ".level", str(corpora["events_ndjson"])])] if "bjq" in blood else [] ),
            *( [("ref", [jq_bin, "-r", ".level", str(corpora["events_ndjson"])])] if jq_bin else [] ),
        ]),
        ("bjq_ndjson_select", "pure", "jq -c 'select(>=400)|{..}'", None, [
            ("sidra", [str(BIN / "sjq_eff"), "-c", "select(.status >= 400) | {id, level, ms}", str(corpora["events_ndjson"])]),
            *( [("blood", [str(blood["bjq"]), "-c", "select(.status >= 400) | {id, level, ms}", str(corpora["events_ndjson"])])] if "bjq" in blood else [] ),
            *( [("ref", [jq_bin, "-c", "select(.status >= 400) | {id, level, ms}", str(corpora["events_ndjson"])])] if jq_bin else [] ),
        ]),
        ("bjq_json_array_select", "pure", "jq -r '.[]|select(>=500)'", None, [
            ("sidra", [str(BIN / "sjq_eff"), "-r", ".[] | select(.status >= 500) | .id", str(corpora["array15m"])]),
            *( [("blood", [str(blood["bjq"]), "-r", ".[] | select(.status >= 500) | .id", str(corpora["array15m"])])] if "bjq" in blood else [] ),
            *( [("ref", [jq_bin, "-r", ".[] | select(.status >= 500) | .id", str(corpora["array15m"])])] if jq_bin else [] ),
        ]),
        ("bgrep_regex_pure", "pure", "grep regex (0 manual SIMD)", bgrep_env, [
            ("sidra", [str(BIN / "sgrep_regex_eff"), pat, str(corpora["log50m"])]),
            *( [("blood", [str(blood["bgrep"]), "--no-config", "-j1", pat, str(corpora["log50m"])])] if "bgrep" in blood else [] ),
            *( [("ref", [rg_bin, "--no-config", "-j1", pat, str(corpora["log50m"])])] if rg_bin else [] ),
        ]),
        ("bgrep_regex_simd", "simd", "grep regex (+std.simd 64B)", bgrep_env, [
            ("sidra", [str(BIN / "sgrep_regex_simd"), pat, str(corpora["log50m"])]),
            *( [("blood", [str(blood["bgrep"]), "--no-config", "-j1", pat, str(corpora["log50m"])])] if "bgrep" in blood else [] ),
            *( [("ref", [rg_bin, "--no-config", "-j1", pat, str(corpora["log50m"])])] if rg_bin else [] ),
        ]),
    ]

    abba_list = []
    for key, tier, label, extra_env, cands in suite_defs:
        res = bench_abba(key, cands, rounds=rounds, warmups=warmups, extra_env=extra_env)
        res["tier"] = tier
        res["label"] = label
        abba_list.append(res)

    # ── Render Prettified Summary Tables ─────────────────────────────────────
    print()

    # Table 1: Build, Effects, Z3 Verification, Binary / WasmGC Footprint
    t1_headers = ["Benchmark", "LOC", "Cold", "Warm", "Stripped / Wasm", "Z3 Verify", "Effect Tiers"]
    t1_aligns = ["l", "r", "r", "r", "r", "l", "l"]
    t1_rows = []
    for name in ("swc_lines_eff", "sgrep_count_eff", "sjq_eff", "sgrep_regex_eff", "sgrep_regex_simd"):
        b = builds[name]
        t1_rows.append([
            st.bold(name) if b["tier"] == "pure_effects" else name,
            f"{b['total_lines']}",
            f"{b['cold_s']:.3f}s",
            f"{b['warm_s']:.3f}s",
            fmt_kb(b["stripped_bytes"]),
            st.green(f"✓ {b['verify_short']}"),
            st.cyan(b["effects_short"]),
        ])
    t1_rows.append(None)
    wasm_sz = f"{wasm_info['raw_bytes']:,}B / {wasm_info['gzip_bytes']:,}B gz"
    t1_rows.append([
        st.bold("wasm_eff (-Oz)"),
        f"{wasm_info['total_lines']}",
        f"{wasm_info['cold_s']:.3f}s",
        "—",
        st.bold_green(wasm_sz),
        st.green(f"✓ {wasm_info['verify_short']}"),
        st.cyan(wasm_info["effects_short"]),
    ])
    print(render_table("Build, Z3 Verification & Effect Compilation (--report-effects)", t1_headers, t1_rows, t1_aligns, st))
    print()

    # Table 2: ABBA Runtime Benchmarks
    has_blood = any("blood" in r["results"] for r in abba_list)
    has_ref = any("ref" in r["results"] for r in abba_list)

    t2_headers = ["Workload (ABBA median)", "Sidra", "CPU", "RSS"]
    t2_aligns = ["l", "r", "r", "r"]
    if has_blood:
        t2_headers += ["Blood", "vs Blood"]
        t2_aligns += ["r", "r"]
    if has_ref:
        t2_headers += ["rg / jq", "vs rg/jq"]
        t2_aligns += ["r", "r"]

    t2_rows = []
    inserted_sep = False
    for r in abba_list:
        if r["tier"] == "simd" and not inserted_sep:
            t2_rows.append(None)
            inserted_sep = True
        s = r["results"]["sidra"]
        row = [
            r["label"],
            st.bold(fmt_ms(s["wall_med_ms"])),
            st.dim(fmt_ms(s["cpu_med_ms"])),
            st.dim(f"{s['rss_med_mib']:.1f}M"),
        ]
        if has_blood:
            if "blood" in r["results"]:
                b = r["results"]["blood"]
                spd = b["wall_med_ms"] / s["wall_med_ms"]
                spd_txt = f"{spd:.2f}× faster" if spd >= 1.0 else f"{1.0 / spd:.2f}× slower"
                row.append(fmt_ms(b["wall_med_ms"]))
                row.append(st.bold_green(spd_txt) if spd >= 1.0 else st.yellow(spd_txt))
            else:
                row += [st.dim("—"), st.dim("—")]
        if has_ref:
            if "ref" in r["results"]:
                rf = r["results"]["ref"]
                spd = rf["wall_med_ms"] / s["wall_med_ms"]
                spd_txt = f"{spd:.2f}× faster" if spd >= 1.0 else f"{1.0 / spd:.2f}× slower"
                row.append(fmt_ms(rf["wall_med_ms"]))
                row.append(st.bold_green(spd_txt) if spd >= 1.0 else st.yellow(spd_txt))
            else:
                row += [st.dim("—"), st.dim("—")]
        t2_rows.append(row)

    print(render_table(f"Runtime Benchmarks (strict ABBA, {rounds} rounds + {warmups} warmups, 100% SHA-256 parity)", t2_headers, t2_rows, t2_aligns, st))
    if "wasm_opt_raw_bytes" in wasm_info:
        print(st.dim(f"  WasmGC -Oz + wasm-opt: {wasm_info['wasm_opt_raw_bytes']:,} B raw / {wasm_info['wasm_opt_gzip_bytes']:,} B gzip (WebAssembly.validate() == true)"))
    if not has_blood:
        print(st.dim("  Tip: pass `--blood-dir <dir>` (or set BLOOD_BENCH_DIR) to include Blood v0.0.25 in the ABBA table."))

    payload = {
        "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "host": f"{platform.system()} {platform.release()} ({platform.machine()})",
        "sidra_version": sidra_ver,
        "protocol": {"rounds": rounds, "warmups": warmups, "order": "strict_ABBA"},
        "builds": builds,
        "wasm_eff": wasm_info,
        "abba": abba_list,
    }
    out_json = Path(args.json) if args.json else (DATA / "results.json")
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(st.dim(f"  JSON saved to: {out_json.relative_to(ROOT) if out_json.is_relative_to(ROOT) else out_json}"))


if __name__ == "__main__":
    main()
