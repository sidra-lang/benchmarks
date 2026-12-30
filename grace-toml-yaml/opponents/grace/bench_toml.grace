use std.fs
use std.sys
use std.time
use std.str
use std.toml.{TomlDoc}

fn main() {
    if sys.argc() < 2 {
        eprintln("usage: grace_toml <path> [--pure]")
        sys.exit(2)
    }
    let path = sys.arg(1)
    let show_pure = sys.argc() >= 3 && str.eq(sys.arg(2), "--pure")
    let raw = fs.read_text(path)
    let t0 = time.now_ns()
    let doc = TomlDoc.parse(raw)
    let t1 = time.now_ns()
    if !doc.is_valid() {
        eprintln("invalid toml")
        sys.exit(1)
    }
    let title = doc.get_str("title")
    let ver = doc.get_i64("version")
    let count = doc.path_len("services")
    let s0_name = doc.get_path("services.0.name")
    let s0_port = doc.get_path_i64("services.0.port")
    let s0_tls = if doc.get_path_bool("services.0.tls") { 1 } else { 0 }
    let s0_tag = doc.get_path("services.0.tags.0")
    let sm_name = doc.get_path("services.24999.name")
    let sm_port = doc.get_path_i64("services.24999.port")
    let sm_w = doc.get_path_i64("services.24999.workers")
    let sm_tag = doc.get_path("services.24999.tags.1")
    let sl_name = doc.get_path("services.49999.name")
    let sl_port = doc.get_path_i64("services.49999.port")
    let sl_tls = if doc.get_path_bool("services.49999.tls") { 1 } else { 0 }
    let sl_reg = doc.get_path("services.49999.region")
    let sl_tag = doc.get_path("services.49999.tags.1")
    if show_pure {
        let pure_ms = ((t1 - t0) as f64) / 1000000.0
        eprintln("pure_ms=${pure_ms}")
    }
    println("ok count=${count} title=${title} ver=${ver} s0=${s0_name}:${s0_port}:${s0_tls}:${s0_tag} s24999=${sm_name}:${sm_port}:${sm_w}:${sm_tag} s49999=${sl_name}:${sl_port}:${sl_tls}:${sl_reg}:${sl_tag}")
}
