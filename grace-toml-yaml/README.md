# Sidra vs Grace / TOML v1.0.0 & YAML 1.2 Benchmark

Public, CI-reproducible end-to-end **TOML v1.0.0 & YAML 1.2** benchmark (`50,000` service entries, `7.17 MiB` each) comparing **idiomatic high-level pure Sidra (`0.10.0`)** against **Grace `0.3.8`** (`b51efdb`, self-hosted native compiler + pure-Grace `std.toml` & `std.yaml`, `--release`) and four native `-O3` language ecosystems (**C++ `toml++` / `rapidyaml 0.16`**, **Zig `0.14.1` `zig-toml` / `kubkon/zig-yaml`**, **Odin `Up05/toml_parser` / `libyaml`**, **Rust `1.100.1` `toml 0.8` / `yaml-rust2`**).

All reference numbers below are measured on clean, single-VM **GitHub Actions CI runners** (both **Apple Silicon `macos-15`** and **Linux x86-64 `ubuntu-24.04`**) via [`bench-grace-toml-yaml.yml`](../.github/workflows/bench-grace-toml-yaml.yml) using isolated C `vfork() + execvp() + wait4()` 5-run ABBA interleaved medians and a **100% byte-for-byte stdout parity gate**.

![Sidra vs Grace 0.3.8 / TOML & YAML on GitHub Actions macos-15](assets/sidra-vs-grace-toml-yaml.png)

## Public GitHub Actions CI Runs

| Platform / Runner | CPU | Sidra | Grace | Public CI Run | Raw Data |
| --- | --- | --- | --- | --- | --- |
| **Apple Silicon (`macos-15`, Darwin arm64)** | Apple M1 (Virtual) | `0.10.0` (`a62beb1db6`) | `0.3.8` (`b51efdb51b`) | [Run #52789526329](https://github.com/sidra-lang/benchmarks/actions/runs/52789526329) | [`results/macos-15.json`](results/macos-15.json) · [CSV](results/macos-15.csv) |
| **Linux x86-64 (`ubuntu-24.04`, x86_64)** | Intel Xeon 6975P-C | `0.10.0` (`a62beb1db6`) | `0.3.8` (`b51efdb51b`) | [Run #52789589879](https://github.com/sidra-lang/benchmarks/actions/runs/52789589879) | [`results/ubuntu-24.04.json`](results/ubuntu-24.04.json) · [CSV](results/ubuntu-24.04.csv) |

> **Re-run anytime via GitHub Actions**: open **Actions → `Benchmark: Grace TOML & YAML` → Run workflow**, choose `macos-15` or `ubuntu-24.04` and any `sidra_version` / `grace_version` tag (`latest` by default). The workflow writes the full comparison table directly into the GitHub Job Summary and uploads `results.json`, `results.csv`, and the `4:5` PNG chart as artifacts.

---

## Reference Results — Apple Silicon (`macos-15`, [Run #52789526329](https://github.com/sidra-lang/benchmarks/actions/runs/52789526329))

Every implementation reads the exact same deterministic `7.17 MiB` file from disk, builds a full general-purpose DOM, executes identical dotted-path queries across `services[0]`, `services[24999]`, `services[49999]`, and top-level keys, and passes a **100% byte-for-byte stdout parity gate**.

### 01 / TOML v1.0.0 (`7.17 MiB` · `7,522,281 B` · `50,000 [[services]]`)

| Implementation | End-to-End (`wait4()`) | Pure Parse | Pure Throughput | Peak RSS (`ru_maxrss`) | Sidra Advantage |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Sidra `0.10.0`** (`a62beb1db6`, `-O3 --single-cgu`) | **13.13 ms** | **9.40 ms** | **0.80 GB/s** | **13.42 MiB** (`1.87×`) | **1.00× (fastest & leanest)** |
| **Grace `0.3.8`** (`b51efdb51b`, `std.toml --release`) | 45.21 ms | 23.21 ms | 0.32 GB/s | 24.92 MiB (`3.47×`) | **3.44× faster · 1.86× less RAM** |
| **Zig `0.14.1`** (`zig-toml -OReleaseFast`) | 57.28 ms | 47.71 ms | 0.16 GB/s | 82.97 MiB (`11.57×`) | **4.36× faster · 6.18× less RAM** |
| **C++** (`toml++ clang 17 -O3 -mcpu=native`) | 101.80 ms | 65.52 ms | 0.12 GB/s | 84.80 MiB (`11.82×`) | **7.75× faster · 6.32× less RAM** |
| **Odin** (`Up05/toml_parser -o:speed`) | 350.61 ms | 337.38 ms | 0.02 GB/s | 282.31 MiB (`39.35×`) | **26.70× faster · 21.04× less RAM** |
| **Rust `1.100.1`** (`toml 0.8 --release lto`) | 498.66 ms | 472.92 ms | 0.02 GB/s | 296.16 MiB (`41.28×`) | **37.98× faster · 22.07× less RAM** |

### 02 / YAML 1.2 (`7.17 MiB` · `7,522,279 B` · `50,000 services`)

| Implementation | End-to-End (`wait4()`) | Pure Parse | Pure Throughput | Peak RSS (`ru_maxrss`) | Sidra Advantage |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Sidra `0.10.0`** (`a62beb1db6`, `-O3 --single-cgu`) | **12.15 ms** | **9.29 ms** | **0.81 GB/s** | **13.39 MiB** (`1.87×`) | **1.00× (fastest & leanest)** |
| **Grace `0.3.8`** (`b51efdb51b`, `std.yaml --release`) | 56.65 ms | 30.98 ms | 0.24 GB/s | 24.92 MiB (`3.47×`) | **4.66× faster · 1.86× less RAM** |
| **C++** (`rapidyaml 0.16 pre-reserved -O3`) | 112.18 ms | 64.65 ms | 0.12 GB/s | 94.81 MiB (`13.22×`) | **9.23× faster · 7.08× less RAM** |
| **Zig `0.14.1`** (`kubkon/zig-yaml -OReleaseFast`) | 163.02 ms | 126.97 ms | 0.06 GB/s | 328.06 MiB (`45.73×`) | **13.41× faster · 24.50× less RAM** |
| **Odin** (`odin-yaml (libyaml) -o:speed`) | 300.97 ms | 256.00 ms | 0.03 GB/s | 196.22 MiB (`27.35×`) | **24.76× faster · 14.65× less RAM** |
| **Rust `1.100.1`** (`yaml-rust2 --release lto`) | 390.80 ms | 343.64 ms | 0.02 GB/s | 104.97 MiB (`14.63×`) | **32.15× faster · 7.84× less RAM** |

---

## Reference Results — Linux x86-64 (`ubuntu-24.04`, [Run #52789589879](https://github.com/sidra-lang/benchmarks/actions/runs/52789589879))

![Sidra vs Grace 0.3.8 / TOML & YAML on GitHub Actions ubuntu-24.04](assets/sidra-vs-grace-toml-yaml-linux-x86_64.png)

### 01 / TOML v1.0.0 (`Intel Xeon 6975P-C`)

| Implementation | End-to-End (`wait4()`) | Pure Parse | Pure Throughput | Peak RSS (`ru_maxrss`) | Sidra Advantage |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Sidra `0.10.0`** (`a62beb1db6`, `-O3 --single-cgu`) | **8.81 ms** | **7.95 ms** | **0.95 GB/s** | **13.97 MiB** (`1.95×`) | **1.00× (fastest & leanest)** |
| **Grace `0.3.8`** (`b51efdb51b`, `std.toml --release`) | 26.61 ms | 17.92 ms | 0.42 GB/s | 23.16 MiB (`3.23×`) | **3.02× faster · 1.66× less RAM** |
| **Zig `0.14.1`** (`zig-toml -OReleaseFast`) | 70.55 ms | 61.04 ms | 0.12 GB/s | 75.90 MiB (`10.58×`) | **8.01× faster · 5.43× less RAM** |
| **C++** (`toml++ clang 18 -O3 -march=native`) | 98.44 ms | 71.45 ms | 0.10 GB/s | 99.99 MiB (`13.94×`) | **11.17× faster · 7.16× less RAM** |
| **Odin** (`Up05/toml_parser -o:speed`) | 267.91 ms | 257.88 ms | 0.03 GB/s | 238.50 MiB (`33.25×`) | **30.41× faster · 17.07× less RAM** |
| **Rust `1.100.1`** (`toml 0.8 --release lto`) | 368.97 ms | 333.67 ms | 0.02 GB/s | 302.04 MiB (`42.10×`) | **41.88× faster · 21.62× less RAM** |

### 02 / YAML 1.2 (`Intel Xeon 6975P-C`)

| Implementation | End-to-End (`wait4()`) | Pure Parse | Pure Throughput | Peak RSS (`ru_maxrss`) | Sidra Advantage |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Sidra `0.10.0`** (`a62beb1db6`, `-O3 --single-cgu`) | **7.64 ms** | **6.70 ms** | **1.12 GB/s** | **13.99 MiB** (`1.95×`) | **1.00× (fastest & leanest)** |
| **Grace `0.3.8`** (`b51efdb51b`, `std.yaml --release`) | 28.85 ms | 19.00 ms | 0.40 GB/s | 23.93 MiB (`3.34×`) | **3.77× faster · 1.71× less RAM** |
| **C++** (`rapidyaml 0.16 pre-reserved -O3`) | 97.91 ms | 44.37 ms | 0.17 GB/s | 97.30 MiB (`13.56×`) | **12.81× faster · 6.95× less RAM** |
| **Zig `0.14.1`** (`kubkon/zig-yaml -OReleaseFast`) | 206.76 ms | 171.66 ms | 0.04 GB/s | 168.54 MiB (`23.49×`) | **27.05× faster · 12.05× less RAM** |
| **Odin** (`odin-yaml (libyaml) -o:speed`) | 254.72 ms | 200.81 ms | 0.04 GB/s | 162.96 MiB (`22.72×`) | **33.33× faster · 11.65× less RAM** |
| **Rust `1.100.1`** (`yaml-rust2 --release lto`) | 288.17 ms | 224.55 ms | 0.03 GB/s | 123.79 MiB (`17.26×`) | **37.70× faster · 8.85× less RAM** |

---

## Note on Grace `0.2.17` vs `0.3.8`

In our earlier local Apple M5 snapshot (`d4a22b6`), **Grace `0.2.17`** backed `std.toml` & `std.yaml` with a 3,209-line C runtime (`runtime/toml_yaml.c`) compiled by LLVM/Clang `-O3` (where Sidra led `2.23×` on TOML and `2.58×` on YAML with `1.28×` less RAM). Starting in **`v0.3.0`** (commit `fc88170`, further optimized in `v0.3.2` `91d91ea` through `v0.3.8` `b51efdb`), Grace removed `runtime/toml_yaml.c` and LLVM in favor of a self-hosted native compiler and 100% pure-Grace `std/toml.grace` & `std/yaml.grace` (which also clones the input string inside `TomlDoc`/`YamlDoc` via `str.concat(s, "")`). On true pure-language vs pure-language CI runs against Grace `0.3.8`, Sidra `0.10.0` widens its lead to **3.44× TOML / 4.66× YAML** (`1.86×` less RAM) on `macos-15` and **3.02× TOML / 3.77× YAML** (`1.66×–1.71×` less RAM) on `ubuntu-24.04`.

## Why Pure Sidra Is Both Faster & Leaner

Every line in [`sidra/src/`](sidra/src/) is **100% safe, high-level, general-purpose Sidra** — zero `unsafe`, zero raw `Ptr`, zero C FFI, and zero hardcoded schemas (verified against an exhaustive TOML v1.0.0 & YAML 1.2 compliance suite in [`sidra/tests/spec_tests.sdr`](sidra/tests/spec_tests.sdr)):

1. **8-Byte Compact Flat-Tape DOM (`MutArray Int`, 8 nodes per 64-byte cache line)**:
   - Half the size of Grace's 16-byte `CfgNode` (halving memory write bandwidth and avoiding input string duplication).
   - Zero per-node heap allocations, zero GC scanning (`noscan` primitive arrays), and zero sibling linked-list pointer chasing during parsing.
2. **Z3 Formally Verified Bit-Packing, Bloom Filter & SWAR Kernels (`sidra verify --check-wired`, `0 orphan`)**:
   - 19 verified obligations on TOML (`bench_toml.sdr`) and 16 on YAML (`bench_yaml.sdr`) mathematically proved in Z3 (`QF_BV`).
3. **Zero-Copy `ImmBytes` (`mmapBytes`) + Hybrid SWAR (`immBytesReadI64Le`) + SIMD (`std.simd.U8x16`)**:
   - Zero kernel-to-user file copy; 8-byte SWAR handles short tokens without SIMD bitmask overhead, while `U8x16` handles long lines and comments on both ARM64 NEON and x86-64 SSE/AVX.
4. **Algebraic Effects Compiled to Zero-Allocation L1 + L2**:
   - `sidra build --report-effects` confirms `tape.QueryOut -> L1` and `std.eff.Fail [String] -> L2` (zero L3 fibers).
5. **O(1) Indexed Large Arrays (`TAG_ARRAY_IDX`)**:
   - Large sequences and `[[array.of.tables]]` store flat 4-byte `Int32` element indices (`0.19 MiB` for 50,000 entries), resolving `services.49999.region` in O(1).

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
