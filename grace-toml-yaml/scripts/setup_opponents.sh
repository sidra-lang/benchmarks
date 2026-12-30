#!/usr/bin/env bash
# Optional helper to fetch & compile opponent parsers (Grace, C++, Rust, Zig 0.14, Odin)
# into `.bench_data/bin/` for full 6-language head-to-head benchmarking.
# Skips any language whose toolchain is not installed on the host.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DEPS="${BENCH_DEPS_DIR:-$ROOT/.bench_data/deps}"
BIN="$ROOT/.bench_data/bin"
mkdir -p "$DEPS" "$BIN"

OS="$(uname -s)"
ARCH="$(uname -m)"
if [ "$OS" = "Darwin" ]; then
    export MACOSX_DEPLOYMENT_TARGET="${MACOSX_DEPLOYMENT_TARGET:-14.0}"
fi

# 1. C++ (toml++ & rapidyaml 0.16 single-header)
if command -v clang++ >/dev/null 2>&1; then
    echo "==> Building C++ (toml++ & rapidyaml 0.16)..."
    [ -f "$DEPS/toml.hpp" ] || curl -fsSL --retry 3 -o "$DEPS/toml.hpp" https://raw.githubusercontent.com/marzer/tomlplusplus/master/toml.hpp
    [ -f "$DEPS/ryml_all.hpp" ] || curl -fsSL --retry 3 -o "$DEPS/ryml_all.hpp" https://github.com/biojppm/rapidyaml/releases/download/v0.16.0/rapidyaml.v0.16.0.singlehdr.hpp
    if [ "$OS" = "Darwin" ] && [ "$ARCH" = "arm64" ]; then
        CPP_ARCH_FLAG="-mcpu=native"
    else
        CPP_ARCH_FLAG="-march=native"
    fi
    clang++ -std=c++20 -O3 "$CPP_ARCH_FLAG" -I"$DEPS" "$ROOT/opponents/cpp/bench_toml.cpp" -o "$BIN/cpp_toml"
    clang++ -std=c++20 -O3 "$CPP_ARCH_FLAG" -I"$DEPS" "$ROOT/opponents/cpp/bench_yaml.cpp" -o "$BIN/cpp_yaml"
else
    echo "  skip C++: clang++ not found"
fi

# 2. Rust (toml 0.8 & yaml-rust2)
if command -v cargo >/dev/null 2>&1; then
    echo "==> Building Rust (toml 0.8 & yaml-rust2)..."
    (cd "$ROOT/opponents/rust" && cargo build --release --target-dir "$ROOT/.bench_data/rust_target")
    cp "$ROOT/.bench_data/rust_target/release/rust_toml" "$BIN/rust_toml"
    cp "$ROOT/.bench_data/rust_target/release/rust_yaml" "$BIN/rust_yaml"
else
    echo "  skip Rust: cargo not found"
fi

# 3. Grace (std.toml & std.yaml)
GRACE_BIN="${GRACE_BIN:-$(command -v grace || true)}"
if [ -n "$GRACE_BIN" ] && [ -x "$GRACE_BIN" ]; then
    GRACE_VER_STR="$("$GRACE_BIN" --version 2>&1 || true)"
    echo "==> Building Grace ($GRACE_BIN: $GRACE_VER_STR)..."
    if printf '%s' "$GRACE_VER_STR" | grep -qE '0\.2\.'; then
        "$GRACE_BIN" build "$ROOT/opponents/grace/bench_toml.grace" --release --cpu=native -o "$BIN/grace_toml_nat"
        "$GRACE_BIN" build "$ROOT/opponents/grace/bench_yaml.grace" --release --cpu=native -o "$BIN/grace_yaml_nat"
    else
        "$GRACE_BIN" build "$ROOT/opponents/grace/bench_toml.grace" --release -o "$BIN/grace_toml_nat"
        "$GRACE_BIN" build "$ROOT/opponents/grace/bench_yaml.grace" --release -o "$BIN/grace_yaml_nat"
    fi
else
    echo "  skip Grace: set GRACE_BIN=/path/to/grace or put grace in PATH"
fi

# 4. Zig 0.14 (zig-toml & kubkon/zig-yaml)
ZIG_BIN="${ZIG_BIN:-$(command -v zig || true)}"
if [ -n "$ZIG_BIN" ] && [ -x "$ZIG_BIN" ]; then
    echo "==> Building Zig ($ZIG_BIN: $("$ZIG_BIN" version))..."
    [ -d "$DEPS/zig-toml" ] || git clone --depth 1 --branch last-zig-0.14.1 https://github.com/sam701/zig-toml.git "$DEPS/zig-toml"
    [ -d "$DEPS/zig-yaml" ] || git clone --depth 1 --branch zig-0.14.0 https://github.com/kubkon/zig-yaml.git "$DEPS/zig-yaml"
    if [ "$OS" = "Darwin" ]; then
        "$ZIG_BIN" build-obj -OReleaseFast -target aarch64-macos.14.0 -lc --dep toml \
            -Mroot="$ROOT/opponents/zig/bench_toml.zig" -Mtoml="$DEPS/zig-toml/src/root.zig" -femit-bin="$BIN/zig_toml.o"
        clang -O3 "$BIN/zig_toml.o" -o "$BIN/zig_toml"
        "$ZIG_BIN" build-obj -OReleaseFast -target aarch64-macos.14.0 -lc --dep yaml \
            -Mroot="$ROOT/opponents/zig/bench_yaml.zig" -Myaml="$DEPS/zig-yaml/src/lib.zig" -femit-bin="$BIN/zig_yaml.o"
        clang -O3 "$BIN/zig_yaml.o" -o "$BIN/zig_yaml"
    else
        "$ZIG_BIN" build-exe -OReleaseFast -lc --dep toml \
            -Mroot="$ROOT/opponents/zig/bench_toml.zig" -Mtoml="$DEPS/zig-toml/src/root.zig" -femit-bin="$BIN/zig_toml"
        "$ZIG_BIN" build-exe -OReleaseFast -lc --dep yaml \
            -Mroot="$ROOT/opponents/zig/bench_yaml.zig" -Myaml="$DEPS/zig-yaml/src/lib.zig" -femit-bin="$BIN/zig_yaml"
    fi
else
    echo "  skip Zig: set ZIG_BIN=/path/to/zig or put zig 0.14 in PATH"
fi

# 5. Odin (Up05/toml_parser & libyaml)
ODIN_BIN="${ODIN_BIN:-$(command -v odin || true)}"
if [ -n "$ODIN_BIN" ] && [ -x "$ODIN_BIN" ]; then
    echo "==> Building Odin ($ODIN_BIN: $("$ODIN_BIN" version))..."
    [ -d "$DEPS/toml_parser" ] || git clone --depth 1 https://github.com/Up05/toml_parser.git "$DEPS/toml_parser"
    mkdir -p "$ROOT/.bench_data/odin_toml_pkg"
    cp "$ROOT/opponents/odin/bench_toml.odin" "$ROOT/.bench_data/odin_toml_pkg/main.odin"
    ln -sfn "$DEPS/toml_parser" "$ROOT/.bench_data/odin_toml_pkg/toml"
    "$ODIN_BIN" build "$ROOT/.bench_data/odin_toml_pkg" -o:speed -out:"$BIN/odin_toml"
    LIBYAML_LIB="${LIBYAML_LIB:-}"
    if [ -z "$LIBYAML_LIB" ] && [ "$OS" = "Darwin" ]; then
        if command -v brew >/dev/null 2>&1 && brew --prefix libyaml >/dev/null 2>&1; then
            LIBYAML_LIB="$(brew --prefix libyaml)/lib"
        elif [ -d "/opt/homebrew/opt/libyaml/lib" ]; then
            LIBYAML_LIB="/opt/homebrew/opt/libyaml/lib"
        fi
    fi
    if [ -n "$LIBYAML_LIB" ] && [ -d "$LIBYAML_LIB" ]; then
        "$ODIN_BIN" build "$ROOT/opponents/odin/bench_yaml.odin" -file -o:speed \
            -extra-linker-flags:"-L$LIBYAML_LIB -Wl,-rpath,$LIBYAML_LIB" \
            -out:"$BIN/odin_yaml"
    else
        "$ODIN_BIN" build "$ROOT/opponents/odin/bench_yaml.odin" -file -o:speed -out:"$BIN/odin_yaml"
    fi
else
    echo "  skip Odin: set ODIN_BIN=/path/to/odin or put odin in PATH"
fi
echo "Done building available opponents."
