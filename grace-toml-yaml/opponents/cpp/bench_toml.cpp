#include <chrono>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>
#include "toml.hpp"

int main(int argc, char** argv) {
    if (argc < 2) {
        std::cerr << "usage: cpp_toml <path> [--pure]\n";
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

    auto t0 = std::chrono::steady_clock::now();
    toml::table tbl = toml::parse(raw);
    auto t1 = std::chrono::steady_clock::now();

    auto title = tbl["title"].value_or(std::string_view(""));
    auto ver = tbl["version"].value_or<int64_t>(0);
    auto* arr = tbl["services"].as_array();
    if (!arr) {
        std::cerr << "missing services\n";
        return 1;
    }
    size_t count = arr->size();
    auto& s0 = *(*arr)[0].as_table();
    auto& sm = *(*arr)[24999].as_table();
    auto& sl = *(*arr)[49999].as_table();

    if (show_pure) {
        double ms = std::chrono::duration<double, std::milli>(t1 - t0).count();
        std::cerr << "pure_ms=" << ms << "\n";
    }
    std::cout << "ok count=" << count
              << " title=" << title
              << " ver=" << ver
              << " s0=" << s0["name"].value_or(std::string_view("")) << ":"
              << s0["port"].value_or<int64_t>(0) << ":"
              << (s0["tls"].value_or(false) ? 1 : 0) << ":"
              << (*s0["tags"].as_array())[0].value_or(std::string_view(""))
              << " s24999=" << sm["name"].value_or(std::string_view("")) << ":"
              << sm["port"].value_or<int64_t>(0) << ":"
              << sm["workers"].value_or<int64_t>(0) << ":"
              << (*sm["tags"].as_array())[1].value_or(std::string_view(""))
              << " s49999=" << sl["name"].value_or(std::string_view("")) << ":"
              << sl["port"].value_or<int64_t>(0) << ":"
              << (sl["tls"].value_or(false) ? 1 : 0) << ":"
              << sl["region"].value_or(std::string_view("")) << ":"
              << (*sl["tags"].as_array())[1].value_or(std::string_view(""))
              << "\n";
    return 0;
}
