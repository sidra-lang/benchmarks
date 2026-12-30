# Sidra Benchmarks — Pure Algebraic Effects vs Blood, ripgrep & jq

Reproducible benchmark suite testing **idiomatic, high-level Sidra** (`sidra 0.9.0`) against **Blood `v0.0.25`**, `ripgrep`, and `jq`.

Every Sidra program in [`src/`](src/) is written with:
- **Zero `Cell`, zero `while`, zero `unsafe`, zero raw `Ptr` / `local Ptr`**
- **Real Algebraic Effects** (`effect` / `match ... effect`), verified via `sidra build --report-effects` to compile to **Layer-1 zero-allocation evidence passing** (`L1`) and `Fail` (`L2`)
- **Immutable `for (...)` state loops** and exhaustive ADT pattern matching
- **Built-in Z3 formal verification** (`verified def` + `sidra verify --check-wired`, `0 orphan` kernels)
- **Zero hardcoded queries, field names, or regex patterns** (runtime-parsed and cross-checked byte-for-byte on unseen queries/regexes against `jq` and `rg`)

![Blood vs Sidra on Apple M5](assets/sidra-vs-blood-x.png)

## Quick Start (One-Command Repro)

```bash
git clone https://github.com/sidra-lang/benchmarks
cd benchmarks
./run.sh
```

What `./run.sh` does automatically:
1. Generates deterministic corpora into `.bench_data/corpora/` (`48 MiB` log, `14 MiB` NDJSON, `14 MiB` JSON array, RFC 4180 CSV — identical dual-LCG seeds to Blood's CLI benchmark suite).
2. Runs `sidra check` and `sidra verify --check-wired` (Z3 proof + live hot-path wiring check) on every source file.
3. Builds every benchmark with `sidra build --report-effects`, recording cold (`--no-cache`) / warm compile times, L1/L2 effect tiers, stripped native binary sizes, and WasmGC `-Oz` size (`WebAssembly.validate() == true`).
4. Runs strict alternating **ABBA 9-round (+2 warmup)** benchmarks with a **100% SHA-256 byte-for-byte parity gate**, printing prettified summary tables to the terminal and saving JSON to `.bench_data/results.json`.

### Optional Flags

```bash
./run.sh --quick                    # Fast smoke run (3 ABBA rounds, 1 warmup)
./run.sh --rounds 15                # Custom ABBA round count
./run.sh --blood-dir /path/to/bins  # Include Blood binaries (bgrep[_rel], bjq[_rel], bwc[_rel])
./run.sh --no-color                 # Plain ASCII/Unicode output without ANSI colors
```

If `blood`, `rg`, `jq`, `node`, or `wasm-opt` are not installed, `./run.sh` smoothly skips those optional comparisons and still runs the full Sidra suite cleanly.

## Reference Results (Apple M5, macOS arm64, ABBA 9-Round Medians)

### Tier A — Pure High-Level Algebraic Effects (Zero Manual `std.simd` Vectors)

| Workload | Sidra LOC / Cold / Stripped | Blood `v0.0.25` | **Sidra `0.9.0`** | `rg` / `jq` | Sidra vs Blood |
| --- | --- | ---: | ---: | ---: | ---: |
| `grep -c ERROR` (48 MiB) | 73 LOC / **0.241 s** / **86.5 KB** | 6.70 ms | **5.52 ms** | `rg`: 7.80 ms | **1.22× faster** (1.42× vs `rg`) |
| `jq -r '.level'` (14 MiB, 0 SIMD) | 487 LOC / **0.256 s** / **103.6 KB** | 16.06 ms | **12.55 ms** | `jq`: 152.71 ms | **1.28× faster** (12.2× vs `jq`) |
| `jq -c 'select(.status >= 400) \| {id, level, ms}'` | same (`sjq_eff.sdr`) | 17.15 ms | **14.97 ms** | `jq`: 183.12 ms | **1.15× faster** (12.2× vs `jq`) |
| `jq -r '.[] \| select(.status >= 500) \| .id'` | same (`sjq_eff.sdr`) | 15.25 ms | **13.32 ms** | `jq`: 170.70 ms | **1.15× faster** (12.8× vs `jq`) |
| `wc -l` (48 MiB) | 95 LOC / **0.301 s** / **108.9 KB** | **3.62 ms** | 3.94 ms | — | 1.09× (CPU **-14%**, RSS **-38%**) |
| `grep` regex (0 manual SIMD) | 354 LOC / **0.269 s** / **103.4 KB** | **13.02 ms** | 16.17 ms | `rg`: 32.75 ms | 1.24× (**2.03× vs `rg`**) |

### Tier B — Explicitly Separated: Algebraic Effects + `std.simd` 64B Dynamic Prefilter

| Workload | Sidra LOC / Cold / Stripped | Blood `v0.0.25` | **Sidra `0.9.0`** | `rg` | Sidra vs Blood |
| --- | --- | ---: | ---: | ---: | ---: |
| `grep` regex (`sgrep_regex_simd.sdr`) | 442 LOC / **0.282 s** / **103.4 KB** | 13.02 ms | **9.93 ms** | 32.75 ms | **1.31× faster** (**3.30× vs `rg`**) |

### WasmGC `-Oz` (`WebAssembly.validate() == true`)

- [`src/wasm_eff.sdr`](src/wasm_eff.sdr) — RFC 4180 CSV parser using 3 composed Algebraic Effects (`CsvSink` L1 + `State FoldAcc` L1 + `Fail String` L2) + Z3-verified span invariant: **`3,417 B` raw / `1,952 B` gzip** (`11 ms` cold compile; **`2,968 B` / `1,719 B` gzip** after `wasm-opt -Oz`).

## Scope & Methodology Notes

1. **CLI Feature Scope**: Blood's `bgrep` (29,980 non-test LOC, 3.77 MB) and `bjq` (35,447 non-test LOC, 3.58 MB) are full multi-feature CLIs (directory traversal, compression, full jq VM). Sidra's benchmarks (73–487 LOC) are focused single-file engines, so raw binary size and LOC are not a feature-for-feature comparison. None of the Sidra files hardcode queries, field names, or regexes: `sjq_eff` and `sgrep_regex_*` parse their inputs at runtime and are cross-checked on unseen queries/regexes against `jq` and `rg`.
2. **Stdlib `memchr` vs Manual SIMD**: Tier A uses only standard-library byte search/count calls (`immBytesFindByte`, `bytesCountByte`) with zero manual SIMD vectors (`sjq_eff.sdr` imports zero `std.simd`). Tier B (`sgrep_regex_simd.sdr`) is separated explicitly.
3. **Memory (RSS)**: `sgrep_*` uses zero-copy `mmapBytes` (~50–58 MiB `ru_maxrss` on macOS because mmap resident pages are counted), whereas Blood streams in 256 KiB buffers (4–5.6 MiB). When Sidra uses streaming positioned reads (`swc_lines_eff.sdr`), Peak RSS is **4.34 MiB** vs Blood's **6.97 MiB**.
4. **WasmGC vs Linear-Memory Wasm32**: Sidra compiles directly to native WasmGC with zero linear-memory GC runtime; Blood's `wasm32 -Oz` bundles linear memory plus its full `pkg/*` libraries.

## Repository Layout

```text
src/
  sgrep_count_eff.sdr   # Literal line count: MatchSink (L1) + State (L1) + Fail (L2) + Z3
  sgrep_regex_eff.sdr   # Runtime regex AST + MatchSink (L1), zero manual SIMD
  sgrep_regex_simd.sdr  # Same regex AST + MatchSink (L1) + std.simd 64B prefilter
  sjq_eff.sdr           # Runtime jq-subset AST + JsonOut (L1) + Fail (L2), zero std.simd
  swc_lines_eff.sdr     # 4-way parMap + LineSink (L1) + State (L1) + Z3 partition bounds
  wasm_eff.sdr          # WasmGC -Oz RFC 4180 CSV parser: CsvSink + State + Fail + Z3
scripts/
  gen_corpus.py         # Deterministic corpus generator (identical LCG seeds)
  bench.py              # Verify, build, parity-check, ABBA runner & table formatter
run.sh                  # One-command entry point
assets/
  sidra-vs-blood-x.png  # Summary comparison graphic
```

## License

MIT
