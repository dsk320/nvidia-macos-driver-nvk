/* SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0 */
#pragma once
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>

/* Return secondary targets whose absence cannot discard a fragment output.
 * The caller supplies the final, linked fragment module (after a successful
 * pipeline build). Accept only ordinary, single-location colour outputs. For
 * example a Location 0 array or dvec4 may also occupy Location 1. Unknown
 * shapes and framebuffer reads keep all of the existing pass checks. */
static inline uint32_t nvmtl_optional_mrt(const void *module, size_t bytes,
                                          uint32_t declared, uint32_t writes)
{
    const uint32_t *w = (const uint32_t *)module;
    const size_t n = bytes / sizeof *w;
    if (!w || (bytes & 3u) || n < 5 || w[0] != 0x07230203u || !w[3] || w[3] > (1u << 20)) return 0;
    const uint32_t bound = w[3];
    enum { SCALAR = 1, VECTOR, OUTPUT_PTR };
    typedef struct { uint8_t kind, location; } id_info;
    id_info *ids = calloc(bound, sizeof *ids);
    if (!ids) return 0;
    uint32_t outputs = 0, optional = 0, fragment = 0;
    for (size_t i = 5; i < n; ) {
        const uint32_t *q = w + i;
        uint32_t op = q[0] & 0xffffu, wc = q[0] >> 16;
        if (!wc || wc > n - i) goto done;
        if (op == 15) { /* OpEntryPoint Fragment */
            if (wc < 4 || q[1] != 4 || fragment) goto done;
            fragment = 1;
        } else if (op == 71) { /* OpDecorate Location */
            if (wc < 3 || q[1] >= bound) goto done;
            if (q[2] == 30) {
                if (wc != 4 || q[3] >= 254 || ids[q[1]].location) goto done;
                ids[q[1]].location = (uint8_t)(q[3] + 1u);
            } else if (q[2] == 43) goto done; /* InputAttachmentIndex */
        } else if (op >= 73 && op <= 75) goto done; /* Decoration groups */
        else if (op == 25) { /* OpTypeImage SubpassData */
            if (wc < 4 || q[3] == 6) goto done;
        } else if (op == 21 || op == 22) { /* OpTypeInt / OpTypeFloat */
            if (wc < 3 || q[1] >= bound) goto done;
            if (q[2] == 16 || q[2] == 32) ids[q[1]].kind = SCALAR;
        } else if (op == 23) { /* OpTypeVector */
            if (wc != 4 || q[1] >= bound || q[2] >= bound) goto done;
            if (ids[q[2]].kind == SCALAR && q[3] >= 2 && q[3] <= 4) ids[q[1]].kind = VECTOR;
        } else if (op == 32) { /* OpTypePointer Output */
            if (wc != 4 || q[1] >= bound || q[3] >= bound) goto done;
            if (q[2] == 3 && (ids[q[3]].kind == SCALAR || ids[q[3]].kind == VECTOR))
                ids[q[1]].kind = OUTPUT_PTR;
        } else if (op == 59) { /* OpVariable */
            if (wc < 4 || q[1] >= bound || q[2] >= bound) goto done;
            if (q[3] == 3) {
                const uint32_t loc = ids[q[2]].location;
                if (ids[q[1]].kind != OUTPUT_PTR || !loc || loc > 8) goto done;
                outputs |= 1u << (loc - 1u);
            }
        }
        i += wc;
    }
    if (fragment && (outputs & declared & writes & 1u))
        optional = declared & ~(outputs & writes) & 0xfeu;
done:
    free(ids);
    return optional;
}
