#!/usr/bin/env python3
"""
Deterministic corpus generator matching Blood's CLI benchmark suite seeds:
  - log50m.txt    (48.0 MiB, 500,000 log lines; SHA-256: 5cd8bb32...)
  - events.ndjson (14.0 MiB, 100,000 JSON objects, one per line)
  - array15m.json (14.0 MiB, single JSON array of 100,000 objects)
  - sample.csv    (RFC 4180 5-column CSV fixture for WasmGC CSV kernel)

Idempotent: skips generation when all files already exist with expected sizes/hashes.
"""
import hashlib
import sys
import time
from pathlib import Path

EXPECTED_LOG_SHA256 = "5cd8bb327d8124c941add4ff761722957628528ea7ac02b142b62b2ff62663a4"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def generate_log50m(out_path: Path) -> None:
    words = (
        "alpha", "beta", "gamma", "delta", "epsilon", "zeta",
        "eta", "theta", "iota", "kappa", "lambda", "mu",
    )
    s1, s2 = 7, 11
    buf = []
    with out_path.open("wb", buffering=1 << 20) as f:
        for i in range(500_000):
            s1 = (s1 * 251 + 11) % 32749
            s2 = (s2 * 241 + 7) % 32719
            r = s1 * 32719 + s2
            m = r % 20
            lvl = "ERROR" if m == 0 else ("WARN" if m == 1 else ("DEBUG" if m == 2 else "INFO"))
            suffix = " NEEDLE_A" if (i % 997 == 0) else ""
            buf.append(
                f"2026-12-10T12:{(i // 60) % 60:02d}:{i % 60:02d}Z "
                f"level={lvl} svc=svc-{r % 32:02d} host=node-{r % 128:03d} "
                f"req={i % 10_000_000:07d} ms={r % 900 + 1:03d} "
                f"trace={r:08x} msg={words[r % 12]}{suffix}\n"
            )
            if len(buf) == 8192:
                f.write("".join(buf).encode("ascii"))
                buf.clear()
        if buf:
            f.write("".join(buf).encode("ascii"))


def generate_json(ndjson_path: Path, array_path: Path) -> None:
    levels = ("info", "warn", "error", "debug")
    s1, s2 = 23, 17
    nd_buf = []
    arr_buf = ["["]
    with ndjson_path.open("wb", buffering=1 << 20) as fn, array_path.open("wb", buffering=1 << 20) as fa:
        for i in range(1, 100_001):
            s1 = (s1 * 251 + 11) % 32749
            s2 = (s2 * 241 + 7) % 32719
            r = s1 * 32719 + s2
            status = 500 if (r % 10 == 0) else (404 if (r % 5 == 0) else 200)
            ok = "true" if status == 200 else "false"
            obj = (
                f'{{"id":{i},"level":"{levels[r % 4]}","status":{status},'
                f'"ms":{r % 900 + 1},"user":"u{r % 99999:05d}",'
                f'"path":"/api/v1/items/{r % 5000}","shard":{r % 64},'
                f'"ok":{ok},"message":"request {i} completed"}}'
            )
            nd_buf.append(obj + "\n")
            arr_buf.append(obj if i == 1 else "," + obj)
            if len(nd_buf) == 4096:
                fn.write("".join(nd_buf).encode("ascii"))
                fa.write("".join(arr_buf).encode("ascii"))
                nd_buf.clear()
                arr_buf.clear()
        arr_buf.append("]\n")
        if nd_buf:
            fn.write("".join(nd_buf).encode("ascii"))
        fa.write("".join(arr_buf).encode("ascii"))


def generate_sample_csv(csv_path: Path) -> None:
    regs = ("us-east", "us-west", "eu-west", "eu-central", "ap-south")
    s1, s2 = 41, 29
    buf = ["id,region,bytes,ms,status\n"]
    with csv_path.open("wb", buffering=1 << 18) as f:
        for i in range(1, 18_001):
            s1 = (s1 * 251 + 11) % 32749
            s2 = (s2 * 241 + 7) % 32719
            r = s1 * 32719 + s2
            st = 500 if (r % 10 == 0) else 200
            reg = f'"{regs[r % 5]}"' if (i % 7 == 0) else regs[r % 5]
            buf.append(f"{i},{reg},{r % 100000},{r % 2000},{st}\n")
            if len(buf) == 4096:
                f.write("".join(buf).encode("ascii"))
                buf.clear()
        if buf:
            f.write("".join(buf).encode("ascii"))


def ensure_corpora(out_dir: Path, quiet: bool = False) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    log_p = out_dir / "log50m.txt"
    ndj_p = out_dir / "events.ndjson"
    arr_p = out_dir / "array15m.json"
    csv_p = out_dir / "sample.csv"

    need_log = not (log_p.exists() and sha256_file(log_p) == EXPECTED_LOG_SHA256)
    need_json = not (ndj_p.exists() and arr_p.exists() and ndj_p.stat().st_size > 14_000_000 and arr_p.stat().st_size > 14_000_000)
    need_csv = not (csv_p.exists() and csv_p.stat().st_size > 400_000)

    if need_log or need_json or need_csv:
        t0 = time.perf_counter()
        if not quiet:
            print(f"Generating deterministic corpora into {out_dir} ...", flush=True)
        if need_log:
            generate_log50m(log_p)
            got = sha256_file(log_p)
            if got != EXPECTED_LOG_SHA256:
                raise RuntimeError(f"log50m.txt SHA-256 mismatch: {got} != {EXPECTED_LOG_SHA256}")
        if need_json:
            generate_json(ndj_p, arr_p)
        if need_csv:
            generate_sample_csv(csv_p)
        if not quiet:
            print(
                f"  ready in {time.perf_counter() - t0:.2f}s: "
                f"log50m.txt ({log_p.stat().st_size / (1024*1024):.1f} MiB), "
                f"events.ndjson ({ndj_p.stat().st_size / (1024*1024):.1f} MiB), "
                f"array15m.json ({arr_p.stat().st_size / (1024*1024):.1f} MiB)",
                flush=True,
            )

    return {
        "log50m": log_p,
        "events_ndjson": ndj_p,
        "array15m": arr_p,
        "sample_csv": csv_p,
    }


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / ".bench_data" / "corpora"
    ensure_corpora(target)
