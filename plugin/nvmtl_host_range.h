/*
 * NoCopy fallback synchronization for macOS. Inspired by NullMoth PR #665.
 * SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
 */
#pragma once
#include <mach/mach.h>
#include <mach/mach_vm.h>
#include <stdint.h>
#include <stddef.h>
#include <string.h>

/* Inspired by BlueMonkey262 98129e8. Only keep an alias for a complete RW
 * range that could not be imported. A fixed VM mapping at a reused client
 * address must never receive a stale writeback. Keep checking the client's
 * current protections, even with an alias. Read-only or mixed mappings can
 * later acquire write permission and keep the original checked path.
 * Never use the alias for public contents or for deallocator arguments. */
static inline void *nvmtl_host_keep(void *ptr, size_t len)
{
    const uintptr_t start = (uintptr_t)ptr;
    if (!start || !len || len > UINTPTR_MAX - start ||
        start + len > UINTPTR_MAX - vm_page_mask) return NULL;
    const mach_vm_address_t lo = mach_vm_trunc_page(start);
    const mach_vm_size_t n = mach_vm_round_page(start + len) - lo;
    mach_vm_address_t base = 0;
    vm_prot_t current = 0, maximum = 0;
    if (mach_vm_remap(mach_task_self(), &base, n, 0, VM_FLAGS_ANYWHERE,
                      mach_task_self(), lo, FALSE, &current, &maximum, VM_INHERIT_NONE) != KERN_SUCCESS)
        return NULL;
    const vm_prot_t rw = VM_PROT_READ | VM_PROT_WRITE;
    if ((current & rw) != rw) {
        mach_vm_deallocate(mach_task_self(), base, n);
        return NULL;
    }
    return (void *)(uintptr_t)(base + (start - lo));
}
static inline void nvmtl_host_drop(void *alias, size_t len)
{
    if (!alias) return;
    mach_vm_address_t lo = mach_vm_trunc_page((uintptr_t)alias);
    mach_vm_deallocate(mach_task_self(), lo, mach_vm_round_page((uintptr_t)alias + len) - lo);
}

/* The caller is responsible for the mapping's lifetime throughout use.
 * Do not cache page permissions between submissions: a client may change
 * permissions, or update a read-only mapping through a second mapping.
 * A hole, unreadable page or indeterminate protection ends the known prefix.
 * Skip each read-only part of that prefix, preserving later writable spans. */
static inline size_t nvmtl_host_publish(void *ptr, const void *source, size_t len, void *alias)
{
    const uintptr_t base = (uintptr_t)ptr;
    if (!ptr || len > UINTPTR_MAX - base) return 0;
    size_t off = 0, written = 0;
    while (off < len) {
        const mach_vm_address_t pos = base + off;
        mach_vm_address_t ra = pos;
        mach_vm_size_t rs = 0;
        mach_port_t obj = MACH_PORT_NULL;
        vm_region_basic_info_data_64_t info;
        mach_msg_type_number_t count = VM_REGION_BASIC_INFO_COUNT_64;
        kern_return_t kr = mach_vm_region(mach_task_self(), &ra, &rs, VM_REGION_BASIC_INFO_64,
                                           (vm_region_info_t)&info, &count, &obj);
        if (obj != MACH_PORT_NULL) mach_port_deallocate(mach_task_self(), obj);
        if (kr != KERN_SUCCESS || count < VM_REGION_BASIC_INFO_COUNT_64 ||
            ra > pos || rs <= pos - ra || !(info.protection & VM_PROT_READ)) break;
        size_t n = rs - (pos - ra);
        if (n > len - off) n = len - off;
        if (info.protection & VM_PROT_WRITE) {
            if (source) memcpy((uint8_t *)(alias ? alias : ptr) + off, (const uint8_t *)source + off, n);
            written += n;
        } else if (!source) {
            break; /* query-only: one nonwritable region precludes direct import */
        }
        off += n;
    }
    return written;
}

static inline size_t nvmtl_host_writable(void *ptr, const void *source, size_t len)
{
    return nvmtl_host_publish(ptr, source, len, NULL);
}

static inline int nvmtl_host_import_fits(uint64_t required, size_t supplied)
{
    return required && required <= supplied;
}
