#!/usr/bin/env python3
"""
Deterministic 50,000-service TOML v1.0.0 & YAML 1.2 corpus generator
matching Grace's `std.toml` (7.17 MiB) and `std.yaml` (7.12 MiB) benchmarks.

Both files encode the exact same 50,000 service definitions (strings, integers,
floats, booleans, arrays, comments) so every parser across all languages
produces identical query checksums.
"""
import hashlib
import sys
from pathlib import Path

NUM_SERVICES = 50_000
REGIONS = ("us-east", "us-west", "eu-west", "ap-east")
TAG_SETS = (
    ("prod", "v20"),
    ("prod", "v3"),
    ("stage", "v1"),
    ("edge", "v2"),
)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def generate_corpora(out_dir: Path, force: bool = False) -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    toml_path = out_dir / "services.toml"
    yaml_path = out_dir / "services.yaml"

    if not force and toml_path.exists() and yaml_path.exists():
        if toml_path.stat().st_size > 7_000_000 and yaml_path.stat().st_size > 7_000_000:
            return toml_path, yaml_path

    toml_buf = [
        "# Generated TOML v1.0.0 service registry (50,000 [[services]])\n",
        'title = "service-registry"\n',
        "version = 2026\n\n",
    ]
    yaml_buf = [
        "# Generated YAML 1.2 service registry (50,000 services)\n",
        "title: service-registry\n",
        "version: 2026\n",
        "services:\n",
    ]

    with toml_path.open("wb", buffering=1 << 20) as ft, yaml_path.open("wb", buffering=1 << 20) as fy:
        for i in range(NUM_SERVICES):
            a = (i >> 8) & 255
            b = i & 255
            port = 8000 + (i % 1000)
            workers = (i % 16) + 1
            timeout_tenths = 10 + (i % 90)
            timeout_str = f"{timeout_tenths // 10}.{timeout_tenths % 10}5"
            tls = "true" if (i & 1) == 0 else "false"
            region = REGIONS[i & 3]
            t0, t1 = TAG_SETS[i & 3]
            name = f"service-{i:05d}"
            host = f"10.{(i >> 16) & 255}.{a}.{b}"

            toml_buf.append(
                f"[[services]]\n"
                f'name = "{name}"\n'
                f'host = "{host}"\n'
                f"port = {port}\n"
                f"workers = {workers}\n"
                f"timeout = {timeout_str}\n"
                f"tls = {tls}\n"
                f'region = "{region}"\n'
                f'tags = ["{t0}", "{t1}"]\n\n'
            )
            yaml_buf.append(
                f"  - name: {name}\n"
                f"    host: {host}\n"
                f"    port: {port}\n"
                f"    workers: {workers}\n"
                f"    timeout: {timeout_str}\n"
                f"    tls: {tls}\n"
                f"    region: {region}\n"
                f"    tags: [{t0}, {t1}]\n"
            )
            if len(toml_buf) >= 2048:
                ft.write("".join(toml_buf).encode("ascii"))
                fy.write("".join(yaml_buf).encode("ascii"))
                toml_buf.clear()
                yaml_buf.clear()
        if toml_buf:
            ft.write("".join(toml_buf).encode("ascii"))
            fy.write("".join(yaml_buf).encode("ascii"))

    return toml_path, yaml_path


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    out = Path(args[0]) if args else Path(__file__).resolve().parent.parent / ".bench_data" / "corpora"
    t, y = generate_corpora(out, force="--force" in sys.argv)
    print(f"TOML: {t} ({t.stat().st_size:,} B = {t.stat().st_size / 1048576:.2f} MiB)")
    print(f"YAML: {y} ({y.stat().st_size:,} B = {y.stat().st_size / 1048576:.2f} MiB)")
