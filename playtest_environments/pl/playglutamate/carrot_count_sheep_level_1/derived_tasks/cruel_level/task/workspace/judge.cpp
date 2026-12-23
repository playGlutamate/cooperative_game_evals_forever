// The shortest win of a Carrot Count Sheep level, found by trying every position. Exact, never a guess.
//
//   judge level.txt    prints {"moves": 21, "positions": 1234, "solution": "URUR..."} or {"problem": "..."}
//
// Rules as in carrot_count_sheep/engine.py, for one carrot.
#include <algorithm>
#include <array>
#include <cstdint>
#include <cstdio>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

constexpr int MAX_SIDE = 8, MAX_SHEEP = 4, MAX_COUNTDOWN = 9;
constexpr size_t MAX_POSITIONS = 20'000'000;
constexpr int NONE = -1;
constexpr char LETTERS[] = "UDLR";

struct Level {
    int width = 0, height = 0, start = NONE, countdown = 3;
    std::array<std::array<int, 4>, MAX_SIDE * MAX_SIDE> next{};  // the cell each way, or NONE if it is solid
    std::array<bool, MAX_SIDE * MAX_SIDE> pen{};
    std::vector<std::pair<int, int>> sheep;  // cell, number
};

struct Position {
    int carrot = 0, needed = 0, count = 0;
    std::array<int, MAX_SHEEP> cell{}, number{};

    int at(int where) const {
        for (int i = 0; i < count; i++)
            if (cell[i] == where) return i;
        return NONE;
    }
    void remove(int i) {
        count--;
        cell[i] = cell[count];
        number[i] = number[count];
    }
    // 6 bits for the carrot, 4 for the number needed, 12 for each sheep. No sheep is 0, as its number is 0.
    uint64_t pack() const {
        std::array<uint64_t, MAX_SHEEP> all{};
        for (int i = 0; i < count; i++) all[i] = uint64_t(number[i]) << 6 | uint64_t(cell[i]);
        std::sort(all.begin(), all.end());
        uint64_t key = uint64_t(needed) << 6 | uint64_t(carrot);
        for (uint64_t one : all) key = key << 12 | one;
        return key;
    }
    static Position unpack(uint64_t key) {
        Position p;
        for (int i = 0; i < MAX_SHEEP; i++, key >>= 12) {
            if (int number = int(key >> 6 & 63)) {
                p.number[p.count] = number;
                p.cell[p.count++] = int(key & 63);
            }
        }
        p.carrot = int(key & 63);
        p.needed = int(key >> 6 & 15);
        return p;
    }
};

enum class Result { NOTHING, MOVED, WON, LOST };

Result step(const Level& level, Position& p, int way) {
    const int target = level.next[p.carrot][way];
    if (target == NONE) return Result::NOTHING;
    if (p.at(target) != NONE) {
        std::array<int, MAX_SHEEP> line{};
        int length = 0, front = target;
        for (int i; front != NONE && (i = p.at(front)) != NONE; front = level.next[front][way]) line[length++] = i;
        int gone = NONE, shifted = length;
        if (front == NONE) {
            if (length < 2) return Result::NOTHING;
            p.number[line[length - 1]] += p.number[line[length - 2]];
            gone = line[length - 2];
            shifted = length - 2;
        } else if (level.pen[front]) {
            if (p.number[line[length - 1]] != p.needed) return Result::LOST;
            p.needed--;
            gone = line[length - 1];
            shifted = length - 1;
        }
        for (int i = 0; i < shifted; i++) p.cell[line[i]] = level.next[p.cell[line[i]]][way];
        if (gone != NONE) p.remove(gone);
    }
    if (level.pen[target]) return p.needed == 0 ? Result::WON : Result::NOTHING;
    p.carrot = target;
    return Result::MOVED;
}

std::string parse(const std::string& text, Level& level) {
    std::vector<std::string> rows;
    std::istringstream lines(text);
    for (std::string line; std::getline(lines, line);) {
        if (!line.empty() && line.back() == '\r') line.pop_back();
        if (line.empty()) continue;
        if (line[0] == ';') {
            if (line.size() != 13 || line.rfind("; countdown=", 0) != 0 || line[12] < '1' || line[12] > '9')
                return "the only setting is \"; countdown=N\", with N from 1 to 9";
            level.countdown = line[12] - '0';
        } else {
            rows.push_back(line);
        }
    }
    if (rows.empty() || rows.size() > MAX_SIDE || rows[0].size() % 2 || rows[0].size() > 2 * MAX_SIDE)
        return "a level is at most 8 by 8 cells, two characters each";
    level.height = int(rows.size());
    level.width = int(rows[0].size() / 2);
    std::array<bool, MAX_SIDE * MAX_SIDE> solid{};
    for (int y = 0; y < level.height; y++) {
        if (rows[y].size() != rows[0].size()) return "every row needs the same length";
        for (int x = 0; x < level.width; x++) {
            const std::string code = rows[y].substr(2 * x, 2);
            const int cell = y * level.width + x;
            if (code == "##" || code == "~~") {
                solid[cell] = true;
            } else if (code == "P.") {
                level.pen[cell] = true;
            } else if (code == "@.") {
                if (level.start != NONE) return "a level has one carrot";
                level.start = cell;
            } else if (code[0] == 's' && code[1] >= '1' && code[1] <= '9') {
                level.sheep.emplace_back(cell, code[1] - '0');
            } else if (code != "..") {
                return "unknown cell in row " + std::to_string(y + 1) + ", column " + std::to_string(x + 1);
            }
        }
    }
    if (level.start == NONE) return "a level has one carrot";
    if (level.sheep.size() > MAX_SHEEP) return "a level has at most 4 sheep";
    constexpr int DX[] = {0, 0, -1, 1}, DY[] = {-1, 1, 0, 0};
    for (int cell = 0; cell < level.width * level.height; cell++) {
        for (int way = 0; way < 4; way++) {
            const int x = cell % level.width + DX[way], y = cell / level.width + DY[way];
            const bool inside = x >= 0 && x < level.width && y >= 0 && y < level.height;
            level.next[cell][way] = inside && !solid[y * level.width + x] ? y * level.width + x : NONE;
        }
    }
    return "";
}

struct Answer {
    std::string problem, solution;
    size_t positions = 0;
};

class Search {
    std::vector<uint64_t> seen_;
    std::vector<uint32_t> parent_, table_;

    static size_t slot(uint64_t key) { return size_t((key ^ key >> 31) * 0x9E3779B97F4A7C15ull >> 20); }

    void grow() {
        table_.assign(std::max<size_t>(1024, table_.size() * 2), UINT32_MAX);
        for (uint32_t i = 0; i < seen_.size(); i++) place(seen_[i], i);
    }
    bool place(uint64_t key, uint32_t index) {
        const size_t mask = table_.size() - 1;
        for (size_t i = slot(key) & mask;; i = (i + 1) & mask) {
            if (table_[i] == UINT32_MAX) {
                table_[i] = index;
                return true;
            }
            if (index == seen_.size() && seen_[table_[i]] == key) return false;
        }
    }
    void add(const Position& p, uint32_t parent) {
        if ((seen_.size() + 1) * 3 > table_.size() * 2) grow();
        const uint64_t key = p.pack();
        if (!place(key, uint32_t(seen_.size()))) return;
        seen_.push_back(key);
        parent_.push_back(parent);
    }
    std::string path(const Level& level, uint32_t index) const {
        std::string found;
        for (; index != 0; index = parent_[index]) {
            for (int way = 0; way < 4; way++) {
                Position p = Position::unpack(seen_[parent_[index]]);
                if (step(level, p, way) == Result::MOVED && p.pack() == seen_[index]) {
                    found += LETTERS[way];
                    break;
                }
            }
        }
        std::reverse(found.begin(), found.end());
        return found;
    }

  public:
    Search() {  // up front, so the lists never need twice their size while they grow
        seen_.reserve(MAX_POSITIONS + 4);
        parent_.reserve(MAX_POSITIONS + 4);
    }
    Answer run(const Level& level, size_t limit = MAX_POSITIONS) {
        seen_.clear();
        parent_.clear();
        std::fill(table_.begin(), table_.end(), UINT32_MAX);
        Position first;
        first.carrot = level.start;
        first.needed = level.countdown;
        for (auto [cell, number] : level.sheep) {
            first.cell[first.count] = cell;
            first.number[first.count++] = number;
        }
        add(first, 0);
        for (uint32_t i = 0; i < seen_.size(); i++) {
            const Position now = Position::unpack(seen_[i]);
            for (int way = 0; way < 4; way++) {
                Position p = now;
                const Result result = step(level, p, way);
                if (result == Result::WON) return {"", path(level, i) + LETTERS[way], seen_.size()};
                // Every number still needed takes a sheep of its own, so with too few the level is lost.
                if (result == Result::MOVED && p.count >= p.needed) add(p, i);
            }
            if (seen_.size() > limit) return {"too many positions to check", "", seen_.size()};
        }
        return {"the level cannot be won", "", seen_.size()};
    }
};

#ifndef JUDGE_NO_MAIN
int main(int argc, char** argv) {
    if (argc != 2) {
        std::fprintf(stderr, "usage: judge level.txt\n");
        return 2;
    }
    std::ifstream file(argv[1]);
    std::ostringstream text;
    text << file.rdbuf();
    Level level;
    std::string problem = file ? parse(text.str(), level) : "there is no such file";
    if (problem.empty()) {
        const Answer answer = Search().run(level);
        if (answer.problem.empty()) {
            std::printf("{\"moves\": %zu, \"positions\": %zu, \"solution\": \"%s\"}\n", answer.solution.size(),
                        answer.positions, answer.solution.c_str());
            return 0;
        }
        problem = answer.problem;
    }
    for (char& c : problem)
        if (c == '"') c = '\'';
    std::printf("{\"problem\": \"%s\"}\n", problem.c_str());
    return 1;
}
#endif
