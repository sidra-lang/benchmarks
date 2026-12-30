# Sidra Benchmarks

Reproducible, parity-gated benchmark suites comparing **idiomatic, high-level, Z3-verified pure Sidra (`0.9.0`)** against modern systems languages and native `-O3` libraries on Apple Silicon.

## Suites

| Suite | Highlights | Quick Run |
| --- | --- | --- |
| [**`grace-toml-yaml/`**](grace-toml-yaml/) — **Sidra vs Grace / TOML v1.0.0 & YAML 1.2** | Pure Sidra 8-byte flat-tape SWAR+NEON parsers vs Grace `0.2.17`, C++ (`toml++` / `rapidyaml 0.16`), Zig `0.14`, Odin, and Rust `1.101` (`50,000` services, `7.17 MiB`, isolated C `wait4()` 5-run median). **TOML**: `5.63 ms` E2E / `3.60 ms` pure (**2.09 GB/s**, `13.95 MiB` RSS — **2.23× faster & 1.28× less RAM vs Grace**, **4.6×–31.8× vs native**). **YAML**: `6.84 ms` E2E / `4.58 ms` pure (**1.64 GB/s**, `13.95 MiB` RSS — **2.58× faster & 1.28× less RAM vs Grace**, **7.8×–24.3× vs native**). | `cd grace-toml-yaml && ./run.sh` |
| [**`blood-effects/`**](blood-effects/) — **Pure Algebraic Effects vs Blood, ripgrep & jq** | Pure algebraic effects (`L1`/`L2`, zero `Cell`/`while`/`unsafe`) + Z3 wired kernels vs Blood `v0.0.25`, `ripgrep`, and `jq` across `grep`, `jq`, `wc -l`, regex, and WasmGC `-Oz` (`2,968 B` raw / `1,719 B` gzip). | `cd blood-effects && ./run.sh` |

### Featured — Sidra vs Grace / TOML & YAML (Apple M5)

![Sidra vs Grace / TOML & YAML on Apple M5](grace-toml-yaml/assets/sidra-vs-grace-toml-yaml.png)

## License

MIT
