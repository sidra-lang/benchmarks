#!/usr/bin/env python3
"""
Render pixel-faithful Swiss editorial 4:5 (1600x2000 @ 2x DPR) comparison chart
matching `Grace / TOML & YAML` with an added Sidra bar on every row.
Optimized for 100% zero-crop display in X (Twitter) iOS & Web single-image feeds.
"""
import argparse
import html
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_JSON = ROOT / ".bench_data" / "results.json"
DEFAULT_OUT = ROOT / "assets" / "sidra-vs-grace-toml-yaml.png"


def find_chrome() -> str:
    env_bin = os.environ.get("CHROME_BIN", "").strip()
    if env_bin and Path(env_bin).exists():
        return env_bin
    candidates = [
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
        shutil.which("google-chrome") or "",
        shutil.which("google-chrome-stable") or "",
        shutil.which("chromium") or "",
        shutil.which("chromium-browser") or "",
    ]
    for c in candidates:
        if c and Path(c).exists():
            return c
    raise RuntimeError("Google Chrome / Chromium binary not found (set CHROME_BIN)")


def fmt_mult(v: float) -> str:
    return f"{v:.1f}×"


def bar_html(kind: str, pct: float, ms: float, rss: float, extra_tag: str = "") -> str:
    # Bar label goes inside bar when wide enough, else outside to the right
    val_str = f"{ms:.2f} ms · {rss:.1f} MiB"
    if extra_tag:
        val_str = f"{val_str}  ({extra_tag})"
    w = max(1.8, min(100.0, pct))
    inside = (w >= 38.0 and not extra_tag) or (w >= 56.0)
    if inside:
        return (
            f'<div class="bar-line">'
            f'<div class="bar {kind}" style="width:{w:.2f}%;">'
            f'<span class="bar-val">{html.escape(val_str)}</span>'
            f'</div></div>'
        )
    return (
        f'<div class="bar-line">'
        f'<div class="bar {kind}" style="width:{w:.2f}%; padding-right:0;"></div>'
        f'<span class="bar-val-out {kind}">{html.escape(val_str)}</span>'
        f'</div>'
    )


def row_html(title: str, desc: str, sidra: dict, grace: dict, opp: dict, is_first_in_section: bool = False) -> str:
    s_ms, s_rss = sidra["e2e_ms"], sidra["rss_mib"]
    g_ms, g_rss = grace["e2e_ms"], grace["rss_mib"]
    o_ms, o_rss = opp["e2e_ms"], opp["rss_mib"]

    max_ms = max(s_ms, g_ms, o_ms)
    s_pct = (s_ms / max_ms) * 100.0
    g_pct = (g_ms / max_ms) * 100.0
    o_pct = (o_ms / max_ms) * 100.0

    speedup = o_ms / s_ms
    ram_mult = o_rss / s_rss
    vs_grace = ""
    if is_first_in_section:
        if g_ms >= s_ms:
            vs_grace = f"{g_ms / s_ms:.1f}× vs Grace"
        else:
            vs_grace = f"{s_ms / g_ms:.1f}× slower vs Grace"

    return f"""
    <div class="row">
      <div class="row-head">
        <div class="row-left">
          <span class="row-name">{html.escape(title)}</span>
          <span class="row-desc">{html.escape(desc)}</span>
        </div>
        <div class="row-right">
          <span class="ram-badge">{ram_mult:.1f}× less RAM</span>
          <span class="mult">{fmt_mult(speedup)}</span>
        </div>
      </div>
      <div class="bars">
        {bar_html("sidra", s_pct, s_ms, s_rss, vs_grace)}
        {bar_html("grace", g_pct, g_ms, g_rss)}
        {bar_html("native", o_pct, o_ms, o_rss)}
      </div>
    </div>
    """


def short_cpu_label(cpu: str, runner: str) -> str:
    c = cpu.replace("(Virtual)", "").replace("(R)", "").replace("(TM)", "").strip()
    c = " ".join(c.split())
    if "EPYC" in c:
        parts = c.split()
        c = " ".join(parts[:3])
    if "Intel Xeon" in c:
        c = c.replace("Intel Xeon", "Xeon")
    if runner:
        r = runner.replace("GitHub Actions ", "CI ")
        return f"{c} ({r})"
    return c


def build_html(data: dict) -> str:
    cpu = data.get("cpu", "Apple Silicon")
    runner = data.get("runner", "")
    runs = data.get("runs", 5)
    os_str = data.get("os", "")
    vers = data.get("versions", {})

    sidra_ver = vers.get("sidra", "0.10.0")
    grace_ver = vers.get("grace", "0.3.8")
    grace_sha = (vers.get("grace_sha") or "")[:7]
    zig_ver = ".".join(vers.get("zig", "0.14.1").split(".")[:2])
    rust_ver = vers.get("rust_short") or vers.get("rust", "1.101")

    sidra_legend = f"Sidra {sidra_ver}"
    grace_legend = f"Grace {grace_ver}" + (f" ({grace_sha})" if grace_sha else "")

    is_arm = ("arm64" in os_str.lower()) or ("aarch64" in os_str.lower())
    cpp_flag = "-mcpu=native" if (is_arm and "darwin" in os_str.lower()) else "-march=native"
    simd_label = "SWAR+NEON" if is_arm else "SWAR+SIMD"

    t = data["toml"]
    y = data["yaml"]
    corp = data["corpora"]

    t_rows = [
        (f"vs Zig {zig_ver}", "zig-toml · -OReleaseFast", "zig"),
        ("vs C++", f"toml++ · clang++ -O3 {cpp_flag}", "cpp"),
        ("vs Odin", "Up05/toml_parser · -o:speed", "odin"),
        (f"vs Rust {rust_ver}", "toml 0.8 · --release lto=true", "rust"),
    ]
    y_rows = [
        ("vs C++", "rapidyaml 0.16 (pre-reserved) · -O3", "cpp"),
        (f"vs Zig {zig_ver}", "kubkon/zig-yaml · -OReleaseFast", "zig"),
        ("vs Odin", "odin-yaml (libyaml) · -o:speed", "odin"),
        (f"vs Rust {rust_ver}", "yaml-rust2 · --release lto=true", "rust"),
    ]

    toml_rows_html = "\n".join(
        row_html(lbl, desc, t["sidra"], t["grace"], t[key], is_first_in_section=(idx == 0))
        for idx, (lbl, desc, key) in enumerate(t_rows)
        if key in t
    )
    yaml_rows_html = "\n".join(
        row_html(lbl, desc, y["sidra"], y["grace"], y[key], is_first_in_section=(idx == 0))
        for idx, (lbl, desc, key) in enumerate(y_rows)
        if key in y
    )

    t_pure = t["sidra"]["pure_ms"]
    t_gbps = t["sidra"]["pure_gbps"]
    y_pure = y["sidra"]["pure_ms"]
    y_gbps = y["sidra"]["pure_gbps"]
    hw_label = short_cpu_label(cpu, runner)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=800, initial-scale=1" />
<title>Sidra vs Grace / TOML &amp; YAML</title>
<style>
  * {{
    box-sizing: border-box;
    margin: 0;
    padding: 0;
  }}
  html, body {{
    width: 800px;
    height: 1000px;
    overflow: hidden;
    background: #f6f3ec;
    color: #111111;
    font-family: "Inter", "SF Pro Display", "Helvetica Neue", "Helvetica", "Liberation Sans", sans-serif;
    -webkit-font-smoothing: antialiased;
  }}
  .poster {{
    width: 800px;
    height: 1000px;
    padding: 40px 50px 34px;
    display: flex;
    flex-direction: column;
  }}

  /* Header */
  .top-row {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 10px;
  }}
  .title-line {{
    display: flex;
    align-items: baseline;
    line-height: 0.98;
    letter-spacing: -0.04em;
    white-space: nowrap;
  }}
  .t-sidra {{
    font-size: 40px;
    font-weight: 900;
    color: #1450e8;
  }}
  .t-amp {{
    font-size: 24px;
    font-weight: 500;
    color: #a8a298;
    margin: 0 5px;
  }}
  .t-grace {{
    font-size: 40px;
    font-weight: 900;
    color: #111111;
  }}
  .t-slash {{
    font-size: 28px;
    font-weight: 400;
    color: #b7b1a7;
    margin: 0 6px;
  }}
  .t-fmt {{
    font-size: 32px;
    font-weight: 900;
    letter-spacing: -0.03em;
    color: #d92d20;
  }}
  .pill {{
    border: 1.5px solid #111111;
    padding: 5px 8px;
    font-family: "SF Mono", "JetBrains Mono", "Menlo", "DejaVu Sans Mono", monospace;
    font-size: 9.5px;
    font-weight: 700;
    letter-spacing: 0.04em;
    color: #111111;
    white-space: nowrap;
    flex-shrink: 0;
  }}

  .sub-row {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 8px;
    margin-top: 10px;
    margin-bottom: 20px;
  }}
  .subtitle {{
    font-size: 11.5px;
    font-weight: 500;
    color: #777269;
    letter-spacing: -0.01em;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }}
  .legend {{
    display: flex;
    align-items: center;
    gap: 12px;
    font-size: 11.5px;
    font-weight: 700;
    letter-spacing: -0.01em;
    white-space: nowrap;
    flex-shrink: 0;
  }}
  .leg-item {{
    display: inline-flex;
    align-items: center;
    gap: 5px;
  }}
  .leg-item.sidra {{ color: #1450e8; }}
  .leg-item.grace {{ color: #111111; }}
  .leg-item.native {{ color: #d92d20; }}
  .swatch {{
    width: 9px;
    height: 9px;
    display: inline-block;
  }}
  .swatch.sidra {{ background: #1450e8; }}
  .swatch.grace {{ background: #111111; }}
  .swatch.native {{ background: #d92d20; }}

  /* Sections */
  .sections {{
    display: flex;
    flex-direction: column;
    gap: 20px;
    flex: 1;
  }}
  .section-head {{
    border-top: 1.5px solid #111111;
    padding-top: 8px;
    margin-bottom: 10px;
    display: flex;
    justify-content: space-between;
    align-items: baseline;
  }}
  .sec-title {{
    font-family: "SF Mono", "JetBrains Mono", "Menlo", "DejaVu Sans Mono", monospace;
    font-size: 11.5px;
    font-weight: 800;
    letter-spacing: 0.06em;
    color: #111111;
  }}
  .sec-meta {{
    font-family: "SF Mono", "JetBrains Mono", "Menlo", "DejaVu Sans Mono", monospace;
    font-size: 11px;
    font-weight: 500;
    color: #777269;
  }}
  .sec-meta strong {{
    color: #1450e8;
    font-weight: 700;
  }}

  /* Rows */
  .rows {{
    display: flex;
    flex-direction: column;
    gap: 12px;
  }}
  .row-head {{
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    margin-bottom: 5px;
  }}
  .row-left {{
    display: flex;
    align-items: baseline;
    gap: 8px;
    min-width: 0;
  }}
  .row-name {{
    font-size: 16.5px;
    font-weight: 800;
    letter-spacing: -0.025em;
    color: #111111;
  }}
  .row-desc {{
    font-family: "SF Mono", "JetBrains Mono", "Menlo", "DejaVu Sans Mono", monospace;
    font-size: 10.5px;
    font-weight: 500;
    color: #8b857b;
    letter-spacing: -0.01em;
  }}
  .row-right {{
    display: flex;
    align-items: baseline;
    gap: 9px;
    flex-shrink: 0;
  }}
  .ram-badge {{
    font-family: "SF Mono", "JetBrains Mono", "Menlo", "DejaVu Sans Mono", monospace;
    font-size: 10.5px;
    font-weight: 600;
    color: #6b665d;
  }}
  .mult {{
    font-size: 20px;
    font-weight: 900;
    line-height: 1;
    letter-spacing: -0.03em;
    font-variant-numeric: tabular-nums;
    color: #1450e8;
    display: inline-block;
    transform: scaleX(0.88);
    transform-origin: right baseline;
  }}

  /* 3 Bars per row */
  .bars {{
    display: flex;
    flex-direction: column;
    gap: 3.5px;
  }}
  .bar-line {{
    display: flex;
    align-items: center;
    height: 16.5px;
    width: 100%;
  }}
  .bar {{
    height: 16.5px;
    display: flex;
    align-items: center;
    justify-content: flex-end;
    padding-right: 7px;
    flex-shrink: 0;
  }}
  .bar.sidra  {{ background: #1450e8; }}
  .bar.grace  {{ background: #111111; }}
  .bar.native {{ background: #d92d20; }}

  .bar-val {{
    font-family: "SF Mono", "JetBrains Mono", "Menlo", "DejaVu Sans Mono", monospace;
    font-size: 10.5px;
    font-weight: 700;
    color: #f6f3ec;
    white-space: nowrap;
    letter-spacing: -0.01em;
  }}
  .bar-val-out {{
    font-family: "SF Mono", "JetBrains Mono", "Menlo", "DejaVu Sans Mono", monospace;
    font-size: 10.5px;
    font-weight: 700;
    margin-left: 7px;
    white-space: nowrap;
    letter-spacing: -0.01em;
  }}
  .bar-val-out.sidra  {{ color: #1450e8; }}
  .bar-val-out.grace  {{ color: #111111; }}
  .bar-val-out.native {{ color: #d92d20; }}

  /* Footer */
  .footer {{
    margin-top: auto;
    padding-top: 9px;
    border-top: 1px solid #d7d1c6;
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    gap: 12px;
    font-family: "SF Mono", "JetBrains Mono", "Menlo", "DejaVu Sans Mono", monospace;
    font-size: 10px;
  }}
  .foot-left {{
    color: #777269;
    letter-spacing: -0.01em;
    white-space: nowrap;
  }}
  .foot-right {{
    color: #111111;
    font-weight: 800;
    letter-spacing: -0.01em;
    white-space: nowrap;
    flex-shrink: 0;
  }}
</style>
</head>
<body>
<div class="poster">
  <div class="top-row">
    <div class="title-line">
      <span class="t-sidra">Sidra</span>
      <span class="t-amp">vs</span>
      <span class="t-grace">Grace</span>
      <span class="t-slash">/</span>
      <span class="t-fmt">TOML &amp; YAML</span>
    </div>
    <div class="pill">VS RUST · ZIG · ODIN · C++</div>
  </div>

  <div class="sub-row">
    <div class="subtitle">E2E Parse+Query · {html.escape(hw_label)} · lower is better</div>
    <div class="legend">
      <span class="leg-item sidra"><span class="swatch sidra"></span>{html.escape(sidra_legend)}</span>
      <span class="leg-item grace"><span class="swatch grace"></span>{html.escape(grace_legend)}</span>
      <span class="leg-item native"><span class="swatch native"></span>Native -O3</span>
    </div>
  </div>

  <div class="sections">
    <div class="section">
      <div class="section-head">
        <span class="sec-title">01 / STD.TOML (TOML V1.0.0)</span>
        <span class="sec-meta">{corp['toml_mib']:.2f} MiB · 50,000 [[services]] · <strong>{t_pure:.2f} ms pure ({t_gbps:.2f} GB/s)</strong></span>
      </div>
      <div class="rows">
        {toml_rows_html}
      </div>
    </div>

    <div class="section">
      <div class="section-head">
        <span class="sec-title">02 / STD.YAML (YAML 1.2)</span>
        <span class="sec-meta">{corp['yaml_mib']:.2f} MiB · 50,000 services · <strong>{y_pure:.2f} ms pure ({y_gbps:.2f} GB/s)</strong></span>
      </div>
      <div class="rows">
        {yaml_rows_html}
      </div>
    </div>
  </div>

  <div class="footer">
    <span class="foot-left">Isolated C wait4() · {runs}-run median · Official toml/yaml.sdr v0.3.0 · Z3 verified</span>
    <span class="foot-right">github.com/sidra-lang/benchmarks</span>
  </div>
</div>
</body>
</html>
"""


def render_png(html_text: str, out_png: Path) -> None:
    chrome_bin = find_chrome()
    out_png.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="chrome_chart_") as td:
        html_path = Path(td) / "chart.html"
        profile_dir = Path(td) / "profile"
        html_path.write_text(html_text, encoding="utf-8")
        cmd = [
            chrome_bin,
            "--headless=new",
            "--disable-gpu",
            "--no-first-run",
            "--no-default-browser-check",
            "--hide-scrollbars",
            f"--user-data-dir={profile_dir}",
            "--force-device-scale-factor=2",
            "--window-size=800,1000",
            f"--screenshot={out_png.resolve()}",
        ]
        if platform.system() == "Linux":
            cmd.append("--no-sandbox")
        cmd.append(html_path.as_uri())
        res = subprocess.run(cmd, check=False, capture_output=True, text=True)
        if not out_png.exists() or out_png.stat().st_size == 0:
            raise RuntimeError(f"Chrome screenshot failed (rc={res.returncode}): {res.stderr}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", type=Path, default=DEFAULT_JSON)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--html-out", type=Path, default=None)
    args = ap.parse_args()

    data = json.loads(args.input.read_text())
    html_text = build_html(data)
    if args.html_out:
        args.html_out.parent.mkdir(parents=True, exist_ok=True)
        args.html_out.write_text(html_text, encoding="utf-8")
    render_png(html_text, args.out)
    print(f"Rendered chart -> {args.out}")


if __name__ == "__main__":
    main()
