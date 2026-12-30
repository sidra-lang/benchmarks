#define RYML_SINGLE_HDR_DEFINE_NOW
#include "ryml_all.hpp"
#include <chrono>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <string>

static int64_t read_i64(ryml::ConstNodeRef n) {
    int64_t v = 0;
    n >> v;
    return v;
}

static int read_bool_i(ryml::ConstNodeRef n) {
    bool v = false;
    n >> v;
    return v ? 1 : 0;
}

static std::string_view read_sv(ryml::ConstNodeRef n) {
    auto s = n.val();
    return std::string_view(s.str, s.len);
}

int main(int argc, char** argv) {
    if (argc < 2) {
        std::cerr << "usage: cpp_yaml <path> [--pure]\n";
        return 2;
    }
    bool show_pure = (argc >= 3 && std::string(argv[2]) == "--pure");
    std::ifstream ifs(argv[1], std::ios::binary | std::ios::ate);
    if (!ifs) {
        std::cerr << "cannot open file\n";
        return 1;
    }
    auto sz = ifs.tellg();
    ifs.seekg(0, std::ios::beg);
    std::string raw(static_cast<size_t>(sz), '\0');
    ifs.read(raw.data(), sz);

    // Pre-reserved tree (matching rapidyaml 0.16 pre-reserved benchmark in Grace chart)
    ryml::Tree tree;
    tree.reserve(raw.size() / 12 + 64);

    auto t0 = std::chrono::steady_clock::now();
    ryml::parse_in_place(ryml::to_substr(raw), &tree);
    auto t1 = std::chrono::steady_clock::now();

    ryml::ConstNodeRef root = tree.crootref();
    auto title = read_sv(root["title"]);
    auto ver = read_i64(root["version"]);
    auto svcs = root["services"];
    size_t count = svcs.num_children();
    auto s0 = svcs[0];
    auto sm = svcs[24999];
    auto sl = svcs[49999];

    if (show_pure) {
        double ms = std::chrono::duration<double, std::milli>(t1 - t0).count();
        std::cerr << "pure_ms=" << ms << "\n";
    }
    std::cout << "ok count=" << count
              << " title=" << title
              << " ver=" << ver
              << " s0=" << read_sv(s0["name"]) << ":"
              << read_i64(s0["port"]) << ":"
              << read_bool_i(s0["tls"]) << ":"
              << read_sv(s0["tags"][0])
              << " s24999=" << read_sv(sm["name"]) << ":"
              << read_i64(sm["port"]) << ":"
              << read_i64(sm["workers"]) << ":"
              << read_sv(sm["tags"][1])
              << " s49999=" << read_sv(sl["name"]) << ":"
              << read_i64(sl["port"]) << ":"
              << read_bool_i(sl["tls"]) << ":"
              << read_sv(sl["region"]) << ":"
              << read_sv(sl["tags"][1])
              << "\n";
    return 0;
}
