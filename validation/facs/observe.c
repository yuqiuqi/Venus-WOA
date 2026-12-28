#include <stdint.h>
#include <stddef.h>

static uint32_t word(const uint8_t *p)
{
    return (uint32_t)p[0] | (uint32_t)p[1] << 8 |
           (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24;
}

/* Stable detached spans of fn, rn and cn readable bytes. Address is an
 * observation only. Never follow it. Return zero outside this profile.
 * Bits 32-33: 1 unchanged, 2 projected byte change, 3 indistinguishable.
 * Bit 34 excludes the ordinary RAW allocation by address only.
 * Low word is the observed hardware signature, never a validity flag. */
uint64_t venus_facs_observe(const uint8_t *f, size_t fn, uint64_t address,
                            const uint8_t *raw, size_t rn,
                            const uint8_t *copy, size_t cn)
{
    if (!f || !raw || !copy || fn != 276 || rn != 64 || cn != 64)
        return 0;
    if (word(f) != 0x50434146u || word(f + 4) != fn || f[8] != 5 ||
        !(word(f + 112) & (1u << 20)) || !address || (address & 63))
        return 0;
    unsigned total = 0;
    for (size_t i = 0; i < fn; ++i)
        total += f[i];
    if ((uint8_t)total)
        return 0;

    uint32_t legacy = word(f + 36);
    uint64_t extended = word(f + 132) | (uint64_t)word(f + 136) << 32;
    if (address <= UINT32_MAX) {
        if (legacy != address || extended)
            return 0;
    } else if (legacy || address != extended) {
        return 0;
    }

    if (word(raw) != 0x53434146u || word(raw + 4) != rn)
        return 0;
    unsigned sum = 0;
    for (size_t i = 0; i < rn; ++i) {
        if (i != 9) {
            if (raw[i] != copy[i])
                return 0;
            sum += raw[i];
        }
    }
    unsigned kind = copy[9] == raw[9] ? 1u : 0u;
    if (copy[9] == (uint8_t)(0u - sum))
        kind |= 2u;
    if (kind && (address > UINT32_MAX || (address & 4095)))
        kind |= 4u;
    return kind ? ((uint64_t)kind << 32) | word(copy + 8) : 0;
}
