use std::env;
use std::fs;
use std::process;
use std::time::Instant;
use yaml_rust2::YamlLoader;

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 2 {
        eprintln!("usage: rust_yaml <path> [--pure]");
        process::exit(2);
    }
    let show_pure = args.len() >= 3 && args[2] == "--pure";
    let raw = fs::read_to_string(&args[1]).expect("read file");
    let t0 = Instant::now();
    let docs = YamlLoader::load_from_str(&raw).expect("parse yaml");
    let pure_ms = t0.elapsed().as_secs_f64() * 1000.0;

    let doc = &docs[0];
    let title = doc["title"].as_str().unwrap_or("");
    let ver = doc["version"].as_i64().unwrap_or(0);
    let svcs = doc["services"].as_vec().expect("services vec");
    let count = svcs.len();
    let s0 = &svcs[0];
    let sm = &svcs[24999];
    let sl = &svcs[49999];

    if show_pure {
        eprintln!("pure_ms={:.3}", pure_ms);
    }
    println!(
        "ok count={} title={} ver={} s0={}:{}:{}:{} s24999={}:{}:{}:{} s49999={}:{}:{}:{}:{}",
        count,
        title,
        ver,
        s0["name"].as_str().unwrap_or(""),
        s0["port"].as_i64().unwrap_or(0),
        if s0["tls"].as_bool().unwrap_or(false) { 1 } else { 0 },
        s0["tags"][0].as_str().unwrap_or(""),
        sm["name"].as_str().unwrap_or(""),
        sm["port"].as_i64().unwrap_or(0),
        sm["workers"].as_i64().unwrap_or(0),
        sm["tags"][1].as_str().unwrap_or(""),
        sl["name"].as_str().unwrap_or(""),
        sl["port"].as_i64().unwrap_or(0),
        if sl["tls"].as_bool().unwrap_or(false) { 1 } else { 0 },
        sl["region"].as_str().unwrap_or(""),
        sl["tags"][1].as_str().unwrap_or(""),
    );
}
