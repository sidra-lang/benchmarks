# Sidra vs Grace / TOML v1.0.0 & YAML 1.2 Benchmark

Public, CI-reproducible end-to-end **TOML v1.0.0 & YAML 1.2** benchmark (`50,000` service entries, `7.17 MiB` each) comparing **pure Sidra (`0.10.0`) using the official [`sidra-lang/toml.sdr` `v0.3.0`](https://github.com/sidra-lang/toml.sdr/releases/tag/v0.3.0) and [`sidra-lang/yaml.sdr` `v0.3.0`](https://github.com/sidra-lang/yaml.sdr/releases/tag/v0.3.0) packages** against **Grace `0.3.8`** (`b51efdb`, self-hosted native compiler + pure-Grace `std.toml` & `std.yaml`, `--release`) and four native `-O3` language ecosystems (**C++ `toml++` / `rapidyaml 0.16`**, **Zig `0.14.1` `zig-toml` / `kubkon/zig-yaml`**, **Odin `Up05/toml_parser` / `libyaml`**, **Rust `1.100.1` `toml 0.8` / `yaml-rust2`**).

There are **zero hand-rolled parsers** in this benchmark repository: [`sidra/src/bench_toml.sdr`](sidra/src/bench_toml.sdr) and [`sidra/src/bench_yaml.sdr`](sidra/src/bench_yaml.sdr) are ~85-line drivers that depend on the published official `toml` (`v0.3.0`) and `yaml` (`v0.3.0`) packages via [`sidra/sidra.toml`](sidra/sidra.toml) + [`sidra/sidra.lock`](sidra/sidra.lock), on 100% equal footing with every other language.

All reference numbers below are measured on clean, single-VM **GitHub Actions CI runners** (both **Apple Silicon `macos-15`** and **Linux x86-64 `ubuntu-24.04`**) via [`bench-grace-toml-yaml.yml`](../.github/workflows/bench-grace-toml-yaml.yml) using isolated C `vfork() + execvp() + wait4()` 5-run ABBA interleaved medians, official compliance test suites, and a **100% byte-for-byte stdout parity gate**.

![Sidra vs Grace 0.3.8 / TOML & YAML on GitHub Actions macos-15](assets/sidra-vs-grace-toml-yaml.png)

## Public GitHub Actions CI Runs

| Platform / Runner | CPU | Sidra & Official Packages | Grace | Public CI Run | Raw Data |
| --- | --- | --- | --- | --- | --- |
| **Apple Silicon (`macos-15`, Darwin arm64)** | Apple M1 (Virtual) | `0.10.0` (`a62beb1db6`) · `toml.sdr v0.3.0` / `yaml.sdr v0.3.0` | `0.3.8` (`b51efdb51b`) | [Run #52800966474](https://github.com/sidra-lang/benchmarks/actions/runs/52800966474) | [`results/macos-15.json`](results/macos-15.json) · [CSV](results/macos-15.csv) |
| **Linux x86-64 (`ubuntu-24.04`, x86_64)** | AMD EPYC 9V45 | `0.10.0` (`a62beb1db6`) · `toml.sdr v0.3.0` / `yaml.sdr v0.3.0` | `0.3.8` (`b51efdb51b`) | [Run #52800979279](https://github.com/sidra-lang/benchmarks/actions/runs/52800979279) | [`results/ubuntu-24.04.json`](results/ubuntu-24.04.json) · [CSV](results/ubuntu-24.04.csv) |

> **Re-run anytime via GitHub Actions**: open **Actions → `Benchmark: Grace TOML & YAML` → Run workflow**, choose `macos-15` or `ubuntu-24.04` and any `sidra_version` / `grace_version` tag (`latest` by default). The workflow runs Z3 verification, official BurntSushi `toml-test` v2.2.0 and `yaml-test-suite`, runs the 6-language isolated `wait4()` benchmark, writes the full comparison table directly into the GitHub Job Summary, and uploads `results.json`, `results.csv`, and the `4:5` PNG chart as artifacts.

---

## Official Compliance & Static Verification Gate (Run in CI)

| Suite / Gate | Target Package | Result |
| --- | --- | --- |
| **BurntSushi [`toml-test`](https://github.com/toml-lang/toml-test) `v2.2.0` (`-toml=1.0`)** | `sidra-lang/toml.sdr v0.3.0` (`TomlDoc`) | **679 / 679 (100.0%)** — `205/205` valid + `474/474` invalid |
| **Official [`yaml-test-suite`](https://github.com/yaml/yaml-test-suite) (`data` branch)** | `sidra-lang/yaml.sdr v0.3.0` (`YamlDoc`) | **228 / 350 (65.1%)** — `177/256` valid (`69.1%`) + `51/94` invalid (`54.3%`) |
| **Z3 Formal Verification (`sidra verify`)** | `toml.sdr v0.3.0` & `yaml.sdr v0.3.0` | **100% proved** (bit-packing, span bounds, SWAR masks, Bloom kernels) |
| **Effect Tiers (`--report-effects`)** | `bench_toml.sdr` & `bench_yaml.sdr` | **0 promoted handlers (`L1`/`L2` only)** — `QueryOut -> L1`, `ChildVisit -> L1`, `Fail String -> L2` |
| **Purity & Safety (`doc*.sdr` engines)** | `toml.sdr` & `yaml.sdr` `doc*.sdr` | **0 `Cell`**, **0 `while`**, **0 `unsafe`**, **0 raw `Ptr`**, **0 C FFI** |

---

## Reference Results — Apple Silicon (`macos-15`, [Run #52800966474](https://github.com/sidra-lang/benchmarks/actions/runs/52800966474))

Every implementation reads the exact same deterministic `7.17 MiB` file from disk, builds a full general-purpose DOM, executes identical dotted-path queries across `services[0]`, `services[24999]`, `services[49999]`, and top-level keys, and passes a **100% byte-for-byte stdout parity gate**.

### 01 / TOML v1.0.0 (`7.17 MiB` · `7,522,281 B` · `50,000 [[services]]`)

| Implementation | End-to-End (`wait4()`) | Pure Parse | Pure Throughput | Peak RSS (`ru_maxrss`) | Sidra Advantage |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Sidra `0.10.0`** (`toml.sdr v0.3.0`, `-O3 --single-cgu`) | **16.48 ms** | **13.43 ms** | **0.56 GB/s** | **16.25 MiB** (`2.26×`) | **1.00× (fastest & leanest)** |
| **Grace `0.3.8`** (`b51efdb51b`, `std.toml --release`) | 32.92 ms | 18.29 ms | 0.41 GB/s | 24.92 MiB (`3.47×`) | **2.00× faster · 1.53× less RAM** |
| **Zig `0.14.1`** (`zig-toml -OReleaseFast`) | 46.42 ms | 38.26 ms | 0.20 GB/s | 82.94 MiB (`11.56×`) | **2.82× faster · 5.10× less RAM** |
| **C++** (`toml++ clang 17 -O3 -mcpu=native`) | 77.88 ms | 49.32 ms | 0.15 GB/s | 84.78 MiB (`11.82×`) | **4.72× faster · 5.22× less RAM** |
| **Odin** (`Up05/toml_parser -o:speed`) | 220.47 ms | 212.95 ms | 0.04 GB/s | 310.25 MiB (`43.25×`) | **13.38× faster · 19.09× less RAM** |
| **Rust `1.100.1`** (`toml 0.8 --release lto`) | 351.07 ms | 327.97 ms | 0.02 GB/s | 294.02 MiB (`40.98×`) | **21.30× faster · 18.09× less RAM** |

### 02 / YAML 1.2 (`7.17 MiB` · `7,522,279 B` · `50,000 services`)

| Implementation | End-to-End (`wait4()`) | Pure Parse | Pure Throughput | Peak RSS (`ru_maxrss`) | Sidra Advantage |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Sidra `0.10.0`** (`yaml.sdr v0.3.0`, `-O3 --single-cgu`) | **14.76 ms** | **12.25 ms** | **0.61 GB/s** | **13.38 MiB** (`1.86×`) | **1.00× (fastest & leanest)** |
| **Grace `0.3.8`** (`b51efdb51b`, `std.yaml --release`) | 36.37 ms | 22.26 ms | 0.34 GB/s | 24.92 MiB (`3.47×`) | **2.46× faster · 1.86× less RAM** |
| **C++** (`rapidyaml 0.16 pre-reserved -O3`) | 81.23 ms | 50.73 ms | 0.15 GB/s | 94.81 MiB (`13.22×`) | **5.50× faster · 7.09× less RAM** |
| **Zig `0.14.1`** (`kubkon/zig-yaml -OReleaseFast`) | 119.44 ms | 94.55 ms | 0.08 GB/s | 328.06 MiB (`45.73×`) | **8.09× faster · 24.52× less RAM** |
| **Odin** (`odin-yaml (libyaml) -o:speed`) | 226.11 ms | 187.22 ms | 0.04 GB/s | 154.23 MiB (`21.50×`) | **15.31× faster · 11.53× less RAM** |
| **Rust `1.100.1`** (`yaml-rust2 --release lto`) | 284.02 ms | 251.78 ms | 0.03 GB/s | 105.00 MiB (`14.64×`) | **19.24× faster · 7.85× less RAM** |

---

## Reference Results — Linux x86-64 (`ubuntu-24.04`, [Run #52800979279](https://github.com/sidra-lang/benchmarks/actions/runs/52800979279))

![Sidra vs Grace 0.3.8 / TOML & YAML on GitHub Actions ubuntu-24.04](assets/sidra-vs-grace-toml-yaml-linux-x86_64.png)

### 01 / TOML v1.0.0 (`AMD EPYC 9V45`)

| Implementation | End-to-End (`wait4()`) | Pure Parse | Pure Throughput | Peak RSS (`ru_maxrss`) | Sidra Advantage |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Sidra `0.10.0`** (`toml.sdr v0.3.0`, `-O3 --single-cgu`) | **12.29 ms** | **11.14 ms** | **0.68 GB/s** | **16.71 MiB** (`2.33×`) | **1.00× (fastest & leanest)** |
| **Grace `0.3.8`** (`b51efdb51b`, `std.toml --release`) | 17.46 ms | 13.63 ms | 0.55 GB/s | 24.20 MiB (`3.37×`) | **1.42× faster · 1.45× less RAM** |
| **Zig `0.14.1`** (`zig-toml -OReleaseFast`) | 68.81 ms | 58.30 ms | 0.13 GB/s | 75.91 MiB (`10.58×`) | **5.60× faster · 4.54× less RAM** |
| **C++** (`toml++ clang 18 -O3 -march=native`) | 98.12 ms | 66.87 ms | 0.11 GB/s | 99.96 MiB (`13.93×`) | **7.98× faster · 5.98× less RAM** |
| **Odin** (`Up05/toml_parser -o:speed`) | 258.43 ms | 242.57 ms | 0.03 GB/s | 238.52 MiB (`33.25×`) | **21.02× faster · 14.27× less RAM** |
| **Rust `1.100.1`** (`toml 0.8 --release lto`) | 395.15 ms | 347.91 ms | 0.02 GB/s | 301.96 MiB (`42.09×`) | **32.15× faster · 18.07× less RAM** |

### 02 / YAML 1.2 (`AMD EPYC 9V45`)

| Implementation | End-to-End (`wait4()`) | Pure Parse | Pure Throughput | Peak RSS (`ru_maxrss`) | Sidra Advantage |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Sidra `0.10.0`** (`yaml.sdr v0.3.0`, `-O3 --single-cgu`) | **10.17 ms** | **9.21 ms** | **0.82 GB/s** | **13.99 MiB** (`1.95×`) | **1.00× (fastest & leanest)** |
| **Grace `0.3.8`** (`b51efdb51b`, `std.yaml --release`) | 17.39 ms | 13.60 ms | 0.55 GB/s | 23.93 MiB (`3.34×`) | **1.71× faster · 1.71× less RAM** |
| **C++** (`rapidyaml 0.16 pre-reserved -O3`) | 76.89 ms | 32.06 ms | 0.23 GB/s | 97.38 MiB (`13.57×`) | **7.56× faster · 6.96× less RAM** |
| **Zig `0.14.1`** (`kubkon/zig-yaml -OReleaseFast`) | 192.54 ms | 154.50 ms | 0.05 GB/s | 168.54 MiB (`23.49×`) | **18.94× faster · 12.05× less RAM** |
| **Odin** (`odin-yaml (libyaml) -o:speed`) | 202.56 ms | 160.51 ms | 0.05 GB/s | 162.93 MiB (`22.71×`) | **19.93× faster · 11.65× less RAM** |
| **Rust `1.100.1`** (`yaml-rust2 --release lto`) | 279.44 ms | 207.93 ms | 0.04 GB/s | 123.80 MiB (`17.26×`) | **27.49× faster · 8.85× less RAM** |

---

## Fairness Audit: Official Libraries & Grace `v0.3.8`

### 1. Why We Upstreamed `TomlDoc` / `YamlDoc` into Official `toml.sdr v0.3.0` & `yaml.sdr v0.3.0`
Before `v0.3.0`, the legacy `parsec` + `std.codec.Value` APIs in `toml.sdr v0.2.2` and `yaml.sdr v0.2.0` were designed for small config files:
- `toml.sdr v0.2.2` timed out (`> 30s`) on `50,000 [[services]]` due to `O(N²)` linked-list `VArr (List Value)` appends.
- `yaml.sdr v0.2.0` aborted at line 4,212 (`2,149 ms`, `242.8 MiB` RSS) after hitting `maxAliasNodes (10000)`.

Rather than keeping private benchmark-only parsers in this repository, we designed and merged the pure functional, zero-`Cell`, zero-`while`, Z3-verified `TomlDoc` / `YamlDoc` engines directly into the official packages ([`sidra-lang/toml.sdr#2`](https://github.com/sidra-lang/toml.sdr/pull/2) → `v0.3.0`, [`sidra-lang/yaml.sdr#1`](https://github.com/sidra-lang/yaml.sdr/pull/1) → `v0.3.0`) while preserving 100% backwards compatibility with existing `parse` / `decode` / `patch` APIs.

### 2. Grace `v0.3.8` Fairness Audit (`egoist/grace`)
- **Latest compiler & stdlib**: `v0.3.8` (`b51efdb51b`); `main` HEAD (`7b156ca`) differs from `v0.3.8` only in compressed PNG/SVG docs assets.
- **Strongest build flags**: `grace build --release` is the sole max optimization flag (`valid_backend` accepts only `"native"` after LLVM removal in `v0.3.0`; no `--lto` or `--opt` flag exists; `--cpu=native` is a no-op).
- **Identical official API & benchmark pattern**: `opponents/grace/bench_toml.grace` and `bench_yaml.grace` use `fs.read_text` + `toml.parse` / `yaml.parse` + `grace build --release`, matching `egoist/grace`'s own `bench/std_grace/toml.grace` and `bench/run_stdlib.py` (no `parse_bytes` or `mmap` overload exists in `std.toml` / `std.yaml`).
- **Grace `v0.2.17` vs `v0.3.8`**: Grace `v0.2.17` backed `std.toml`/`std.yaml` with a 3,209-line C runtime (`runtime/toml_yaml.c`, LLVM `-O3`). Starting in `v0.3.0` (`fc88170`, tuned in `v0.3.2` `91d91ea`), Grace rewrote `std.toml`/`std.yaml` in 100% pure Grace compiled by its self-hosted native backend. Both Sidra and Grace now compete 100% pure-language vs pure-language using their official standard/ecosystem libraries.

## Quick Start (Local or GitHub Actions)

```bash
cd grace-toml-yaml
./scripts/setup_opponents.sh
./run.sh --runs 5 --warmup 1 --chart
```

Or trigger directly on GitHub Actions:

```bash
gh workflow run bench-grace-toml-yaml.yml -R sidra-lang/benchmarks -f runner=macos-15
gh workflow run bench-grace-toml-yaml.yml -R sidra-lang/benchmarks -f runner=ubuntu-24.04
```
