# Sidra vs Grace vs Ichor — 17-Workload Benchmark Suite

Public, GitHub-Actions–reproducible, parity-gated 3-way benchmark comparing **pure high-level Sidra (`0.10.0`)** against **Grace (`0.4.0`)** and **Ichor (`0.11.0` / `0.12.0`)** across all **17 workloads** (8 Stdlib/Library + 9 Core Codegen) from [`egoist/grace/bench/vs_ichor.py`](https://github.com/egoist/grace/blob/master/bench/vs_ichor.py).

Every Sidra program is written in **100% pure high-level Sidra** — **zero `Cell`, zero `while`, zero `unsafe`, zero raw `Ptr`, zero C FFI** — with Z3-verified kernels (`sidra verify`) and official `sidra-lang/* v0.3.0` packages for generic library tasks:

- **JSON (`json`)**: official [`sidra-lang/json.sdr v0.3.0`](https://github.com/sidra-lang/json.sdr/releases/tag/v0.3.0) (`3f4e67a`, **Nicolas Seriot `JSONTestSuite` `y_` 95/95 + `n_` 188/188 = 100.0%**, 41 functions / 58 Z3 obligations proved, Native + JS + WasmGC).
- **Base64 (`base64`)**: official [`sidra-lang/crypto.sdr v0.3.0`](https://github.com/sidra-lang/crypto.sdr/releases/tag/v0.3.0) (`d0f3c6e`, Muła-Lemire pure `std.simd` Base64, RFC 4648 Section 4/5 100% pass, 57 functions / 181 Z3 obligations proved, Native + JS + WasmGC).
- **CRC-32C (`crc32c`)**: official [`sidra-lang/compress.sdr v0.3.0`](https://github.com/sidra-lang/compress.sdr/releases/tag/v0.3.0) (`469a706`, pure portable 4-way Slicing-by-8 + GF(2) combine, RFC 3720 Castagnoli 100% pass, 164 functions / 454 Z3 obligations proved, Native + JS + WasmGC).
- **SHA-256 (`sha256`), HashMap (`mapint`), Arrays/SIMD**: built-in `std.sha256`, `std.map`, `std.vec`, `std.bytes`, `std.simd`.
- **Pure algorithm & codegen benchmarks**: clean self-TCO Sidra under [`sidra/src/`](sidra/src/) (no custom parsers or C shims).

## GitHub Actions CI Results

| Runner | Hardware | Versions | Core Codegen (strict vs Ichor) | CI Run | Raw Data & Chart |
| --- | --- | --- | ---: | --- | --- |
| **`macos-15`** | Apple M1 (Virtual) · `arm64` | Sidra `0.10.0` vs Grace `0.4.0` vs Ichor `0.12.0` | **1.00×** (wins: `JSON` 1.03× vs G, `Mandelbrot` 1.09× vs G, `Spectral Norm` 1.80× vs I, `Tail LCG` 1.38× vs I strict) | [Run #52873226119](https://github.com/sidra-lang/benchmarks/actions/runs/52873226119) | [JSON](results/macos-15.json) · [CSV](results/macos-15.csv) · [4:5 PNG](assets/sidra-vs-grace-vs-ichor.png) |
| **`ubuntu-24.04`** | Intel Xeon Platinum 8573C · `x86_64` | Sidra `0.10.0` vs Grace `0.4.0` vs Ichor `0.11.0` | **1.04×** (wins: `JSON` 1.08× vs I, `Mandelbrot` 1.02× vs I, `Collatz` 1.08× vs I, `Tail LCG` 4.82× vs I strict) | [Run #52873233708](https://github.com/sidra-lang/benchmarks/actions/runs/52873233708) | [JSON](results/ubuntu-24.04.json) · [CSV](results/ubuntu-24.04.csv) · [4:5 PNG](assets/sidra-vs-grace-vs-ichor-linux-x86_64.png) |

### Apple Silicon (`macos-15` · CI Run [#52873226119](https://github.com/sidra-lang/benchmarks/actions/runs/52873226119))

![Sidra vs Grace vs Ichor on GitHub Actions macos-15](assets/sidra-vs-grace-vs-ichor.png)

#### Track 1 — Stdlib & Official Packages (8 Workloads, 7-Round ABBA Median)

| Workload | Sidra Impl | Sidra `0.10.0` | Grace `0.4.0` | Ichor `0.12.0` | Sidra vs Grace | Sidra vs Ichor |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **SHA-256** (64 MiB digest) | `std.sha256` | **44.40 ms** · 65.4 MiB | 39.29 ms · 65.3 MiB | 38.40 ms · 65.2 MiB | 0.88× | 0.86× |
| **Base64** (32 MiB enc+dec) | `crypto.sdr v0.3.0` | **33.18 ms** · 108.0 MiB | 21.26 ms · 76.1 MiB | 15.99 ms · 75.9 MiB | 0.64× | 0.48× |
| **JSON** (100k objs · 7.8 MB) | `json.sdr v0.3.0` | **12.50 ms** · 18.7 MiB | 12.88 ms · 8.7 MiB | 12.09 ms · 9.4 MiB | **1.03×** | 0.97× |
| **CRC-32C** (100 MB Castagnoli) | `compress.sdr v0.3.0` | **47.82 ms** · 96.9 MiB | 16.22 ms · 96.6 MiB | 17.62 ms · 96.5 MiB | 0.34× | 0.37× |
| **Sort** (2M i64 ascending) | `pure Sidra radix` | **35.99 ms** · 31.9 MiB | 19.94 ms · 16.7 MiB | 18.68 ms · 16.6 MiB | 0.55× | 0.52× |
| **HashMap** (2.5M ops) | `std.map` | **72.31 ms** · 35.2 MiB | 44.46 ms · 19.8 MiB | 36.76 ms · 19.7 MiB | 0.61× | 0.51× |
| **BinaryHeap** (2M push+pop) | `pure Sidra 4-ary` | **105.72 ms** · 8.8 MiB | 28.19 ms · 8.9 MiB | 73.43 ms · 8.8 MiB | 0.27× | 0.69× |
| **Vec Churn** (4 GB, 500×8 MB) | `MutArray + std.simd` | **672.68 ms** · 8.8 MiB | 192.98 ms · 8.8 MiB | 192.90 ms · 8.9 MiB | 0.29× | 0.29× |

#### Track 2 — Core Codegen (9 Workloads, 5-Round ABBA Median)

| Workload | Sidra Impl | Sidra `0.10.0` | Grace `0.4.0` | Ichor `0.12.0` | Sidra vs Grace | Sidra vs Ichor |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Mandelbrot** (2000² · 200 iters) | `std.simd 2×F64x4` | **233.54 ms** · 1.3 MiB | 255.12 ms · 1.1 MiB | 220.05 ms · 1.1 MiB | **1.09×** | 0.94× |
| **Spectral Norm** (N=2000 · 10 iters) | `std.simd F64x4` | **90.69 ms** · 1.3 MiB | 42.84 ms · 1.3 MiB | 163.65 ms · 1.2 MiB | 0.47× | **1.80×** |
| **N-Body** (5M steps f64) | `pure TCO f64` | **247.82 ms** · 1.2 MiB | 197.38 ms · 1.2 MiB | 222.07 ms · 1.1 MiB | 0.80× | 0.90× |
| **Sum Proved** (100M i64 · Z3) | `Z3 + std.simd` | **115.75 ms** · 764.1 MiB | 110.26 ms · 764.1 MiB | 111.49 ms · 764.1 MiB | 0.95× | 0.96× |
| **Collatz** (1..=1M steps) | `pure TCO scalar` | **143.88 ms** · 1.3 MiB | 100.12 ms · 1.1 MiB | 98.32 ms · 1.1 MiB | 0.70× | 0.68× |
| **Quicksort** (2M i64 Hoare) | `pure TCO in-place` | **159.06 ms** · 16.5 MiB | 107.31 ms · 16.4 MiB | 154.86 ms · 16.4 MiB | 0.67× | 0.97× |
| **Sieve 50M** (50M byte sieve) | `std.bytes + std.simd` | **296.13 ms** · 49.0 MiB | 78.00 ms · 48.8 MiB | 221.69 ms · 48.9 MiB | 0.26× | 0.75× |
| **Vec Sum** (500×1M reads) | `all 500 passes` | **69.01 ms** · 8.8 MiB | 3.03 ms · 8.8 MiB | 3.17 ms *(strict: 69.31 ms)* | 0.04× | 0.05× *(strict: **1.00×**)* |
| **Tail LCG** (50M tail calls) | `all 50M TCO steps` | **70.11 ms** · 1.2 MiB | 1.92 ms · 1.1 MiB | 1.87 ms *(strict: 96.96 ms)* | 0.03× | 0.03× *(strict: **1.38×**)* |

### Linux x86-64 (`ubuntu-24.04` · CI Run [#52873233708](https://github.com/sidra-lang/benchmarks/actions/runs/52873233708))

![Sidra vs Grace vs Ichor on GitHub Actions ubuntu-24.04](assets/sidra-vs-grace-vs-ichor-linux-x86_64.png)

> **Engineering notes on observed gaps**:
> 1. **`vec_sum` & `tail_lcg`**: Both Grace and Ichor include compiler-specific algebraic passes (loop-invariant reduction hoisting and $O(\log N)$ affine recurrence exponentiation). Sidra executes all 500 passes (`4 GB`) and all 50,000,000 tail calls honestly (`1.00×` / `1.38×` vs Ichor `--no-alg-opt` on `macos-15`, `0.97×` / `4.82×` on `ubuntu-24.04`).
> 2. **`x86_64` baseline ISA**: Sidra `0.10.0` defaults to portable baseline `x86-64` (SSE2 only — no SSSE3/AVX2/FMA/SHA-NI/SSE4.2), whereas Grace & Ichor emit AVX2 + FMA + SHA-NI + hardware `crc32q` on Xeon. Enabling `-march=native` / CPU feature dispatch in Sidra will directly unlock `base64`, `sha256`, `crc32c`, `mandelbrot`, and `sum_proved` on x86-64.
> 3. **`churn`**: Grace and Ichor pair deterministic RAII with a large-buffer recycler (`~193 ms` M1), while Sidra's GC frees & re-maps each 8 MB buffer (`673 ms` M1).

## Reproducing Locally or on GitHub Actions

- **GitHub Actions**: Run the [`Benchmark: Grace vs Ichor (17-Workload Suite)`](../.github/workflows/bench-grace-vs-ichor.yml) workflow via `workflow_dispatch` on `macos-15` or `ubuntu-24.04`.
- **Local**:
  ```bash
  ./run.sh --grace-repo /path/to/grace --ichor-repo /path/to/ichor
  ```
