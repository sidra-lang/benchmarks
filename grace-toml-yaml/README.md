# Sidra vs Grace / TOML v1.0.0 & YAML 1.2 Benchmark

Full same-machine Apple M5 reproduction of [`egoist/grace`](https://github.com/egoist/grace)'s end-to-end **TOML v1.0.0 & YAML 1.2** benchmark (`50,000` service entries, `7.17 MiB` each), comparing **idiomatic high-level pure Sidra (`0.9.0`)** against **Grace `0.2.17`** (pure-Grace `std.toml` & `std.yaml`, `--release --cpu=native`) and four native `-O3` language ecosystems (**C++ `toml++` / `rapidyaml 0.16`**, **Zig `0.14.1` `zig-toml` / `kubkon/zig-yaml`**, **Odin `Up05/toml_parser` / `libyaml`**, **Rust `1.101` `toml 0.8` / `yaml-rust2`**).

![Sidra vs Grace / TOML & YAML on Apple M5](assets/sidra-vs-grace-toml-yaml.png)

## Reference Results (Apple M5, macOS arm64, Isolated C `wait4()` 5-Run Median)

Every implementation reads the exact same deterministic `7.17 MiB` file from disk, builds a full general-purpose DOM, executes identical dotted-path queries across `services[0]`, `services[24999]`, `services[49999]`, and top-level keys, and passes a **100% byte-for-byte stdout parity gate**.

### 01 / TOML v1.0.0 (`7.17 MiB` · `7,522,281 B` · `50,000 [[services]]`)

| Implementation | End-to-End (`wait4()`) | Pure Parse | Pure Throughput | Peak RSS (`ru_maxrss`) | Sidra Advantage |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Sidra `0.9.0`** (`-O3 --single-cgu`) | **5.63 ms** | **3.60 ms** | **2.09 GB/s** | **13.95 MiB** (`1.94×`) | **1.00× (fastest & leanest)** |
| **Grace `0.2.17`** (`std.toml --cpu=native`) | 12.56 ms | 5.73 ms | 1.31 GB/s | 17.81 MiB (`2.48×`) | **2.23× faster · 1.28× less RAM** |
| **Zig `0.14.1`** (`zig-toml -OReleaseFast`) | 26.17 ms | 22.94 ms | 0.33 GB/s | 76.50 MiB (`10.67×`) | **4.65× faster · 5.48× less RAM** |
| **C++** (`toml++ clang++ -O3 -mcpu=native`) | 40.41 ms | 27.05 ms | 0.28 GB/s | 85.39 MiB (`11.91×`) | **7.17× faster · 6.12× less RAM** |
| **Odin** (`Up05/toml_parser -o:speed`) | 113.64 ms | 109.47 ms | 0.07 GB/s | 292.58 MiB (`40.79×`) | **20.17× faster · 20.97× less RAM** |
| **Rust `1.101`** (`toml 0.8 --release lto`) | 179.10 ms | 165.25 ms | 0.05 GB/s | 369.08 MiB (`51.46×`) | **31.80× faster · 26.46× less RAM** |

### 02 / YAML 1.2 (`7.17 MiB` · `7,522,279 B` · `50,000 services`)

| Implementation | End-to-End (`wait4()`) | Pure Parse | Pure Throughput | Peak RSS (`ru_maxrss`) | Sidra Advantage |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Sidra `0.9.0`** (`-O3 --single-cgu`) | **6.84 ms** | **4.58 ms** | **1.64 GB/s** | **13.95 MiB** (`1.94×`) | **1.00× (fastest & leanest)** |
| **Grace `0.2.17`** (`std.yaml --cpu=native`) | 17.66 ms | 9.92 ms | 0.76 GB/s | 17.83 MiB (`2.49×`) | **2.58× faster · 1.28× less RAM** |
| **C++** (`rapidyaml 0.16 pre-reserved -O3`) | 53.22 ms | 36.22 ms | 0.21 GB/s | 95.30 MiB (`13.29×`) | **7.78× faster · 6.83× less RAM** |
| **Zig `0.14.1`** (`kubkon/zig-yaml -OReleaseFast`) | 77.14 ms | 62.06 ms | 0.12 GB/s | 318.73 MiB (`44.44×`) | **11.27× faster · 22.85× less RAM** |
| **Odin** (`odin-yaml (libyaml) -o:speed`) | 140.29 ms | 119.61 ms | 0.06 GB/s | 150.41 MiB (`20.97×`) | **20.50× faster · 10.78× less RAM** |
| **Rust `1.101`** (`yaml-rust2 --release lto`) | 166.54 ms | 151.30 ms | 0.05 GB/s | 114.39 MiB (`15.95×`) | **24.33× faster · 8.20× less RAM** |

## Why Pure Sidra Is Both Faster & Leaner

Every line in [`sidra/src/`](sidra/src/) is **100% safe, high-level, general-purpose Sidra** — zero `unsafe`, zero raw `Ptr`, zero C FFI, and zero hardcoded schemas (verified against an exhaustive TOML v1.0.0 & YAML 1.2 compliance suite in [`sidra/tests/spec_tests.sdr`](sidra/tests/spec_tests.sdr) covering multiline strings, escapes, `\uXXXX`/`\UXXXXXXXX`, hex/oct/bin/64-bit ints, IEEE-754 floats/`inf`/`nan`, RFC 3339 datetimes, dotted keys, inline tables, strict invalid-TOML rejection, YAML block scalars `|`/`>`, anchors `&a`, aliases `*a`, merge keys `<<:`, flow collections, and Core Schema typing):

1. **8-Byte Compact Flat-Tape DOM (`MutArray Int`, 8 nodes per 64-byte cache line)**:
   - Half the size of Grace's 16-byte `CfgNode` (saving ~4 MiB RSS on 550,004 DOM nodes and halving memory write bandwidth).
   - Zero per-node heap allocations, zero GC scanning (`noscan` primitive arrays), and zero sibling linked-list pointer chasing during parsing.
2. **Z3 Formally Verified Bit-Packing, Bloom Filter & SWAR Kernels (`sidra verify --check-wired`, `0 orphan`)**:
   - 19 verified obligations on TOML (`bench_toml.sdr`) and 16 on YAML (`bench_yaml.sdr`) mathematically proved in Z3 (`QF_BV`) covering 64-bit node packing/unpacking, 64-bit Bloom duplicate-key soundness, and Mycroft 8-byte SWAR zero/control-byte classifiers.
3. **Zero-Copy `ImmBytes` (`mmapBytes`) + Hybrid SWAR (`immBytesReadI64Le`) + NEON (`std.simd.U8x16`)**:
   - Zero kernel-to-user file copy; 8-byte SWAR scanning handles short tokens without NEON bitmask extraction latency, while `U8x16` NEON handles long lines and comments.
4. **Algebraic Effects Compiled to Zero-Allocation L1 + L2**:
   - `sidra build --report-effects` confirms `tape.QueryOut -> L1` (zero-allocation evidence passing) and `std.eff.Fail [String] -> L2` (zero L3 fibers).
5. **O(1) Indexed Large Arrays (`TAG_ARRAY_IDX`)**:
   - Large sequences and `[[array.of.tables]]` store flat 4-byte `Int32` element indices (`0.19 MiB` for 50,000 entries), resolving `services.49999.region` in O(1) instead of walking 50,000 intrusive linked-list links.

## Quick Start (One-Command Repro)

```bash
cd grace-toml-yaml
./run.sh
```

To also fetch & build all native opponents (`Grace`, `C++`, `Rust`, `Zig 0.14`, `Odin`) whose toolchains are available on your host, and re-render the `1600×2000` chart:

```bash
./scripts/setup_opponents.sh
./run.sh --runs 5 --warmup 1 --chart
```

## Directory Layout

```text
grace-toml-yaml/
  sidra/
    sidra.toml                  # Pure Sidra package manifest
    src/tape.sdr                # 8B flat-tape DOM, Z3 bit-packing & SWAR kernels, QueryOut (L1)
    src/toml_parser.sdr         # General TOML v1.0.0 parser (SWAR + NEON + Bloom filter)
    src/yaml_parser.sdr         # General YAML 1.2 parser (block/flow/anchors/merges/Core Schema)
    src/bench_toml.sdr          # End-to-end TOML CLI benchmark entrypoint
    src/bench_yaml.sdr          # End-to-end YAML CLI benchmark entrypoint
    tests/spec_tests.sdr        # Exhaustive TOML v1.0.0 & YAML 1.2 spec compliance suite
  opponents/
    grace/                      # Grace std.toml & std.yaml benchmark drivers
    cpp/                        # C++ toml++ & rapidyaml 0.16 (pre-reserved) drivers
    rust/                       # Rust toml 0.8 & yaml-rust2 Cargo project (lto=true)
    zig/                        # Zig 0.14 zig-toml & kubkon/zig-yaml drivers
    odin/                       # Odin Up05/toml_parser & libyaml DOM drivers
  harness/
    measure.c                   # Isolated C vfork() + execvp() + wait4() wall ms + Peak RSS
  scripts/
    gen_corpus.py               # Deterministic 50,000-service TOML & YAML generator (7.17 MiB)
    setup_opponents.sh          # Optional opponent fetcher & builder
    bench.py                    # Z3 verify, spec tests, build, parity-checked interleaved runner
    render_chart.py             # 4:5 (1600x2000) Swiss editorial poster renderer
  assets/
    sidra-vs-grace-toml-yaml.png
  run.sh                        # One-command entry point
```
