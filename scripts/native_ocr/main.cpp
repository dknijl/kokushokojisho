#include "reader.h"
#include "bundle.h"
#include <CommonCrypto/CommonDigest.h>
#include <json-c/json.h>
#include <chrono>
#include <filesystem>
#include <fstream>
#include <future>
#include <iostream>
#include <numeric>

namespace fs = std::filesystem;
using Clock = std::chrono::steady_clock;
using Json = json_object*;
using Document = std::unique_ptr<json_object, decltype(&json_object_put)>;
const fs::path root = ".runtime/ocr-native";

string read_file(const fs::path& path) {
    std::ifstream file(path, std::ios::binary | std::ios::ate);
    if (!file || file.tellg() <= 0 || file.tellg() > (1 << 29))
        throw std::runtime_error("Missing or invalid file: " + path.string());
    string data(file.tellg(), 0);
    file.seekg(0);
    if (!file.read(data.data(), data.size())) throw std::runtime_error("Short read: " + path.string());
    return data;
}

void verify(const string& bytes, const string& expected, const fs::path& path) {
    uint8_t sha[CC_SHA256_DIGEST_LENGTH];
    CC_SHA256(bytes.data(), bytes.size(), sha);
    const char* hex = "0123456789abcdef";
    string actual;
    for (auto b : sha) {
        actual += hex[b >> 4];
        actual += hex[b & 15];
    }
    if (actual != expected) throw std::runtime_error("Fingerprint mismatch: " + path.string());
}

Json field(Json obj, const string& key) {
    Json value;
    if (!json_object_object_get_ex(obj, key.c_str(), &value))
        throw std::runtime_error("Missing bundle entry: " + key);
    return value;
}
Json at(Json obj, int index) {
    Json value = json_object_array_get_idx(obj, index);
    if (!value) throw std::runtime_error("Invalid array in OCR bundle");
    return value;
}
string str(Json obj, const string& key) { return json_object_get_string(field(obj, key)); }
int number(Json obj, int index) { return json_object_get_int(at(obj, index)); }

Document load(const fs::path& path, const string& sha) {
    auto data = read_file(path);
    verify(data, sha, path);
    Document doc(json_tokener_parse(data.c_str()), json_object_put);
    if (!doc) throw std::runtime_error("Invalid bundle JSON");
    return doc;
}

string model_file(Json entry) {
    auto path = root / str(entry, "name");
    verify(read_file(path), str(entry, "sha"), path);
    return path.string();
}

Reader load_reader(Json spec, bool adapt) {
    if (!mx::metal::is_available() || mx::default_device() != mx::Device::gpu)
        throw std::runtime_error("Metal GPU unavailable");
    mx::set_cache_limit(384 << 20);
    mx::set_memory_limit(1536 << 20);
    Reader reader;
    auto token = [&](int i) { return string(json_object_get_string(at(field(spec,"charset"),i))); };
    if (token(1) != " " || token(208) != "、" || token(209) != "。")
        throw std::runtime_error("Unexpected punctuation in recognition vocabulary");
    for (int length : {30,50,100}) {
        auto model = field(field(spec, "models"), std::to_string(length));
        reader.models.try_emplace(length, model_file(model), json_object_get_int(field(model, "width")));
    }
    if (adapt) {
        reader.domain = mx::load_safetensors(model_file(field(spec, "domain"))).first;
        reader.keep_offset = json_object_get_double(field(spec, "keep_offset"));
        for (int i = 0; i < 256; ++i) reader.actions.push_back(number(field(spec, "actions"), i));
        for (int i = 0; i < 7142; ++i) {
            std::array<int,5> row;
            for (int k = 0; k < 5; ++k) row[k] = number(at(field(spec, "classes"), i), k);
            reader.classes.push_back(row);
        }
    }
    return reader;
}

string decode(Json charset, const vector<int>& ids) {
    string text;
    for (int token : ids) text += json_object_get_string(at(charset, token));
    for (string mark : {"、", "。"}) {
        for (auto pattern : {" " + mark, mark + " "}) {
            size_t pos = 0;
            while ((pos = text.find(pattern, pos)) != string::npos) {
                text.replace(pos, pattern.size(), mark);
                pos += mark.size();
            }
        }
    }
    return text;
}

// The export contains exactly the Unicode letters, numbers and 〓 occurring
// in the provider text or recognition vocabulary. Compare code points, never bytes.
vector<string> letters(const string& text, const string& alphabet) {
    vector<string> out;
    for (size_t i = 0; i < text.size();) {
        size_t next = i+1;
        while (next < text.size() && (text[next] & 0xc0) == 0x80) ++next;
        auto c = text.substr(i, next-i);
        if (alphabet.find(c) != string::npos) out.push_back(c);
        i = next;
    }
    return out;
}

int distance(const vector<string>& a, const vector<string>& b) {
    vector<int> row(b.size()+1);
    std::iota(row.begin(), row.end(), 0);
    for (auto& c : a) {
        int last = row[0]++;
        for (size_t j = 1; j <= b.size(); ++j) {
            int old = row[j];
            row[j] = std::min({last + (c != b[j-1]), row[j-1]+1, old+1});
            last = old;
        }
    }
    return row.back();
}

void report(Json page, const string& alphabet, bool adapt, int tier) {
    static const char* labels[] = {"agree","marks","text","major","gap","blank","missing"};
    std::array<vector<Json>,7> groups;
    Json rows = field(page, "lines");
    for (size_t i = 0; i < json_object_array_length(rows); ++i) {
        Json row = at(rows,i);
        if (tier >= 0 && tier != json_object_get_int(field(row,"tier"))) continue;
        string a = str(row, "original"), b = str(row, adapt ? "unadapted" : "ndlocr");
        auto x = letters(a, alphabet), y = letters(b, alphabet);
        auto gap = [](const string& s) {
            return s.find("〓") != string::npos || s.find("�") != string::npos;
        };
        int level = checked(lispect_call_review_line, 0, 1, gap(a) || gap(b),
                            x.size(), y.size(), distance(x,y), a != b);
        groups.at(level).push_back(row);
    }
    std::cout << "page=" << str(page, "page");
    for (int i = 6; i >= 0; --i) std::cout << ' ' << labels[i] << '=' << groups[i].size();
    std::cout << '\n';
    for (int i = 6; i > 0; --i)
        for (auto row : groups[i]) {
            std::cout << labels[i] << " tier=" << str(row,"tier") << " [" << str(row,"start")
                      << "] boxes=" << str(row,"ocr_boxes") << " xyxy=" << str(row,"xyxy")
                      << " NDL=" << str(row,"original") << " OCR=" << str(row,adapt?"unadapted":"ndlocr");
            if (adapt) std::cout << " adapted=" << str(row,"ndlocr");
            std::cout << '\n';
        }
}

void tiers(Json page, Json pin, bool adapt, int selected) {
    Json rows = field(page, "lines"), headings = field(pin, "headings");
    for (int tier = 0; tier < int(json_object_array_length(headings)); ++tier) {
        if (selected >= 0 && selected != tier) continue;
        std::cout << json_object_get_string(at(headings,tier)) << '\n';
        string changes;
        for (size_t i = 0; i < json_object_array_length(rows); ++i) {
            auto row = at(rows,i);
            if (tier != json_object_get_int(field(row,"tier"))) continue;
            auto prefix = "[" + str(row,"start") + "]";
            auto original = str(row,"original");
            auto reading = str(row,adapt ? "unadapted" : "ndlocr");
            std::cout << prefix << original;
            if (reading != original) changes += " " + prefix + reading;
        }
        std::cout << "\nNDLOCR-Lite Metal (differences only) " << changes.substr(!changes.empty()) << '\n';
    }
}

// Return true to discard the current snapshot and run inference again.
bool session(Json page, Json pin, const string& alphabet, bool adapt) {
    std::cerr << "Enter all, a tier number, check [tier], reload or quit\n";
    string cmd;
    while (std::getline(std::cin, cmd)) {
        if (cmd == "quit") return false;
        if (cmd == "reload") return true;
        bool check = cmd == "check" || cmd.starts_with("check ");
        if (check) cmd = cmd == "check" ? "all" : cmd.substr(6);
        int tier = -1;
        if (cmd != "all") {
            if (cmd.size() != 1 || cmd[0] < '0' ||
                cmd[0] - '0' >= int(json_object_array_length(field(pin,"headings")))) {
                std::cerr << "Unknown command or tier\n";
                continue;
            }
            tier = cmd[0] - '0';
        }
        if (check) report(page,alphabet,adapt,tier);
        else tiers(page,pin,adapt,tier);
        std::cout.flush();
    }
    return false;
}

struct Input {
    Document page;
    vector<Box> boxes;
    Scan image;
};

Input input(Json spec, Json pin, const string& n) {
    auto page = load(root / str(pin,"name"), str(pin,"sha"));
    auto rows = field(page.get(),"lines");
    vector<Box> boxes;
    for (size_t i = 0; i < json_object_array_length(rows); ++i) {
        auto b = field(at(rows,i), "input_xywh");
        boxes.push_back({number(b,0), number(b,1), number(b,2), number(b,3)});
    }
    auto path = fs::path(str(spec, "folder")) / (n + ".jpg");
    auto bytes = read_file(path);
    verify(bytes, str(page.get(), "image_sha256"), path);
    return {std::move(page), std::move(boxes), Scan(bytes)};
}

int main(int argc, char** argv) try {
    if (argc < 3) {
        std::cerr << "Usage: kojimaru-ocr genkai|jirin PAGE... [--preview] [--json|--check|--tiers|--session] [--pipeline] [--time]\n";
        return 2;
    }
    string book = argv[1];
    bool preview = false, json = false, check = false, timing = false;
    bool sheet = false, interactive = false, pipeline = false;
    vector<string> pages;
    for (int i = 2; i < argc; ++i) {
        string arg = argv[i];
        if (arg == "--preview") preview = true;
        else if (arg == "--json") json = true;
        else if (arg == "--check") check = true;
        else if (arg == "--tiers") sheet = true;
        else if (arg == "--session") interactive = true;
        else if (arg == "--pipeline") pipeline = true;
        else if (arg == "--time") timing = true;
        else if (!arg.empty() && arg.find_first_not_of("0123456789") == string::npos)
            pages.push_back(arg);
        else throw std::runtime_error("Unknown argument: " + arg);
    }
    if (pages.empty() || json + check + sheet + interactive > 1 ||
        ((preview || sheet || interactive) && book != "genkai") ||
        (interactive && (pages.size() != 1 || pipeline)))
        throw std::runtime_error("Choose one output format. Tiers and preview require Genkai. Sessions require one Genkai page.");
    auto bundle = load(root / "bundle.json", bundle_sha);
    auto spec = field(bundle.get(), book);
    bool adapt = book == "genkai" && !preview;
    vector<Json> pins;
    for (const auto& n : pages)
        pins.push_back(field(field(spec,"pages"), (preview ? "preview-" : "") + n));
    auto reader = load_reader(spec, adapt);
    std::future<Input> next;
    for (size_t index = 0; index < pages.size();) {
        const auto& n = pages[index];
        auto pin = pins[index];
        auto begin = Clock::now();
        auto [page, boxes, image] = next.valid() ? next.get() : input(spec,pin,n);
        // One worker can verify and decompress the next scan. Keep Metal on the main thread.
        if (pipeline && index+1 < pages.size())
            next = std::async(std::launch::async, input, spec, pins[index+1], pages[index+1]);
        auto rows = field(page.get(),"lines");
        auto lines = reader.recognize(image, boxes, book == "genkai", adapt);
        auto charset = field(spec, "charset");
        for (size_t i = 0; i < lines.size(); ++i) {
            auto put = [&](const char* key, const vector<int>& tokens) {
                auto text = decode(charset,tokens);
                json_object_object_add(at(rows,i), key, json_object_new_string(text.c_str()));
            };
            if (adapt) put("unadapted", lines[i].tokens);
            put("ndlocr", adapt ? lines[i].adapted : lines[i].tokens);
        }
        if (timing) {
            std::chrono::duration<double,std::milli> ms = Clock::now() - begin;
            std::cerr << n << ' ' << lines.size() << ' ' << ms.count() << " ms\n";
        }
        if (interactive) {
            if (session(page.get(),pin,str(spec,"scored"),adapt)) continue;
            break;
        }
        ++index;
        if (sheet) {
            tiers(page.get(),pin,adapt,-1);
        } else if (json) {
            Json settings = field(spec, adapt ? "adapted" : "settings");
            json_object_object_foreach(settings, key, value) {
                json_object_object_add(page.get(), key, json_object_get(value));
            }
            std::cout << json_object_to_json_string_ext(page.get(),JSON_C_TO_STRING_PLAIN) << '\n';
        } else if (check) {
            report(page.get(), str(spec,"scored"), adapt, -1);
        } else {
            int tier = 0;
            for (size_t i = 0; i < lines.size(); ++i) {
                auto row = at(rows,i);
                int current = json_object_get_int(field(row,"tier"));
                if (tier != current) std::cout << '\n';
                tier = current;
                std::cout << str(row,"ndlocr");
            }
            std::cout << '\n';
        }
    }
    return 0;
} catch (const std::exception& e) {
    std::cerr << "kojimaru-ocr: " << e.what() << '\n';
    return 1;
}
