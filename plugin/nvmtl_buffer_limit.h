#pragma once
#include <stdint.h>

static inline uint64_t nvmtl_buffer_cap(uint64_t storage, uint64_t buffer, uint64_t allocation, uint64_t guard)
{
    uint64_t cap = storage;
    if (buffer && (!cap || buffer < cap)) cap = buffer;
    if (allocation) {
        if (guard >= allocation) return 0;
        uint64_t usable = allocation - guard;
        if (!cap || usable < cap) cap = usable;
    }
    return cap & ~UINT64_C(0x3fff);
}

static inline uint64_t nvmtl_buffer_limit(uint64_t cap, uint64_t working_set)
{
    uint64_t budget = (working_set / 4 * 3) & ~UINT64_C(0x3fff);
    return working_set && budget < cap ? budget : cap;
}
