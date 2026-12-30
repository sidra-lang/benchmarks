# Sidra Benchmarks

Public, GitHub-Actions–reproducible, parity-gated benchmark suites comparing **idiomatic, high-level, Z3-verified pure Sidra (`0.10.0`)** against modern systems languages and native `-O3` libraries.

Each benchmark suite has its own independent `workflow_dispatch` GitHub Actions workflow that builds fresh release toolchains on a single clean runner, prints a full Markdown comparison table directly to the **GitHub Job Summary**, and uploads raw JSON/CSV and charts as artifacts.

## Suites

| Suite | Highlights | CI Workflow | Local Run |
| --- | --- | --- | --- |
| [**`grace-toml-yaml/`**](grace-toml-yaml/) — **Sidra vs Grace / TOML v1.0.0 & YAML 1.2** | Pure Sidra `0.10.0` 8-byte flat-tape SWAR+SIMD parsers vs **Grace `0.3.8`** (`b51efdb`, self-hosted native), C++ (`toml++` / `rapidyaml 0.16`), Zig `0.14.1`, Odin, and Rust `1.100.1` (`50,000` services, `7.17 MiB`, isolated C `wait4()` 5-run ABBA median). **`macos-15` CI** ([Run #52789526329](https://github.com/sidra-lang/benchmarks/actions/runs/52789526329)): TOML `13.13 ms` (**3.44× vs Grace**, `4.4×–38.0×` vs native, `1.86×` less RAM), YAML `12.15 ms` (**4.66× vs Grace**, `9.2×–32.2×` vs native, `1.86×` less RAM). **`ubuntu-24.04` CI** ([Run #52789589879](https://github.com/sidra-lang/benchmarks/actions/runs/52789589879)): TOML `8.81 ms` (**3.02× vs Grace**, `8.0×–41.9×` vs native), YAML `7.64 ms` (**3.77× vs Grace**, `12.8×–37.7×` vs native). | [`bench-grace-toml-yaml.yml`](.github/workflows/bench-grace-toml-yaml.yml) | `cd grace-toml-yaml && ./run.sh` |
| [**`blood-effects/`**](blood-effects/) — **Pure Algebraic Effects vs Blood, ripgrep & jq** | Pure algebraic effects (`L1`/`L2`, zero `Cell`/`while`/`unsafe`) + Z3 wired kernels vs Blood `v0.0.25`, `ripgrep`, and `jq` across `grep`, `jq`, `wc -l`, regex, and WasmGC `-Oz` (`2,968 B` raw / `1,719 B` gzip). | [`bench-blood-effects.yml`](.github/workflows/bench-blood-effects.yml) | `cd blood-effects && ./run.sh` |

### Featured — Sidra `0.10.0` vs Grace `0.3.8` / TOML & YAML (GitHub Actions `macos-15`)

![Sidra vs Grace 0.3.8 / TOML & YAML on GitHub Actions macos-15](grace-toml-yaml/assets/sidra-vs-grace-toml-yaml.png)

## License

MIT
