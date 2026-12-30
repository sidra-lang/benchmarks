const std = @import("std");
const toml = @import("toml");

pub fn main() !void {
    const alloc = std.heap.c_allocator;
    const args = try std.process.argsAlloc(alloc);
    defer std.process.argsFree(alloc, args);
    if (args.len < 2) {
        std.debug.print("usage: zig_toml <path> [--pure]\n", .{});
        std.process.exit(2);
    }
    const show_pure = args.len >= 3 and std.mem.eql(u8, args[2], "--pure");

    const raw = try std.fs.cwd().readFileAlloc(alloc, args[1], 1024 * 1024 * 1024);
    defer alloc.free(raw);

    var parser = toml.Parser(toml.Table).init(alloc);
    defer parser.deinit();

    var timer = try std.time.Timer.start();
    var parsed = try parser.parseString(raw);
    const pure_ns = timer.read();
    defer parsed.deinit();

    const root = parsed.value;
    const title = root.get("title").?.string;
    const ver = root.get("version").?.integer;
    const svcs = root.get("services").?.array.items;
    const count = svcs.len;

    const s0 = svcs[0].table;
    const sm = svcs[24999].table;
    const sl = svcs[49999].table;

    if (show_pure) {
        const ms = @as(f64, @floatFromInt(pure_ns)) / 1_000_000.0;
        std.debug.print("pure_ms={d:.3}\n", .{ms});
    }
    const stdout = std.io.getStdOut().writer();
    try stdout.print(
        "ok count={d} title={s} ver={d} s0={s}:{d}:{d}:{s} s24999={s}:{d}:{d}:{s} s49999={s}:{d}:{d}:{s}:{s}\n",
        .{
            count,
            title,
            ver,
            s0.get("name").?.string,
            s0.get("port").?.integer,
            @as(u8, if (s0.get("tls").?.boolean) 1 else 0),
            s0.get("tags").?.array.items[0].string,
            sm.get("name").?.string,
            sm.get("port").?.integer,
            sm.get("workers").?.integer,
            sm.get("tags").?.array.items[1].string,
            sl.get("name").?.string,
            sl.get("port").?.integer,
            @as(u8, if (sl.get("tls").?.boolean) 1 else 0),
            sl.get("region").?.string,
            sl.get("tags").?.array.items[1].string,
        },
    );
}
