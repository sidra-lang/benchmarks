# Sidra `v0.12.0` — Roast Native Backend (Wave N3) vs LLVM `-O2` (4-Dimension Suite)

Public, GitHub-Actions–reproducible, parity-gated 4-dimension benchmark comparing **Sidra `v0.12.0`'s pure-Sidra Roast Native Backend (`--backend=native`, Wave N3 — Mach-O arm64 & ELF64 x86_64)** against **LLVM 20 (`--backend=llvm -O2` and `--dev`)** across:

1. **Arena 20 Runtime** — all 20 CompilerBench Arena pure-Sidra jobs × 24 seeds (**480/480 byte-exact parity gate**), featuring **stdlib Wave 3C-2** (`std.regex` SIMD-prefiltered DFA, `std.bigint` base-2⁶⁴) and **physical 0-`while`**.
2. **Cold Compile Speed** — isolated `--no-cache` cold builds (fresh `SIDRA_CACHE_DIR` per run, interleaved 3-round median).
3. **Stripped Binary Size** — `--strip` native executable bytes (`Arena 20` & `bench_gc`).
4. **`bench_gc` Runtime** — all 5 Perceus RC & MT cycle-GC scenarios from `sidra.sdr/scripts/bench_gc/workload.sdr` (**5/5 output parity gate**).

## GitHub Actions CI Results (`Sidra v0.12.0` · `fb84a4c631`)

| Runner | Hardware / Format | 1. Arena 20 Geomean | 2. Arena 20 Cold Compile | 3. Stripped Size | 4. `bench_gc` Geomean | CI Run | Raw Data |
| --- | --- | ---: | ---: | ---: | ---: | --- | --- |
| **`macos-15`** | Apple M1 (Virtual) · `arm64` Mach-O | **`8.35 ms`** (`2.27×` vs `-O2` `3.67 ms`) | **`1,762 ms`** (**`1.69×` faster** vs `-O2` `2,973 ms`) | **`417.4 KiB`** (`1.41×` vs `-O2` `296.9 KiB`) | **`88.79 ms`** (`1.65×` vs `-O2` `53.81 ms`) | [Run #53147853504](https://github.com/sidra-lang/benchmarks/actions/runs/53147853504) | [JSON](results/macos-15.json) · [CSV](results/macos-15.csv) |
| **`ubuntu-24.04`** | AMD EPYC 9V74 · `x86_64` ELF64 | **`7.08 ms`** (`2.44×` vs `-O2` `2.91 ms`) | **`1,164 ms`** (**`2.30×` faster** vs `-O2` `2,681 ms`, **`1.03×` faster** vs `--dev` `1,204 ms`) | **`495.7 KiB`** (`2.11×` vs `-O2` `234.6 KiB`) | **`64.38 ms`** (`1.71×` vs `-O2` `37.57 ms`) | [Run #53147860476](https://github.com/sidra-lang/benchmarks/actions/runs/53147860476) | [JSON](results/ubuntu-24.04.json) · [CSV](results/ubuntu-24.04.csv) |

### Arena 20 Per-Job Runtime (Median ms · 480/480 Exact Parity)

| Job | `macos-15` Roast | `macos-15` LLVM `-O2` | `macos-15` Ratio | `ubuntu-24.04` Roast | `ubuntu-24.04` LLVM `-O2` | `ubuntu-24.04` Ratio |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `mix` | 6.03 ms | 3.43 ms | 1.76× | **2.21 ms** | 2.21 ms | **1.00×** |
| `nbody` | 6.09 ms | 0.83 ms | 7.32× | 11.52 ms | 1.12 ms | 10.31× |
| `matrix` | 6.62 ms | 1.15 ms | 5.77× | 9.38 ms | 1.20 ms | 7.80× |
| `sieve` | 6.40 ms | 1.99 ms | 3.22× | 4.17 ms | 2.60 ms | 1.61× |
| `sort` | 13.62 ms | 7.83 ms | 1.74× | 14.97 ms | 6.67 ms | 2.24× |
| `words` | 27.01 ms | 13.11 ms | 2.06× | 17.98 ms | 6.84 ms | 2.63× |
| `route` | 11.51 ms | 5.48 ms | 2.10× | 7.97 ms | 4.21 ms | 1.89× |
| `life` | 3.25 ms | 2.12 ms | 1.53× | 4.07 ms | 1.97 ms | 2.07× |
| `trees` | 5.34 ms | 1.08 ms | 4.94× | 4.19 ms | 1.17 ms | 3.59× |
| `shapes` | 8.34 ms | 6.06 ms | 1.38× | 7.54 ms | 6.06 ms | 1.24× |
| `lru` | 8.20 ms | 4.74 ms | 1.73× | 7.32 ms | 4.68 ms | 1.56× |
| `snapshots` | 12.54 ms | 11.53 ms | 1.09× | 7.92 ms | 6.16 ms | 1.28× |
| `parse` | 6.66 ms | 3.11 ms | 2.14× | 4.73 ms | 1.46 ms | 3.24× |
| `vm` | 7.87 ms | 3.28 ms | 2.40× | 6.79 ms | 3.16 ms | 2.15× |
| `markdown` | 6.55 ms | 3.47 ms | 1.89× | 5.04 ms | 2.07 ms | 2.43× |
| `squeeze` | 6.68 ms | 3.79 ms | 1.76× | 7.16 ms | 3.15 ms | 2.27× |
| **`regex`** (`std.regex` SIMD DFA) | 13.85 ms | **7.41 ms** | 1.87× | 8.51 ms | **3.69 ms** | 2.30× |
| **`bigint`** (`std.bigint` base-2⁶⁴) | 35.52 ms | **7.97 ms** | 4.46× | 36.76 ms | **6.39 ms** | 5.75× |
| `json` (`json.sdr v0.3.1`) | 13.59 ms | 7.34 ms | 1.85× | 11.66 ms | 5.03 ms | 2.32× |
| `digest` | 1.80 ms | 1.22 ms | 1.48× | 1.47 ms | 0.86 ms | 1.71× |
| **Geomean (20 jobs)** | **8.35 ms** | **3.67 ms** | **2.27×** | **7.08 ms** | **2.91 ms** | **2.44×** |

### `bench_gc` Per-Scenario Runtime (Median ms · 5/5 Exact Parity)

| Scenario | `macos-15` Roast | `macos-15` LLVM `-O2` | `macos-15` Ratio | `ubuntu-24.04` Roast | `ubuntu-24.04` LLVM `-O2` | `ubuntu-24.04` Ratio |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `short_lived_alloc` | 163.92 ms | 89.00 ms | 1.84× | 127.97 ms | 62.76 ms | 2.04× |
| `large_graph_traverse` | 127.08 ms | 67.24 ms | 1.89× | 104.02 ms | 59.32 ms | 1.75× |
| `large_array_wb` | 213.21 ms | 97.53 ms | 2.19× | 156.32 ms | 75.40 ms | 2.07× |
| `streaming_large_rss` | **6.50 ms** | 8.00 ms | **0.81×** | 4.40 ms | 4.16 ms | 1.06× |
| `multicore_par` | 191.11 ms | 96.65 ms | 1.98× | 120.79 ms | 64.09 ms | 1.89× |
| **Geomean (5 scenarios)** | **88.79 ms** | **53.81 ms** | **1.65×** | **64.38 ms** | **37.57 ms** | **1.71×** |

## Reproducing

- **GitHub Actions**: Run [`Benchmark: Roast Native Backend (4-Dimension Suite)`](../.github/workflows/bench-roast-native.yml) via `workflow_dispatch` on `macos-15` or `ubuntu-24.04`.
- **Local**:
  ```bash
  ARENA_DIR=/path/to/leaderboards/fighters/sidra BENCH_GC=/path/to/sidra.sdr/scripts/bench_gc/workload.sdr ./run.sh
  ```
