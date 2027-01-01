# Sidra vs Grace / TOML v1.0.0 & YAML 1.2 Benchmark

Public, CI-reproducible end-to-end **TOML v1.0.0 & YAML 1.2** benchmark (`50,000` service entries, `7.17 MiB` each) comparing **pure Sidra (`0.12.0`) using the official [`sidra-lang/toml.sdr` `v0.3.1`](https://github.com/sidra-lang/toml.sdr/releases/tag/v0.3.1) and [`sidra-lang/yaml.sdr` `v0.3.1`](https://github.com/sidra-lang/yaml.sdr/releases/tag/v0.3.1) packages** against **Grace `0.5.6`** (`753d870b39`, self-hosted native compiler + pure-Grace `std.toml` & `std.yaml`, `--release`) and four native `-O3` language ecosystems (**C++ `toml++` / `rapidyaml 0.16`**, **Zig `0.14.1` `zig-toml` / `kubkon/zig-yaml`**, **Odin `Up05/toml_parser` / `libyaml`**, **Rust `1.100.1` `toml 0.8` / `yaml-rust2`**).

There are **zero hand-rolled parsers** in this benchmark repository: [`sidra/src/bench_toml.sdr`](sidra/src/bench_toml.sdr) and [`sidra/src/bench_yaml.sdr`](sidra/src/bench_yaml.sdr) are ~85-line drivers that depend on the published official `toml` (`v0.3.1`) and `yaml` (`v0.3.1`) packages via [`sidra/sidra.toml`](sidra/sidra.toml) + [`sidra/sidra.lock`](sidra/sidra.lock), on 100% equal footing with every other language.

All reference numbers below are measured on clean, single-VM **GitHub Actions CI runners** (both **Apple Silicon `macos-15`** and **Linux x86-64 `ubuntu-24.04`**) via [`bench-grace-toml-yaml.yml`](../.github/workflows/bench-grace-toml-yaml.yml) using isolated C `vfork() + execvp() + wait4()` 5-run ABBA interleaved medians, official compliance test suites, and a **100% byte-for-byte stdout parity gate**.

![Sidra vs Grace 0.5.6 / TOML & YAML on GitHub Actions macos-15](assets/sidra-vs-grace-toml-yaml.png)

## Public GitHub Actions CI Runs (`Sidra v0.12.0`)

| Platform / Runner | CPU | Sidra & Official Packages | Grace | Public CI Run | Raw Data |
| --- | --- | --- | --- | --- | --- |
| **Apple Silicon (`macos-15`, Darwin arm64)** | Apple M1 (Virtual) | `0.12.0` (`fb84a4c631`) · `toml.sdr v0.3.1` / `yaml.sdr v0.3.1` | `0.5.6` (`753d870b39`) | [Run #53147207310](https://github.com/sidra-lang/benchmarks/actions/runs/53147207310) | [`results/macos-15.json`](results/macos-15.json) · [CSV](results/macos-15.csv) |
| **Linux x86-64 (`ubuntu-24.04`, x86_64)** | AMD EPYC 9V45 | `0.12.0` (`fb84a4c631`) · `toml.sdr v0.3.1` / `yaml.sdr v0.3.1` | `0.5.6` (`753d870b39`) | [Run #53147219799](https://github.com/sidra-lang/benchmarks/actions/runs/53147219799) | [`results/ubuntu-24.04.json`](results/ubuntu-24.04.json) · [CSV](results/ubuntu-24.04.csv) |

> **Re-run anytime via GitHub Actions**: open **Actions → `Benchmark: Grace TOML & YAML` → Run workflow**, choose `macos-15` or `ubuntu-24.04` and any `sidra_version` / `grace_version` tag (`latest` by default).

---

## Official Compliance & Static Verification Gate (Run in CI)

| Suite / Gate | Target Package | Result |
| --- | --- | --- |
| **BurntSushi [`toml-test`](https://github.com/toml-lang/toml-test) `v2.2.0` (`-toml=1.0`)** | `sidra-lang/toml.sdr v0.3.1` (`TomlDoc`) | **679 / 679 (100.0%)** — `205/205` valid + `474/474` invalid |
| **Official [`yaml-test-suite`](https://github.com/yaml/yaml-test-suite) (`data` branch)** | `sidra-lang/yaml.sdr v0.3.1` (`YamlDoc`) | **228 / 350 (65.1%)** — `177/256` valid (`69.1%`) + `51/94` invalid (`54.3%`) |
| **Z3 Formal Verification (`sidra verify`)** | `toml.sdr v0.3.1` & `yaml.sdr v0.3.1` | **100% proved** (bit-packing, span bounds, SWAR masks, Bloom kernels) |
| **Effect Tiers (`--report-effects`)** | `bench_toml.sdr` & `bench_yaml.sdr` | **0 promoted handlers (`L1`/`L2` only)** — `QueryOut -> L1`, `ChildVisit -> L1`, `Fail String -> L2` |
| **Purity & Safety (`doc*.sdr` engines)** | `toml.sdr` & `yaml.sdr` `doc*.sdr` | **0 `Cell`**, **0 `while` (physically removed in `v0.12.0`)**, **0 `unsafe`**, **0 raw `Ptr`**, **0 C FFI** |

---

## Reference Results — Apple Silicon (`macos-15`, [Run #53147207310](https://github.com/sidra-lang/benchmarks/actions/runs/53147207310))

### 01 / TOML v1.0.0 (`7.17 MiB` · `7,522,281 B` · `50,000 [[services]]`)

| Implementation | End-to-End (`wait4()`) | Pure Parse | Pure Throughput | Peak RSS (`ru_maxrss`) | Sidra Advantage |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Sidra `0.12.0`** (`toml.sdr v0.3.1`, `-O3 --single-cgu`) | **17.91 ms** | **14.24 ms** | **0.53 GB/s** | **16.27 MiB** (`2.27×`) | **1.00× (fastest & leanest)** |
| **Grace `0.5.6`** (`753d870b39`, `std.toml --release`) | 36.45 ms | 23.17 ms | 0.33 GB/s | 25.55 MiB (`3.56×`) | **2.04× faster · 1.57× less RAM** |
| **Zig `0.14.1`** (`zig-toml -OReleaseFast`) | 60.27 ms | 47.71 ms | 0.16 GB/s | 82.97 MiB (`11.57×`) | **3.36× faster · 5.10× less RAM** |
| **C++** (`toml++ clang 17 -O3 -mcpu=native`) | 92.38 ms | 62.68 ms | 0.12 GB/s | 84.83 MiB (`11.83×`) | **5.16× faster · 5.21× less RAM** |
| **Odin** (`Up05/toml_parser -o:speed`) | 326.37 ms | 311.45 ms | 0.02 GB/s | 286.36 MiB (`39.92×`) | **18.22× faster · 17.60× less RAM** |
| **Rust `1.100.1`** (`toml 0.8 --release lto`) | 417.98 ms | 398.36 ms | 0.02 GB/s | 294.88 MiB (`41.11×`) | **23.33× faster · 18.12× less RAM** |

### 02 / YAML 1.2 (`7.17 MiB` · `7,522,279 B` · `50,000 services`)

| Implementation | End-to-End (`wait4()`) | Pure Parse | Pure Throughput | Peak RSS (`ru_maxrss`) | Sidra Advantage |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Sidra `0.12.0`** (`yaml.sdr v0.3.1`, `-O3 --single-cgu`) | **23.29 ms** | **13.12 ms** | **0.57 GB/s** | **13.45 MiB** (`1.87×`) | **1.00× (fastest & leanest)** |
| **Grace `0.5.6`** (`753d870b39`, `std.yaml --release`) | 44.95 ms | 26.67 ms | 0.28 GB/s | 25.56 MiB (`3.56×`) | **1.93× faster · 1.90× less RAM** |
| **C++** (`rapidyaml 0.16 pre-reserved -O3`) | 100.66 ms | 57.74 ms | 0.13 GB/s | 94.88 MiB (`13.23×`) | **4.32× faster · 7.05× less RAM** |
| **Zig `0.14.1`** (`kubkon/zig-yaml -OReleaseFast`) | 154.47 ms | 117.55 ms | 0.06 GB/s | 327.83 MiB (`45.70×`) | **6.63× faster · 24.37× less RAM** |
| **Odin** (`odin-yaml (libyaml) -o:speed`) | 288.60 ms | 227.61 ms | 0.03 GB/s | 154.28 MiB (`21.51×`) | **12.39× faster · 11.47× less RAM** |
| **Rust `1.100.1`** (`yaml-rust2 --release lto`) | 384.87 ms | 328.81 ms | 0.02 GB/s | 104.98 MiB (`14.63×`) | **16.52× faster · 7.81× less RAM** |

---

## Reference Results — Linux x86-64 (`ubuntu-24.04`, [Run #53147219799](https://github.com/sidra-lang/benchmarks/actions/runs/53147219799))

![Sidra vs Grace 0.5.6 / TOML & YAML on GitHub Actions ubuntu-24.04](assets/sidra-vs-grace-toml-yaml-linux-x86_64.png)

### 01 / TOML v1.0.0 (`AMD EPYC 9V45`)

| Implementation | End-to-End (`wait4()`) | Pure Parse | Pure Throughput | Peak RSS (`ru_maxrss`) | Sidra Advantage |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Sidra `0.12.0`** (`toml.sdr v0.3.1`, `-O3 --single-cgu`) | **12.05 ms** | **10.79 ms** | **0.70 GB/s** | **16.75 MiB** (`2.33×`) | **1.00× (fastest & leanest)** |
| **Grace `0.5.6`** (`753d870b39`, `std.toml --release`) | 16.42 ms | 13.71 ms | 0.55 GB/s | 23.39 MiB (`3.26×`) | **1.36× faster · 1.40× less RAM** |
| **Zig `0.14.1`** (`zig-toml -OReleaseFast`) | 70.80 ms | 59.18 ms | 0.13 GB/s | 75.91 MiB (`10.58×`) | **5.87× faster · 4.53× less RAM** |
| **C++** (`toml++ clang 18 -O3 -march=native`) | 107.50 ms | 69.09 ms | 0.11 GB/s | 99.96 MiB (`13.93×`) | **8.92× faster · 5.97× less RAM** |
| **Odin** (`Up05/toml_parser -o:speed`) | 263.17 ms | 247.20 ms | 0.03 GB/s | 238.52 MiB (`33.25×`) | **21.84× faster · 14.24× less RAM** |
| **Rust `1.100.1`** (`toml 0.8 --release lto`) | 412.39 ms | 360.83 ms | 0.02 GB/s | 301.91 MiB (`42.09×`) | **34.22× faster · 18.02× less RAM** |

### 02 / YAML 1.2 (`AMD EPYC 9V45`)

| Implementation | End-to-End (`wait4()`) | Pure Parse | Pure Throughput | Peak RSS (`ru_maxrss`) | Sidra Advantage |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Sidra `0.12.0`** (`yaml.sdr v0.3.1`, `-O3 --single-cgu`) | **9.91 ms** | **8.88 ms** | **0.85 GB/s** | **14.00 MiB** (`1.95×`) | **1.00× (fastest & leanest)** |
| **Grace `0.5.6`** (`753d870b39`, `std.yaml --release`) | 15.70 ms | 13.35 ms | 0.56 GB/s | 23.39 MiB (`3.26×`) | **1.58× faster · 1.67× less RAM** |
| **C++** (`rapidyaml 0.16 pre-reserved -O3`) | 81.57 ms | 34.11 ms | 0.22 GB/s | 97.38 MiB (`13.57×`) | **8.23× faster · 6.96× less RAM** |
| **Zig `0.14.1`** (`kubkon/zig-yaml -OReleaseFast`) | 204.50 ms | 160.90 ms | 0.05 GB/s | 168.54 MiB (`23.49×`) | **20.64× faster · 12.04× less RAM** |
| **Odin** (`odin-yaml (libyaml) -o:speed`) | 210.26 ms | 166.16 ms | 0.04 GB/s | 162.96 MiB (`22.71×`) | **21.22× faster · 11.64× less RAM** |
| **Rust `1.100.1`** (`yaml-rust2 --release lto`) | 291.41 ms | 215.19 ms | 0.04 GB/s | 123.76 MiB (`17.25×`) | **29.41× faster · 8.84× less RAM** |

## Quick Start (Local or GitHub Actions)

```bash
cd grace-toml-yaml
./scripts/setup_opponents.sh
./run.sh --runs 5 --warmup 1 --chart
```
