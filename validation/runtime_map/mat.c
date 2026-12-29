/* Detached pre-virtual MU map and MAT v2 comparison. No firmware access. */
#include <stdint.h>
#include <stddef.h>

int venus_runtime_record(const uint8_t *, size_t, uint32_t);

static uint32_t word(const uint8_t *p)
{
    return (uint32_t)p[0] | (uint32_t)p[1]<<8 | (uint32_t)p[2]<<16 | (uint32_t)p[3]<<24;
}

static uint64_t wide(const uint8_t *p)
{
    return word(p) | (uint64_t)word(p+4)<<32;
}

/* Both byte spans must be readable. One means only that the specified
 * code/data partition and permission-bit tests match this narrow profile. */
int venus_mat_partition(const uint8_t *map, size_t bytes, uint32_t version, size_t stride,
                        const uint8_t *mat, size_t length)
{
    const uint64_t runtime = UINT64_C(1)<<63, permissions = 0x24000;
    if (!map || !mat || version != 1 || stride != 48 || !bytes ||
        bytes > 4096*48 || bytes % 48 || length < 16 || length > 16+4096*48)
        return 0;
    const uint32_t count = word(mat+4);
    if (word(mat) != 2 || !count || count > 4096 || word(mat+8) != 48 ||
        word(mat+12) > 1 || length != 16+48*count)
        return 0;

    uint64_t end = 0;
    uint32_t used = 0;
    for (size_t i = 0; i < bytes; i += 48) {
        const uint8_t *p = map+i;
        const int flags = venus_runtime_record(p, 48, 1);
        uint64_t page = wide(p+8)>>12;
        if (flags < 0 || page < end)
            return 0;
        end = page+wide(p+24);
        if (word(p) != 5 && word(p) != 6)
            continue;
        if (!(flags & 2))
            return 0;
        while (page < end) {
            if (used == count)
                return 0;
            const uint8_t *q = mat+16+48*used++;
            if (venus_runtime_record(q, 48, 1) < 0 || word(q) != word(p) ||
                (wide(q+8)>>12) != page || wide(q+24) > end-page)
                return 0;
            const uint64_t attr = wide(q+32);
            if ((attr & ~permissions) != runtime || !(attr & permissions))
                return 0;
            page += wide(q+24);
        }
    }
    return used == count;
}
