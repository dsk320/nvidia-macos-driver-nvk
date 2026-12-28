/* SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0 */
#ifndef NVMTL_MIP_BOX_H
#define NVMTL_MIP_BOX_H
#include <stddef.h>
#include <stdint.h>
#if defined(__SSE2__)
#include <emmintrin.h>

// Sum adjacent pixels without mixing channels. Return eight 16-bit sums.
static inline __m128i nvmtl_mip_pair8(const uint8_t *p, unsigned bpp)
{
    __m128i a = _mm_loadu_si128((const __m128i_u *)p);
    if (bpp == 1)
        return _mm_add_epi16(_mm_and_si128(a, _mm_set1_epi16(255)), _mm_srli_epi16(a, 8));
    if (bpp == 2) {
        a = _mm_shufflelo_epi16(a, _MM_SHUFFLE(3, 1, 2, 0));
        a = _mm_shufflehi_epi16(a, _MM_SHUFFLE(3, 1, 2, 0));
    }
    a = _mm_shuffle_epi32(a, _MM_SHUFFLE(3, 1, 2, 0));
    const __m128i z = _mm_setzero_si128();
    return _mm_add_epi16(_mm_unpacklo_epi8(a, z), _mm_unpackhi_epi8(a, z));
}
#endif

// Same byte-domain filter for linear and sRGB UNORM as before. Odd edges
// are dropped except for a unit axis, whose single sample is duplicated.
// Caller checks width, height (1..2048), source pitch and bpp (1, 2 or 4).
static inline void nvmtl_mip_box8(const uint8_t *src, size_t pitch, uint8_t *dst,
                                  uint32_t w, uint32_t h, unsigned bpp)
{
    const uint32_t dw = w > 1 ? w / 2 : 1, dh = h > 1 ? h / 2 : 1;
    const size_t step = w > 1 ? bpp : 0;
    for (uint32_t y = 0; y < dh; ++y) {
        const uint8_t *a = src + (size_t)(2 * y) * pitch;
        const uint8_t *b = h > 1 ? a + pitch : a;
        uint8_t *d = dst + (size_t)y * dw * bpp;
        uint32_t x = 0;
#if defined(__SSE2__)
        const uint32_t block = 8 / bpp;
        for (; x + block <= dw; x += block) {
            const size_t off = (size_t)x * bpp * 2;
            const __m128i sum = _mm_add_epi16(nvmtl_mip_pair8(a + off, bpp), nvmtl_mip_pair8(b + off, bpp));
            // Max numerator is 4*255+2. Round exactly once, even at ties.
            const __m128i avg = _mm_srli_epi16(_mm_add_epi16(sum, _mm_set1_epi16(2)), 2);
            _mm_storel_epi64((__m128i_u *)(d + x * bpp), _mm_packus_epi16(avg, avg));
        }
#endif
        for (; x < dw; ++x) for (unsigned c = 0; c < bpp; ++c) {
            size_t k = (size_t)x * bpp * 2 + c;
            d[x * bpp + c] = (uint8_t)((a[k] + a[k + step] + b[k] + b[k + step] + 2) / 4);
        }
    }
}
#endif
