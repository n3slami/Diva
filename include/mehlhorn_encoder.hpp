/*
 * Order-preserving entropy encoder for variable-length keys, based on
 * Mehlhorn's weighted bisection.
 *
 * Copyright (c) 2025 Navid Eslami
 *
 * SPDX-License-Identifier: MIT
 *
 * Permission is hereby granted, free of charge, to any person obtaining a copy
 * of this software and associated documentation files (the "Software"), to deal
 * in the Software without restriction, including without limitation the rights
 * to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
 * copies of the Software, and to permit persons to whom the Software is
 * furnished to do so, subject to the following conditions:
 *
 * The above copyright notice and this permission notice shall be included in all
 * copies or substantial portions of the Software.
 *
 * THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
 * IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
 * FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
 * AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
 * LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
 * OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
 * SOFTWARE.
 */
#pragma once

#include <cstddef>
#include <cstdint>
#include <string>
#include <string_view>
#include <vector>

namespace diva {

/**
 * An order-preserving entropy encoder for byte strings.
 *
 * Every byte of a key is replaced by a variable-length bit code chosen
 * according to the frequency with which that byte follows the `Order`
 * preceding bytes (its context) in a training set. The codes of a context are
 * built with Mehlhorn's weighted bisection: the alphabet is split at the point
 * that balances the total frequency of the two halves, which assigns the bit 0
 * to the lower half and the bit 1 to the upper half, and recursion continues
 * on both halves. The resulting codes are prefix-free and preserve the
 * lexicographic order of the keys, so range queries over encoded keys answer
 * the same ranges over the original keys. Symbols that never occur in a given
 * context receive an empty code.
 *
 * Usage:
 *     diva::MehlhornEncoder<2> encoder;
 *     encoder.train(keys.begin(), keys.end());  // Any range of std::string / std::string_view
 *     std::vector<uint8_t> encoded = encoder.encode(key);
 *
 * The code tables take `256^(Order + 1)` entries of five bytes each, i.e.,
 * 80 MiB for the default second-order encoder.
 */
template <uint32_t Order = 2>
class MehlhornEncoder {
    static_assert(Order < 7, "The context index must fit in 64 bits");

public:
    static constexpr uint32_t order = Order;
    static constexpr uint64_t byte_range = 256;
    static constexpr uint64_t num_contexts = 1ULL << (8 * Order);
    static constexpr uint64_t table_size = num_contexts * byte_range;

    MehlhornEncoder() = default;

    /**
     * Discards all collected frequencies and code tables.
     */
    void reset() {
        freq_.clear();
        code_.clear();
        code_len_.clear();
    }

    /**
     * Adds the byte frequencies of `key` to the training statistics. The
     * context at the beginning of every key consists of zero bytes.
     */
    void observe(const uint8_t *key, size_t len) {
        if (freq_.empty())
            freq_.assign(table_size, 0);
        uint64_t ind = 0;
        for (size_t i = 0; i < len; i++) {
            ind = next_index(ind, key[i]);
            freq_[ind]++;
        }
    }

    void observe(std::string_view key) {
        observe(reinterpret_cast<const uint8_t *>(key.data()), key.size());
    }

    /**
     * Builds the code tables from the frequencies collected so far.
     */
    void build() {
        if (freq_.empty())
            freq_.assign(table_size, 0);
        code_.assign(table_size, 0);
        code_len_.assign(table_size, 0);
        for (uint64_t context = 0; context < num_contexts; context++) {
            const uint64_t offset = context * byte_range;
            bisect(freq_.data() + offset, code_.data() + offset, code_len_.data() + offset, 0, byte_range);
        }
    }

    /**
     * Resets the encoder and trains it on the keys in `[begin, end)`, which
     * may hold any type convertible to `std::string_view`.
     */
    template <typename Iterator>
    void train(Iterator begin, Iterator end) {
        reset();
        for (Iterator it = begin; it != end; ++it)
            observe(std::string_view(*it));
        build();
    }

    void train(const std::vector<std::string>& keys) {
        train(keys.begin(), keys.end());
    }

    bool trained() const {
        return !code_.empty();
    }

    /**
     * Appends the encoding of `key` to `out` and returns the number of bytes
     * appended. The last byte is padded with zero bits. The encoder must have
     * been trained.
     */
    size_t encode(const uint8_t *key, size_t len, std::vector<uint8_t>& out) const {
        const size_t start = out.size();
        uint64_t ind = 0, buf = 0;
        uint32_t buf_filled_bits = 0;
        for (size_t i = 0; i < len; i++) {
            ind = next_index(ind, key[i]);
            const uint64_t code_frag = code_[ind];
            const uint32_t code_frag_len = code_len_[ind];
            if (code_frag_len == 0)
                continue;
            buf |= code_frag << (64 - buf_filled_bits - code_frag_len);
            buf_filled_bits += code_frag_len;
            while (buf_filled_bits >= 8) {
                out.push_back(static_cast<uint8_t>(buf >> 56));
                buf <<= 8;
                buf_filled_bits -= 8;
            }
        }
        if (buf_filled_bits > 0)
            out.push_back(static_cast<uint8_t>(buf >> 56));
        return out.size() - start;
    }

    size_t encode(std::string_view key, std::vector<uint8_t>& out) const {
        return encode(reinterpret_cast<const uint8_t *>(key.data()), key.size(), out);
    }

    std::vector<uint8_t> encode(std::string_view key) const {
        std::vector<uint8_t> out;
        encode(key, out);
        return out;
    }

    /**
     * The code assigned to `symbol` when it follows the `Order` bytes in
     * `context` (oldest first), as a pair of code bits and code length.
     */
    std::pair<uint32_t, uint8_t> code(const uint8_t *context, uint8_t symbol) const {
        uint64_t ind = 0;
        for (uint32_t i = 0; i < Order; i++)
            ind = next_index(ind, context[i]);
        ind = next_index(ind, symbol);
        return {code_[ind], code_len_[ind]};
    }

private:
    // The table index of a symbol is `sum_{k=0}^{Order} 256^k * (k-th most recent byte)`.
    static constexpr uint64_t next_index(uint64_t ind, uint8_t symbol) {
        return ((ind << 8) & (table_size - 1)) | symbol;
    }

    // Mehlhorn's weighted bisection of the symbols in `[l, r)` of one context.
    static void bisect(const uint32_t *freq, uint32_t *code, uint8_t *code_len, uint32_t l, uint32_t r) {
        uint32_t non_zero = 0, total_freq = 0;
        for (uint32_t i = l; i < r; i++) {
            non_zero += freq[i] > 0;
            total_freq += freq[i];
        }
        if (non_zero <= 1)
            return;
        uint32_t running_sum = 0, running_non_zero = 0, mid;
        for (mid = l; mid < r; mid++) {
            running_sum += freq[mid];
            running_non_zero += freq[mid] > 0;
            if (running_sum > total_freq / 2) {
                mid += running_non_zero == 1;
                break;
            }
        }
        for (uint32_t i = l; i < r; i++) {
            if (freq[i] > 0) {
                code[i] = (code[i] << 1) | static_cast<uint32_t>(i >= mid);
                code_len[i]++;
            }
        }
        bisect(freq, code, code_len, l, mid);
        bisect(freq, code, code_len, mid, r);
    }

    std::vector<uint32_t> freq_;
    std::vector<uint32_t> code_;
    std::vector<uint8_t> code_len_;
};

} // namespace diva
