/*
 * Copyright (c) 2025 Navid Eslami
 *
 * SPDX-License-Identifier: MIT
 */
#define DOCTEST_CONFIG_IMPLEMENT_WITH_MAIN

#include <algorithm>
#include <cstdint>
#include <random>
#include <string>
#include <vector>

#include <doctest/doctest.h>
#include "mehlhorn_encoder.hpp"

namespace {

bool lexicographically_less(const std::vector<uint8_t>& a, const std::vector<uint8_t>& b) {
    return std::lexicographical_compare(a.begin(), a.end(), b.begin(), b.end());
}

std::vector<std::string> random_keys(uint32_t n_keys, uint32_t alphabet_size, uint64_t seed) {
    std::mt19937_64 rng(seed);
    std::vector<std::string> keys;
    while (keys.size() < n_keys) {
        const uint32_t len = 1 + rng() % 24;
        std::string key;
        // Skewed symbol distribution so that the codes have different lengths.
        for (uint32_t i = 0; i < len; i++) {
            uint64_t r = rng() % (alphabet_size * alphabet_size);
            key += static_cast<char>('a' + static_cast<uint32_t>(std::sqrt(r)));
        }
        keys.push_back(key);
    }
    std::sort(keys.begin(), keys.end());
    keys.erase(std::unique(keys.begin(), keys.end()), keys.end());
    return keys;
}

}

TEST_SUITE("mehlhorn_encoder") {
    TEST_CASE("codes are prefix-free and order-preserving within a context") {
        const std::vector<std::string> keys = {"aaab", "abc", "abcd", "acd", "b", "cab", "ccc"};
        diva::MehlhornEncoder<1> encoder;
        encoder.train(keys);
        REQUIRE(encoder.trained());

        // Symbols seen after 'a': 'a', 'b', 'c'. Each must get a non-empty code,
        // the codes must be increasing, and none may be a prefix of another.
        const uint8_t context[1] = {'a'};
        std::vector<std::pair<uint32_t, uint8_t>> codes;
        for (const char symbol : std::string("abc"))
            codes.push_back(encoder.code(context, symbol));
        for (const auto [bits, len] : codes)
            CHECK(len > 0);
        for (uint32_t i = 0; i < codes.size(); i++) {
            for (uint32_t j = i + 1; j < codes.size(); j++) {
                const auto [bits_i, len_i] = codes[i];
                const auto [bits_j, len_j] = codes[j];
                const uint32_t common = std::min(len_i, len_j);
                const uint32_t prefix_i = bits_i >> (len_i - common);
                const uint32_t prefix_j = bits_j >> (len_j - common);
                CHECK(prefix_i < prefix_j);
            }
        }

        // A symbol that never follows 'a' gets an empty code.
        CHECK(encoder.code(context, 'z').second == 0);
    }

    TEST_CASE("a context with a single symbol produces an empty code") {
        const std::vector<std::string> keys = {"xy", "xy", "xy"};
        diva::MehlhornEncoder<1> encoder;
        encoder.train(keys);
        const uint8_t context[1] = {'x'};
        CHECK(encoder.code(context, 'y').second == 0);
        // Only 'x' ever starts a key, so the whole key encodes to nothing.
        CHECK(encoder.encode("xy").empty());
    }

    TEST_CASE("encoding preserves the order of keys") {
        const std::vector<std::string> keys = random_keys(20000, 12, 1);
        diva::MehlhornEncoder<2> encoder;
        encoder.train(keys);

        std::vector<std::vector<uint8_t>> encoded;
        for (const auto& key : keys)
            encoded.push_back(encoder.encode(key));

        uint64_t raw_size = 0, encoded_size = 0;
        for (uint32_t i = 0; i < keys.size(); i++) {
            raw_size += keys[i].size();
            encoded_size += encoded[i].size();
            if (i + 1 < keys.size()) {
                // A key that is a prefix of the next key may share its encoding
                // prefix, in which case the zero-padded encodings only compare
                // as less than or equal.
                CHECK(!lexicographically_less(encoded[i + 1], encoded[i]));
                const bool is_prefix = keys[i + 1].compare(0, keys[i].size(), keys[i]) == 0;
                if (!is_prefix)
                    CHECK(lexicographically_less(encoded[i], encoded[i + 1]));
            }
        }
        CHECK(encoded_size < raw_size);
    }

    TEST_CASE("incremental training matches one-shot training") {
        const std::vector<std::string> keys = random_keys(5000, 8, 2);
        diva::MehlhornEncoder<2> one_shot, incremental;
        one_shot.train(keys);
        for (const auto& key : keys)
            incremental.observe(key);
        incremental.build();
        for (const auto& key : keys)
            CHECK(one_shot.encode(key) == incremental.encode(key));

        // The appending overload returns the number of appended bytes.
        std::vector<uint8_t> buffer = {0xFF};
        const size_t appended = one_shot.encode(keys[0], buffer);
        CHECK(appended == one_shot.encode(keys[0]).size());
        CHECK(buffer.size() == appended + 1);
        CHECK(buffer[0] == 0xFF);
    }

    TEST_CASE("order zero encoder") {
        const std::vector<std::string> keys = random_keys(2000, 6, 3);
        diva::MehlhornEncoder<0> encoder;
        encoder.train(keys);
        for (uint32_t i = 0; i + 1 < keys.size(); i++) {
            const bool is_prefix = keys[i + 1].compare(0, keys[i].size(), keys[i]) == 0;
            if (!is_prefix)
                CHECK(lexicographically_less(encoder.encode(keys[i]), encoder.encode(keys[i + 1])));
        }
    }
}
