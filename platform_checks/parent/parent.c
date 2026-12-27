/* P08. Timing projection only. The caller supplies one normalized leaf,
 * one cluster row and optionally a system row, four uint32_t fields each:
 * minimum, wake, enabled flag, highest eligible parent ordinal.
 * Caller verifies the entry method, hierarchy and nonzero integer parents.
 * No entry address or power operation is accepted or returned. */
#include <stddef.h>
#include <stdint.h>

int64_t venus_idle_us(const uint32_t *p, size_t count, unsigned cluster, unsigned metric)
{
    if (!p || (count != 8 && count != 12) || cluster < 1 || cluster > 2 || metric > 1)
        return -1;
    if (p[2] > 1 || p[3] > 2 || p[6] > 1 || p[7] > 1 ||
        (count == 12 && (p[10] > 1 || p[11])))
        return -1;
    if (!p[2] || !p[6] || p[3] < cluster || (count == 12 && (!p[7] || !p[10])))
        return -2;
    uint32_t minimum = p[0];
    uint64_t wake = p[1];
    for (size_t i = 4; i < count; i += 4) {
        if (p[i] > minimum)
            minimum = p[i];
        wake += p[i+1];
    }
    if (wake > UINT32_MAX)
        return -1;
    return metric ? (int64_t)wake : (int64_t)minimum;
}
