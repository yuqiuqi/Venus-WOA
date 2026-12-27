/* P08/P09. Decode one field from an isolated copy of three RPMh records.
 * The caller supplies a verified MiCode RPMh profile (1), three independent
 * expected tag words in order, a nonzero timer rate and separate output.
 * No live memory, counters or device accesses. No ongoing interval added. */
#include <stddef.h>
#include <stdint.h>

static uint64_t little(const uint8_t *p, unsigned width)
{
    uint64_t v = 0;
    for (unsigned i=0; i<width; ++i)
        v |= (uint64_t)p[i] << (8*i);
    return v;
}

/* Field 0 is count. Fields 1..3 are whole seconds for last entry, last
 * exit and accumulated duration. On rejection, leave output unchanged. */
int venus_sleep_stat(const uint8_t *p, size_t n, unsigned profile, const uint32_t *tags,
                     uint32_t hz, unsigned row, unsigned field, uint64_t *out)
{
    if (!p || n != 96 || profile != 1 || !tags || !hz || row >= 3 || field >= 4 || !out)
        return 0;
    for (unsigned i=0; i<3; ++i) {
        if (!tags[i] || little(p+32*i,4) != tags[i])
            return 0;
        for (unsigned j=0; j<i; ++j)
            if (tags[i] == tags[j])
                return 0;
    }
    const uint8_t *record = p+32*row;
    *out = field ? little(record+8*field,8) / hz : little(record+4,4);
    return 1;
}
