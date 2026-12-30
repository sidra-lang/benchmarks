package main

import "core:fmt"
import "core:os"
import "core:time"
import toml "toml"

main :: proc() {
    if len(os.args) < 2 {
        fmt.eprintln("usage: odin_toml <path> [--pure]")
        os.exit(2)
    }
    path := os.args[1]
    show_pure := len(os.args) >= 3 && os.args[2] == "--pure"

    data, os_err := os.read_entire_file_from_path(path, context.allocator)
    if os_err != nil {
        fmt.eprintln("failed to read file")
        os.exit(1)
    }

    t0 := time.now()
    root, err := toml.parse(string(data), path, context.allocator)
    t1 := time.now()
    if err.type != .None {
        toml.print_error(err)
        os.exit(1)
    }

    title := toml.get_string_panic(root, "title")
    ver := toml.get_i64_panic(root, "version")
    svcs := toml.get_list_panic(root, "services")
    count := len(svcs^)

    s0 := svcs[0].(^toml.Table)
    sm := svcs[24999].(^toml.Table)
    sl := svcs[49999].(^toml.Table)

    s0_tags := toml.get_list_panic(s0, "tags")
    sm_tags := toml.get_list_panic(sm, "tags")
    sl_tags := toml.get_list_panic(sl, "tags")

    if show_pure {
        ms := time.duration_milliseconds(time.diff(t0, t1))
        fmt.eprintf("pure_ms=%.3f\n", ms)
    }
    fmt.printf(
        "ok count=%d title=%s ver=%d s0=%s:%d:%d:%s s24999=%s:%d:%d:%s s49999=%s:%d:%d:%s:%s\n",
        count,
        title,
        ver,
        toml.get_string_panic(s0, "name"),
        toml.get_i64_panic(s0, "port"),
        1 if toml.get_bool_panic(s0, "tls") else 0,
        s0_tags[0].(string),
        toml.get_string_panic(sm, "name"),
        toml.get_i64_panic(sm, "port"),
        toml.get_i64_panic(sm, "workers"),
        sm_tags[1].(string),
        toml.get_string_panic(sl, "name"),
        toml.get_i64_panic(sl, "port"),
        1 if toml.get_bool_panic(sl, "tls") else 0,
        toml.get_string_panic(sl, "region"),
        sl_tags[1].(string),
    )
}
