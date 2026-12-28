/* Detached MU pre-virtual map projection. No device access. */
#include <stdint.h>
#include <stddef.h>

int venus_runtime_record(const uint8_t *, size_t, uint32_t);

static uint64_t value64(const uint8_t *p)
{
    uint64_t n = 0;
    for (unsigned i = 8; i; --i)
        n = (n << 8) | p[i-1];
    return n;
}

/* Supply a stable input of bytes octets and separate output of 48 octets.
 * Canonical input is sorted in ascending physical order. Zero means absent.
 * Reject the entire observation if even a non-target record is malformed. */
int venus_windows(const uint8_t *map, size_t bytes, size_t stride,
                  uint32_t version, uint8_t *out)
{
    if (!out)
        return 0;
    for (unsigned i = 0; i < 48; ++i)
        out[i] = 0;
    if (!map || stride != 48 || !bytes || bytes > 1024*48 || bytes % 48)
        return 0;

    uint64_t previous = 0;
    for (size_t pos = 0; pos < bytes; pos += 48) {
        const uint8_t *p = map+pos;
        if (venus_runtime_record(p, 48, version) < 0)
            return 0;
        const uint64_t first = value64(p+8) >> 12;
        if (first < previous)
            return 0;
        previous = first + value64(p+24);
    }

    for (size_t pos = 0; pos < bytes; pos += 48) {
        const uint8_t *p = map+pos;
        const uint64_t begin = value64(p+8) >> 12;
        const uint64_t end = begin + value64(p+24);
        const unsigned runtime = p[39] >> 7;
        for (unsigned i = 0; i < 48; ++i) {
            const uint64_t page = i < 32 ? 0x80880u+i : 0x9fff0u+(i-32);
            if (begin <= page && page < end)
                out[i] = (uint8_t)(1 + p[0] + 16*runtime);
        }
    }
    return 1;
}
