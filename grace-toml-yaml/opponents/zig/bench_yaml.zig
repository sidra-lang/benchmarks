const std = @import("std");
const yaml = @import("yaml");

fn valBoolI(v: yaml.Yaml.Value) u8 {
    return switch (v) {
        .boolean => |b| if (b) 1 else 0,
        .string => |s| if (std.mem.eql(u8, s, "true")) 1 else 0,
        else => 0,
    };
}

pub fn main() !void {
    const alloc = std.heap.c_allocator;
    const args = try std.process.argsAlloc(alloc);
    defer std.process.argsFree(alloc, args);
    if (args.len < 2) {
        std.debug.print("usage: zig_yaml <path> [--pure]\n", .{});
        std.process.exit(2);
    }
    const show_pure = args.len >= 3 and std.mem.eql(u8, args[2], "--pure");

    const raw = try std.fs.cwd().readFileAlloc(alloc, args[1], 1024 * 1024 * 1024);
    defer alloc.free(raw);

    var doc = yaml.Yaml{ .source = raw };
    var timer = try std.time.Timer.start();
    try doc.load(alloc);
    const pure_ns = timer.read();
    defer doc.deinit(alloc);

    const root = doc.docs.items[0].map;
    const title = root.get("title").?.string;
    const ver = root.get("version").?.int;
    const svcs = root.get("services").?.list;
    const count = svcs.len;

    const s0 = svcs[0].map;
    const sm = svcs[24999].map;
    const sl = svcs[49999].map;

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
            s0.get("port").?.int,
            valBoolI(s0.get("tls").?),
            s0.get("tags").?.list[0].string,
            sm.get("name").?.string,
            sm.get("port").?.int,
            sm.get("workers").?.int,
            sm.get("tags").?.list[1].string,
            sl.get("name").?.string,
            sl.get("port").?.int,
            valBoolI(sl.get("tls").?),
            sl.get("region").?.string,
            sl.get("tags").?.list[1].string,
        },
    );
}
