#!/usr/bin/env python3
"""
Render Swiss editorial 4:5 (1600x2000 @ 2x DPR) comparison poster
for the 17-workload Sidra vs Grace vs Ichor suite (8 Stdlib + 9 Codegen).
2-column layout guarantees crisp mobile legibility & 100% zero-crop on X single-image feeds.
"""
import argparse
import html
import json
import os
import platform
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_JSON = ROOT / ".bench_data" / "results.json"
DEFAULT_OUT = ROOT / "assets" / "sidra-vs-grace-vs-ichor.png"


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


def fmt_ms(ms: float) -> str:
    if ms < 1.0:
        return f"{ms:.2f} ms"
    if ms < 10.0:
        return f"{ms:.2f} ms"
    if ms < 100.0:
        return f"{ms:.1f} ms"
    return f"{ms:.0f} ms"


def fmt_ratio(r: float) -> str:
    if r >= 10.0:
        return f"{r:.1f}×"
    return f"{r:.2f}×"


def short_cpu_label(cpu: str, runner: str) -> str:
    c = cpu.replace("(Virtual)", "").replace("(R)", "").replace("(TM)", "").strip()
    c = " ".join(c.split())
    if "EPYC" in c:
        c = " ".join(c.split()[:3])
    if "Intel Xeon" in c:
        c = c.replace("Intel Xeon", "Xeon")
    if runner:
        r = runner.replace("GitHub Actions ", "CI ")
        return f"{c} ({r})"
    return c


def bar_html(kind: str, pct: float, ms: float, rss: float) -> str:
    label = f"{fmt_ms(ms)} · {rss:.1f}M"
    w = max(2.2, min(100.0, pct))
    inside = w >= 48.0
    if inside:
        return (
            f'<div class="bar-line">'
            f'<div class="bar {kind}" style="width:{w:.2f}%;">'
            f'<span class="bv">{html.escape(label)}</span>'
            f'</div></div>'
        )
    return (
        f'<div class="bar-line">'
        f'<div class="bar {kind}" style="width:{w:.2f}%; padding-right:0;"></div>'
        f'<span class="bv-out {kind}">{html.escape(label)}</span>'
        f'</div>'
    )


def row_html(row: dict) -> str:
    s_ms, s_rss = row["sidra"]["median_ms"], row["sidra"]["rss_mib"]
    g_ms, g_rss = row["grace"]["median_ms"], row["grace"]["rss_mib"]
    i_ms, i_rss = row["ichor"]["median_ms"], row["ichor"]["rss_mib"]

    max_ms = max(s_ms, g_ms, i_ms, 0.001)
    s_pct = (s_ms / max_ms) * 100.0
    g_pct = (g_ms / max_ms) * 100.0
    i_pct = (i_ms / max_ms) * 100.0

    # Badge shows Sidra speedup vs Ichor (and vs Grace when Sidra beats Grace)
    vs_i = row["sidra_vs_ichor"]
    vs_g = row["sidra_vs_grace"]
    if row.get("has_no_alg_opt"):
        strict_r = row.get("sidra_vs_ichor_strict", vs_i)
        badge_cls = "mult muted"
        badge_txt = f"{fmt_ratio(strict_r)}*"
    elif vs_g >= 1.0:
        badge_cls = "mult win"
        badge_txt = f"{fmt_ratio(vs_g)} vs G"
    else:
        badge_cls = "mult"
        badge_txt = f"{fmt_ratio(vs_i)} vs I"

    sub_note = f"{row['workload']} · {row['sidra_impl']}"
    return f"""
    <div class="row">
      <div class="row-head">
        <div class="row-left">
          <span class="row-name">{html.escape(row['name'])}</span>
          <span class="row-desc">{html.escape(sub_note)}</span>
        </div>
        <span class="{badge_cls}">{html.escape(badge_txt)}</span>
      </div>
      <div class="bars">
        {bar_html("sidra", s_pct, s_ms, s_rss)}
        {bar_html("grace", g_pct, g_ms, g_rss)}
        {bar_html("ichor", i_pct, i_ms, i_rss)}
      </div>
    </div>
    """


def build_html(data: dict) -> str:
    m = data["meta"]
    s = data["summary"]
    hw_label = short_cpu_label(m.get("cpu", "CPU"), m.get("runner", ""))

    sidra_tag = m.get("sidra_ref", "v0.10.0").lstrip("v")
    grace_tag = m.get("grace_ref", "v0.3.9").lstrip("v")
    ichor_tag = m.get("ichor_ref", "v0.10.2").lstrip("v")

    left_rows = "\n".join(row_html(r) for r in data["stdlib"])
    right_rows = "\n".join(row_html(r) for r in data["codegen"])

    kpi_text = (
        f"VS ICHOR {s['overall_sidra_vs_ichor_strict']:.2f}×* · "
        f"VS GRACE {s['overall_sidra_vs_grace_noalg']:.2f}× (15/17)"
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=800, initial-scale=1" />
<title>Sidra vs Grace vs Ichor — 17-Workload Suite</title>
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
    padding: 32px 36px 26px;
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
  .t-sidra {{ font-size: 36px; font-weight: 900; color: #1450e8; }}
  .t-vs    {{ font-size: 20px; font-weight: 500; color: #a8a298; margin: 0 5px; }}
  .t-grace {{ font-size: 36px; font-weight: 900; color: #111111; }}
  .t-ichor {{ font-size: 36px; font-weight: 900; color: #d92d20; }}

  .pill {{
    border: 1.5px solid #111111;
    padding: 4px 8px;
    font-family: "SF Mono", "JetBrains Mono", "Menlo", "DejaVu Sans Mono", monospace;
    font-size: 9px;
    font-weight: 800;
    letter-spacing: 0.03em;
    color: #111111;
    white-space: nowrap;
    flex-shrink: 0;
  }}

  .sub-row {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 8px;
    margin-top: 8px;
    margin-bottom: 14px;
  }}
  .subtitle {{
    font-size: 10.5px;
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
    gap: 11px;
    font-size: 10.5px;
    font-weight: 700;
    white-space: nowrap;
    flex-shrink: 0;
  }}
  .leg-item {{ display: inline-flex; align-items: center; gap: 4px; }}
  .leg-item.sidra {{ color: #1450e8; }}
  .leg-item.grace {{ color: #111111; }}
  .leg-item.ichor {{ color: #d92d20; }}
  .swatch {{ width: 8px; height: 8px; display: inline-block; }}
  .swatch.sidra {{ background: #1450e8; }}
  .swatch.grace {{ background: #111111; }}
  .swatch.ichor {{ background: #d92d20; }}

  /* 2-Column Swiss Grid */
  .grid {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 24px;
    flex: 1;
    min-height: 0;
  }}
  .col {{
    display: flex;
    flex-direction: column;
    min-width: 0;
  }}
  .col-head {{
    border-top: 1.5px solid #111111;
    padding-top: 6px;
    margin-bottom: 8px;
    display: flex;
    justify-content: space-between;
    align-items: baseline;
  }}
  .col-title {{
    font-family: "SF Mono", "JetBrains Mono", "Menlo", "DejaVu Sans Mono", monospace;
    font-size: 10.5px;
    font-weight: 800;
    letter-spacing: 0.05em;
    color: #111111;
  }}
  .col-meta {{
    font-family: "SF Mono", "JetBrains Mono", "Menlo", "DejaVu Sans Mono", monospace;
    font-size: 9.5px;
    font-weight: 700;
    color: #1450e8;
  }}

  .rows {{
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    flex: 1;
  }}
  .row {{
    padding-bottom: 4px;
  }}
  .row-head {{
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    gap: 6px;
    margin-bottom: 3px;
  }}
  .row-left {{
    display: flex;
    align-items: baseline;
    gap: 5px;
    min-width: 0;
    overflow: hidden;
  }}
  .row-name {{
    font-size: 13px;
    font-weight: 800;
    letter-spacing: -0.02em;
    color: #111111;
    white-space: nowrap;
  }}
  .row-desc {{
    font-family: "SF Mono", "JetBrains Mono", "Menlo", "DejaVu Sans Mono", monospace;
    font-size: 8.5px;
    font-weight: 500;
    color: #8b857b;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }}
  .mult {{
    font-family: "SF Mono", "JetBrains Mono", "Menlo", "DejaVu Sans Mono", monospace;
    font-size: 10.5px;
    font-weight: 800;
    color: #44403c;
    white-space: nowrap;
    flex-shrink: 0;
  }}
  .mult.win {{
    color: #1450e8;
  }}
  .mult.muted {{
    color: #777269;
  }}

  .bars {{
    display: flex;
    flex-direction: column;
    gap: 2.2px;
  }}
  .bar-line {{
    display: flex;
    align-items: center;
    height: 12.5px;
    width: 100%;
  }}
  .bar {{
    height: 12.5px;
    display: flex;
    align-items: center;
    justify-content: flex-end;
    padding-right: 5px;
    flex-shrink: 0;
  }}
  .bar.sidra {{ background: #1450e8; }}
  .bar.grace {{ background: #111111; }}
  .bar.ichor {{ background: #d92d20; }}

  .bv {{
    font-family: "SF Mono", "JetBrains Mono", "Menlo", "DejaVu Sans Mono", monospace;
    font-size: 8.5px;
    font-weight: 700;
    color: #f6f3ec;
    white-space: nowrap;
    letter-spacing: -0.02em;
  }}
  .bv-out {{
    font-family: "SF Mono", "JetBrains Mono", "Menlo", "DejaVu Sans Mono", monospace;
    font-size: 8.5px;
    font-weight: 700;
    margin-left: 5px;
    white-space: nowrap;
    letter-spacing: -0.02em;
  }}
  .bv-out.sidra {{ color: #1450e8; }}
  .bv-out.grace {{ color: #111111; }}
  .bv-out.ichor {{ color: #d92d20; }}

  /* Footer */
  .footer {{
    margin-top: 10px;
    padding-top: 7px;
    border-top: 1px solid #d7d1c6;
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    gap: 10px;
    font-family: "SF Mono", "JetBrains Mono", "Menlo", "DejaVu Sans Mono", monospace;
    font-size: 8.8px;
  }}
  .foot-left {{
    color: #777269;
    white-space: nowrap;
  }}
  .foot-right {{
    color: #111111;
    font-weight: 800;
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
      <span class="t-vs">vs</span>
      <span class="t-grace">Grace</span>
      <span class="t-vs">vs</span>
      <span class="t-ichor">Ichor</span>
    </div>
    <div class="pill">{html.escape(kpi_text)}</div>
  </div>

  <div class="sub-row">
    <div class="subtitle">17 Workloads (8 Stdlib + 9 Codegen) · {html.escape(hw_label)} · lower is better</div>
    <div class="legend">
      <span class="leg-item sidra"><span class="swatch sidra"></span>Sidra {html.escape(sidra_tag)}</span>
      <span class="leg-item grace"><span class="swatch grace"></span>Grace {html.escape(grace_tag)}</span>
      <span class="leg-item ichor"><span class="swatch ichor"></span>Ichor {html.escape(ichor_tag)}</span>
    </div>
  </div>

  <div class="grid">
    <div class="col">
      <div class="col-head">
        <span class="col-title">01 / STDLIB &amp; PACKAGES (8)</span>
        <span class="col-meta">{s['stdlib_sidra_vs_ichor']:.2f}× vs I · {s['stdlib_sidra_vs_grace']:.2f}× vs G</span>
      </div>
      <div class="rows">
        {left_rows}
      </div>
    </div>

    <div class="col">
      <div class="col-head">
        <span class="col-title">02 / CORE CODEGEN (9)</span>
        <span class="col-meta">{s['codegen_sidra_vs_ichor_strict']:.2f}×* vs I · {s['codegen_sidra_vs_grace_noalg']:.2f}× vs G</span>
      </div>
      <div class="rows">
        {right_rows}
      </div>
    </div>
  </div>

  <div class="footer">
    <span class="foot-left">Isolated C wait4() ABBA · 17/17 checksums · *strict scalar (--no-alg-opt on vec_sum/tail_lcg) · Z3 verified</span>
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
    args = ap.parse_args()

    data = json.loads(args.input.read_text(encoding="utf-8"))
    render_png(build_html(data), args.out)
    print(f"Rendered 4:5 chart -> {args.out}")


if __name__ == "__main__":
    main()
