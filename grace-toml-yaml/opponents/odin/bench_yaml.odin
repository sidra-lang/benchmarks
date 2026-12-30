package main

import "core:c"
import "core:fmt"
import "core:os"
import "core:strconv"
import "core:strings"
import "core:time"

// Direct libyaml bindings (matching odin-yaml's libyaml DOM loader)
foreign import libyaml "system:yaml"

Yaml_Mark :: struct {
    index:  c.size_t,
    line:   c.size_t,
    column: c.size_t,
}

Yaml_Node_Type :: enum c.int {
    NO_NODE       = 0,
    SCALAR_NODE   = 1,
    SEQUENCE_NODE = 2,
    MAPPING_NODE  = 3,
}

Yaml_Node_Pair :: struct {
    key:   c.int,
    value: c.int,
}

Yaml_Scalar_Data :: struct {
    value:  [^]u8,
    length: c.size_t,
    style:  c.int,
}

Yaml_Sequence_Data :: struct {
    items: struct {
        start: [^]c.int,
        end:   [^]c.int,
        top:   [^]c.int,
    },
    style: c.int,
}

Yaml_Mapping_Data :: struct {
    pairs: struct {
        start: [^]Yaml_Node_Pair,
        end:   [^]Yaml_Node_Pair,
        top:   [^]Yaml_Node_Pair,
    },
    style: c.int,
}

Yaml_Node_Data :: struct #raw_union {
    scalar:   Yaml_Scalar_Data,
    sequence: Yaml_Sequence_Data,
    mapping:  Yaml_Mapping_Data,
}

Yaml_Node :: struct {
    type:       Yaml_Node_Type,
    tag:        [^]u8,
    data:       Yaml_Node_Data,
    start_mark: Yaml_Mark,
    end_mark:   Yaml_Mark,
}

// Generous opaque buffers for yaml_parser_t (~480B) and yaml_document_t (~104B)
Yaml_Parser_Buf :: struct {
    _pad: [1024]u8,
}

Yaml_Document_Buf :: struct {
    _pad: [256]u8,
}

@(default_calling_convention = "c")
foreign libyaml {
    yaml_parser_initialize :: proc(parser: ^Yaml_Parser_Buf) -> c.int ---
    yaml_parser_delete :: proc(parser: ^Yaml_Parser_Buf) ---
    yaml_parser_set_input_string :: proc(parser: ^Yaml_Parser_Buf, input: [^]u8, size: c.size_t) ---
    yaml_parser_load :: proc(parser: ^Yaml_Parser_Buf, document: ^Yaml_Document_Buf) -> c.int ---
    yaml_document_delete :: proc(document: ^Yaml_Document_Buf) ---
    yaml_document_get_root_node :: proc(document: ^Yaml_Document_Buf) -> ^Yaml_Node ---
    yaml_document_get_node :: proc(document: ^Yaml_Document_Buf, index: c.int) -> ^Yaml_Node ---
}

node_str :: proc(n: ^Yaml_Node) -> string {
    if n == nil || n.type != .SCALAR_NODE do return ""
    return string(n.data.scalar.value[:n.data.scalar.length])
}

node_i64 :: proc(n: ^Yaml_Node) -> i64 {
    v, _ := strconv.parse_i64(node_str(n))
    return v
}

node_bool_i :: proc(n: ^Yaml_Node) -> int {
    return 1 if node_str(n) == "true" else 0
}

map_get :: proc(doc: ^Yaml_Document_Buf, m: ^Yaml_Node, key: string) -> ^Yaml_Node {
    if m == nil || m.type != .MAPPING_NODE do return nil
    start := m.data.mapping.pairs.start
    top := m.data.mapping.pairs.top
    cnt := int(uintptr(top) - uintptr(start)) / size_of(Yaml_Node_Pair)
    for i := 0; i < cnt; i += 1 {
        k := yaml_document_get_node(doc, start[i].key)
        if node_str(k) == key {
            return yaml_document_get_node(doc, start[i].value)
        }
    }
    return nil
}

seq_len :: proc(s: ^Yaml_Node) -> int {
    if s == nil || s.type != .SEQUENCE_NODE do return 0
    return int(uintptr(s.data.sequence.items.top) - uintptr(s.data.sequence.items.start)) / size_of(c.int)
}

seq_at :: proc(doc: ^Yaml_Document_Buf, s: ^Yaml_Node, idx: int) -> ^Yaml_Node {
    return yaml_document_get_node(doc, s.data.sequence.items.start[idx])
}

main :: proc() {
    if len(os.args) < 2 {
        fmt.eprintln("usage: odin_yaml <path> [--pure]")
        os.exit(2)
    }
    path := os.args[1]
    show_pure := len(os.args) >= 3 && os.args[2] == "--pure"

    data, os_err := os.read_entire_file_from_path(path, context.allocator)
    if os_err != nil {
        fmt.eprintln("failed to read file")
        os.exit(1)
    }

    parser: Yaml_Parser_Buf
    doc: Yaml_Document_Buf
    if yaml_parser_initialize(&parser) == 0 {
        fmt.eprintln("yaml init failed")
        os.exit(1)
    }
    yaml_parser_set_input_string(&parser, raw_data(data), c.size_t(len(data)))

    t0 := time.now()
    ok := yaml_parser_load(&parser, &doc)
    t1 := time.now()
    if ok == 0 {
        fmt.eprintln("yaml parse failed")
        os.exit(1)
    }

    root := yaml_document_get_root_node(&doc)
    title := node_str(map_get(&doc, root, "title"))
    ver := node_i64(map_get(&doc, root, "version"))
    svcs := map_get(&doc, root, "services")
    count := seq_len(svcs)

    s0 := seq_at(&doc, svcs, 0)
    sm := seq_at(&doc, svcs, 24999)
    sl := seq_at(&doc, svcs, 49999)

    if show_pure {
        ms := time.duration_milliseconds(time.diff(t0, t1))
        fmt.eprintf("pure_ms=%.3f\n", ms)
    }
    fmt.printf(
        "ok count=%d title=%s ver=%d s0=%s:%d:%d:%s s24999=%s:%d:%d:%s s49999=%s:%d:%d:%s:%s\n",
        count,
        title,
        ver,
        node_str(map_get(&doc, s0, "name")),
        node_i64(map_get(&doc, s0, "port")),
        node_bool_i(map_get(&doc, s0, "tls")),
        node_str(seq_at(&doc, map_get(&doc, s0, "tags"), 0)),
        node_str(map_get(&doc, sm, "name")),
        node_i64(map_get(&doc, sm, "port")),
        node_i64(map_get(&doc, sm, "workers")),
        node_str(seq_at(&doc, map_get(&doc, sm, "tags"), 1)),
        node_str(map_get(&doc, sl, "name")),
        node_i64(map_get(&doc, sl, "port")),
        node_bool_i(map_get(&doc, sl, "tls")),
        node_str(map_get(&doc, sl, "region")),
        node_str(seq_at(&doc, map_get(&doc, sl, "tags"), 1)),
    )
    yaml_document_delete(&doc)
    yaml_parser_delete(&parser)
}
