# Sidra Benchmarks

Public, GitHub-Actions–reproducible, parity-gated benchmark suites comparing **idiomatic, high-level, Z3-verified pure Sidra (`0.10.0`)** against modern systems languages and native `-O3` libraries.

Each benchmark suite has its own independent `workflow_dispatch` GitHub Actions workflow that builds fresh release toolchains on a single clean runner, runs official compliance gates, prints a full Markdown comparison table directly to the **GitHub Job Summary**, and uploads raw JSON/CSV and charts as artifacts.

## Suites

| Suite | Highlights | CI Workflow | Local Run |
| --- | --- | --- | --- |
| [**`grace-vs-ichor/`**](grace-vs-ichor/) — **Sidra vs Grace & Ichor (17-Workload Suite)** | Pure Sidra `0.10.0` (0 `Cell`/`while`/`unsafe`/C FFI + Z3 verified) using official [`json.sdr v0.3.0`](https://github.com/sidra-lang/json.sdr/releases/tag/v0.3.0) (**283/283 `JSONTestSuite`**), [`crypto.sdr v0.3.0`](https://github.com/sidra-lang/crypto.sdr/releases/tag/v0.3.0) (Muła-Lemire SIMD Base64, RFC 4648), & [`compress.sdr v0.3.0`](https://github.com/sidra-lang/compress.sdr/releases/tag/v0.3.0) (4-way Slicing-by-8 CRC-32C, RFC 3720) vs **Grace `0.4.0`** and **Ichor `0.11.0` / `0.12.0`** across all 17 workloads (8 Stdlib + 9 Codegen). **`macos-15` CI** ([Run #52873226119](https://github.com/sidra-lang/benchmarks/actions/runs/52873226119)): Core Codegen **1.00×** vs Ichor strict (`JSON` **1.03× vs Grace**, `Mandelbrot` **1.09× vs Grace**, `Spectral Norm` **1.80× vs Ichor**, `Tail LCG` **1.38× vs Ichor strict**). **`ubuntu-24.04` CI** ([Run #52873233708](https://github.com/sidra-lang/benchmarks/actions/runs/52873233708)): Core Codegen **1.04×** vs Ichor strict (`JSON` **1.08×**, `Mandelbrot` **1.02×**, `Collatz` **1.08×**, `Tail LCG` **4.82×**). | [`bench-grace-vs-ichor.yml`](.github/workflows/bench-grace-vs-ichor.yml) | `cd grace-vs-ichor && ./run.sh` |
| [**`grace-toml-yaml/`**](grace-toml-yaml/) — **Sidra vs Grace / TOML v1.0.0 & YAML 1.2** | Pure Sidra `0.10.0` using official [`toml.sdr v0.3.0`](https://github.com/sidra-lang/toml.sdr/releases/tag/v0.3.0) (**679/679 `toml-test v2.2.0`**, 0 `Cell`, 0 `while`, Z3 verified) & [`yaml.sdr v0.3.0`](https://github.com/sidra-lang/yaml.sdr/releases/tag/v0.3.0) (**228/350 `yaml-test-suite`**) vs **Grace `0.3.8`** (`b51efdb`, self-hosted native), C++ (`toml++` / `rapidyaml 0.16`), Zig `0.14.1`, Odin, and Rust `1.100.1` (`50,000` services, `7.17 MiB`, isolated C `wait4()` 5-run ABBA median). **`macos-15` CI** ([Run #52800966474](https://github.com/sidra-lang/benchmarks/actions/runs/52800966474)): TOML `16.48 ms` (**2.00× vs Grace**, `2.8×–21.3×` vs native, `1.53×` less RAM), YAML `14.76 ms` (**2.46× vs Grace**, `5.5×–19.2×` vs native, `1.86×` less RAM). **`ubuntu-24.04` CI** ([Run #52800979279](https://github.com/sidra-lang/benchmarks/actions/runs/52800979279)): TOML `12.29 ms` (**1.42× vs Grace**, `5.6×–32.2×` vs native), YAML `10.17 ms` (**1.71× vs Grace**, `7.6×–27.5×` vs native). | [`bench-grace-toml-yaml.yml`](.github/workflows/bench-grace-toml-yaml.yml) | `cd grace-toml-yaml && ./run.sh` |
| [**`blood-effects/`**](blood-effects/) — **Pure Algebraic Effects vs Blood, ripgrep & jq** | Pure algebraic effects (`L1`/`L2`, zero `Cell`/`while`/`unsafe`) + Z3 wired kernels vs Blood `v0.0.25`, `ripgrep`, and `jq` across `grep`, `jq`, `wc -l`, regex, and WasmGC `-Oz` (`2,968 B` raw / `1,719 B` gzip). | [`bench-blood-effects.yml`](.github/workflows/bench-blood-effects.yml) | `cd blood-effects && ./run.sh` |

### Featured — Sidra `0.10.0` vs Grace `0.4.0` vs Ichor `0.12.0` (17-Workload Suite · GitHub Actions `macos-15`)

![Sidra vs Grace vs Ichor on GitHub Actions macos-15](grace-vs-ichor/assets/sidra-vs-grace-vs-ichor.png)

### Featured — Sidra `0.10.0` (official `toml/yaml.sdr v0.3.0`) vs Grace `0.3.8` (GitHub Actions `macos-15`)

![Sidra vs Grace 0.3.8 / TOML & YAML on GitHub Actions macos-15](grace-toml-yaml/assets/sidra-vs-grace-toml-yaml.png)

## License

MIT
