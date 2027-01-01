# Sidra vs Grace vs Ichor — 17-Workload Benchmark Suite

Public, GitHub-Actions–reproducible, parity-gated 3-way benchmark comparing **pure high-level Sidra (`0.12.0`)** against **Grace (`0.5.6`)** and **Ichor (`0.13.0` / `v0.24.0`)** across all **17 workloads** (8 Stdlib/Library + 9 Core Codegen) from [`egoist/grace/bench/vs_ichor.py`](https://github.com/egoist/grace/blob/master/bench/vs_ichor.py).

Every Sidra program is written in **100% pure high-level Sidra** — **zero `Cell`, zero `while` (physically removed in Sidra `v0.12.0`), zero `unsafe`, zero raw `Ptr`, zero C FFI** — with Z3-verified kernels (`sidra verify`) and official `sidra-lang/* v0.3.1` packages for generic library tasks:

- **JSON (`json`)**: official [`sidra-lang/json.sdr v0.3.1`](https://github.com/sidra-lang/json.sdr/releases/tag/v0.3.1) (**Nicolas Seriot `JSONTestSuite` `y_` 95/95 + `n_` 188/188 = 283/283 = 100.0%**, Z3 verified, Native + JS + WasmGC).
- **Base64 (`base64`)**: official [`sidra-lang/crypto.sdr v0.3.1`](https://github.com/sidra-lang/crypto.sdr/releases/tag/v0.3.1) (Muła-Lemire pure `std.simd` Base64, RFC 4648 Section 4/5 100% pass, Z3 verified, Native + JS + WasmGC).
- **CRC-32C (`crc32c`)**: official [`sidra-lang/compress.sdr v0.3.1`](https://github.com/sidra-lang/compress.sdr/releases/tag/v0.3.1) (pure portable 4-way Slicing-by-8 + GF(2) combine, RFC 3720 Castagnoli 100% pass, Z3 verified, Native + JS + WasmGC).
- **SHA-256 (`sha256`), HashMap (`mapint`), Arrays/SIMD**: built-in `std.sha256`, `std.map`, `std.vec`, `std.bytes`, `std.simd`.
- **Pure algorithm & codegen benchmarks**: clean self-TCO Sidra under [`sidra/src/`](sidra/src/) (no custom parsers or C shims).

## GitHub Actions CI Results (`Sidra v0.12.0`)

| Runner | Hardware | Versions | Core Codegen (strict vs Ichor) | Key v0.12.0 Highlights | CI Run | Raw Data & Chart |
| --- | --- | --- | ---: | --- | --- | --- |
| **`macos-15`** | Apple M1 (Virtual) · `arm64` | Sidra `0.12.0` vs Grace `0.5.6` vs Ichor `0.13.0` | **0.86×** | `Base64` `33.18 → 22.42 ms` (**1.48×** vs `0.10.0`), `HashMap` `72.31 → 53.21 ms` (**1.36×**), `BinaryHeap` `105.72 → 69.00 ms` (**1.53×**), `Vec Churn` `672.68 → 269.29 ms` (**2.50×**), `JSON` **1.06× vs Ichor**, `Quicksort` **1.02× vs Ichor**, `Tail LCG` **1.29× vs Ichor strict** | [Run #53147190280](https://github.com/sidra-lang/benchmarks/actions/runs/53147190280) | [JSON](results/macos-15.json) · [CSV](results/macos-15.csv) · [4:5 PNG](assets/sidra-vs-grace-vs-ichor.png) |
| **`ubuntu-24.04`** | AMD EPYC 7763 · `x86_64` | Sidra `0.12.0` vs Grace `0.5.6` vs Ichor `0.13.0` | **0.78×** | `Tail LCG` **4.77× vs Ichor strict** (`16.37 ms` vs `78.10 ms`), `Quicksort` `0.95× vs Ichor`, `BinaryHeap` `0.86× vs Ichor` | [Run #53147200311](https://github.com/sidra-lang/benchmarks/actions/runs/53147200311) | [JSON](results/ubuntu-24.04.json) · [CSV](results/ubuntu-24.04.csv) · [4:5 PNG](assets/sidra-vs-grace-vs-ichor-linux-x86_64.png) |

### Apple Silicon (`macos-15` · CI Run [#53147190280](https://github.com/sidra-lang/benchmarks/actions/runs/53147190280))

![Sidra vs Grace vs Ichor on GitHub Actions macos-15](assets/sidra-vs-grace-vs-ichor.png)

#### Track 1 — Stdlib & Official Packages (8 Workloads, 7-Round ABBA Median)

| Workload | Sidra Impl | Sidra `0.12.0` | Grace `0.5.6` | Ichor `0.13.0` | Sidra vs Grace | Sidra vs Ichor |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **SHA-256** (64 MiB digest) | `std.sha256` | **44.59 ms** · 65.4 MiB | 40.43 ms · 65.3 MiB | 39.20 ms · 65.2 MiB | 0.91× | 0.88× |
| **Base64** (32 MiB enc+dec) | `crypto.sdr v0.3.1` | **22.42 ms** · 108.0 MiB | 20.20 ms · 76.1 MiB | 15.22 ms · 75.9 MiB | 0.90× | 0.68× |
| **JSON** (100k objs · 7.8 MB) | `json.sdr v0.3.1` | **12.85 ms** · 18.7 MiB | 12.35 ms · 8.7 MiB | 13.68 ms · 9.4 MiB | 0.96× | **1.06×** |
| **CRC-32C** (100 MB Castagnoli) | `compress.sdr v0.3.1` | **56.44 ms** · 96.8 MiB | 20.56 ms · 96.6 MiB | 18.48 ms · 96.5 MiB | 0.36× | 0.33× |
| **Sort** (2M i64 ascending) | `pure Sidra radix` | **40.34 ms** · 31.9 MiB | 24.78 ms · 16.7 MiB | 21.32 ms · 16.6 MiB | 0.61× | 0.53× |
| **HashMap** (2.5M ops) | `std.map` | **53.21 ms** · 35.2 MiB | 37.60 ms · 19.7 MiB | 35.76 ms · 19.7 MiB | 0.71× | 0.67× |
| **BinaryHeap** (2M push+pop) | `pure Sidra 4-ary` | **69.00 ms** · 8.9 MiB | 25.50 ms · 8.9 MiB | 59.89 ms · 8.8 MiB | 0.37× | 0.87× |
| **Vec Churn** (4 GB, 500×8 MB) | `MutArray + std.simd` | **269.29 ms** · 8.8 MiB | 155.12 ms · 8.8 MiB | 170.63 ms · 8.9 MiB | 0.58× | 0.63× |

#### Track 2 — Core Codegen (9 Workloads, 5-Round ABBA Median)

| Workload | Sidra Impl | Sidra `0.12.0` | Grace `0.5.6` | Ichor `0.13.0` | Sidra vs Grace | Sidra vs Ichor |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Mandelbrot** (2000² · 200 iters) | `std.simd 2×F64x4` | **258.42 ms** · 1.3 MiB | 254.49 ms · 1.1 MiB | 227.30 ms · 1.2 MiB | 0.98× | 0.88× |
| **Spectral Norm** (N=2000 · 10 iters) | `std.simd F64x4` | **92.50 ms** · 1.3 MiB | 45.07 ms · 1.3 MiB | 59.51 ms · 1.2 MiB | 0.49× | 0.64× |
| **N-Body** (5M steps f64) | `pure TCO f64` | **268.72 ms** · 1.2 MiB | 201.57 ms · 1.2 MiB | 222.77 ms · 1.1 MiB | 0.75× | 0.83× |
| **Sum Proved** (100M i64 · Z3) | `Z3 + std.simd` | **157.47 ms** · 764.1 MiB | 127.93 ms · 764.1 MiB | 120.23 ms · 764.1 MiB | 0.81× | 0.76× |
| **Collatz** (1..=1M steps) | `pure TCO scalar` | **149.22 ms** · 1.3 MiB | 98.47 ms · 1.1 MiB | 96.08 ms · 1.2 MiB | 0.66× | 0.64× |
| **Quicksort** (2M i64 Hoare) | `pure TCO in-place` | **157.60 ms** · 16.5 MiB | 110.52 ms · 16.4 MiB | 160.63 ms · 16.4 MiB | 0.70× | **1.02×** |
| **Sieve 50M** (50M byte sieve) | `std.bytes + std.simd` | **247.14 ms** · 49.0 MiB | 78.57 ms · 48.8 MiB | 230.69 ms · 48.9 MiB | 0.32× | 0.93× |
| **Vec Sum** (500×1M reads) | `all 500 passes` | **64.43 ms** · 8.9 MiB | 2.73 ms · 8.8 MiB | 2.66 ms *(strict: 59.03 ms)* | 0.04× | 0.04× *(strict: 0.92×)* |
| **Tail LCG** (50M tail calls) | `all 50M TCO steps` | **77.86 ms** · 1.2 MiB | 2.29 ms · 1.1 MiB | 2.25 ms *(strict: 100.64 ms)* | 0.03× | 0.03× *(strict: **1.29×**)* |

### Linux x86-64 (`ubuntu-24.04` · CI Run [#53147200311](https://github.com/sidra-lang/benchmarks/actions/runs/53147200311))

![Sidra vs Grace vs Ichor on GitHub Actions ubuntu-24.04](assets/sidra-vs-grace-vs-ichor-linux-x86_64.png)

> **Engineering notes**:
> 1. **Sidra `0.10.0 → 0.12.0` real gains on `macos-15`**: Wave 3A/3B/3C-1 + TLS oversize-slab reuse delivered major speedups on the same Apple M1 runner: `Vec Churn` **2.50×** (`672.68 → 269.29 ms`), `BinaryHeap` **1.53×** (`105.72 → 69.00 ms`), `Base64` **1.48×** (`33.18 → 22.42 ms`), `HashMap` **1.36×** (`72.31 → 53.21 ms`), `Sieve 50M` **1.20×** (`296.13 → 247.14 ms`).
> 2. **`vec_sum` & `tail_lcg`**: Both Grace and Ichor include compiler-specific algebraic passes (loop-invariant reduction hoisting and $O(\log N)$ affine recurrence exponentiation). Sidra executes all 500 passes (`4 GB`) and all 50,000,000 tail calls honestly (`0.92×` / `1.29×` vs Ichor `--no-alg-opt` on `macos-15`, `0.96×` / `4.77×` on `ubuntu-24.04`).
> 3. **Hardware ISA note on `ubuntu-24.04`**: Sidra `v0.12.0` defaults to `--cpu=v3` (`x86-64-v3`, AVX2/FMA) without SHA-NI / hardware `crc32q` intrinsics in `compress.sdr` (pure portable Slicing-by-8), whereas Grace & Ichor emit hardware SHA-NI / `crc32q`.

## Reproducing Locally or on GitHub Actions

- **GitHub Actions**: Run the [`Benchmark: Grace vs Ichor (17-Workload Suite)`](../.github/workflows/bench-grace-vs-ichor.yml) workflow via `workflow_dispatch` on `macos-15` or `ubuntu-24.04`.
- **Local**:
  ```bash
  ./run.sh --grace-repo /path/to/grace --ichor-repo /path/to/ichor
  ```
