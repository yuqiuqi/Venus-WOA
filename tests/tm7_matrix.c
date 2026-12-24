#include "../tools/tm7.h"
#include <tm7.inc>

/* Expected positions follow the permutation itself, independently of lookup. */
static unsigned permutations;

static int visit(uint32_t *ids, unsigned start)
{
    if (start == 8) {
        ++permutations;
        for (unsigned i = 0; i < 8; ++i)
            if (venus_tm7_slot(ids, 8, ids[i] / 256, ids[i] % 256) != (int)i)
                return 5;
        return 0;
    }
    for (unsigned i = start; i < 8; ++i) {
        uint32_t tmp = ids[start];
        ids[start] = ids[i];
        ids[i] = tmp;
        if (visit(ids, start + 1))
            return 5;
        ids[i] = ids[start];
        ids[start] = tmp;
    }
    return 0;
}

int main(void)
{
    uint32_t ids[9] = {68, 324, 326, 327, 839, 842, 843, 1099, 0};
    if (venus_tm7_slot(NULL, 8, 0, 68) != -1)
        return 2;
    for (size_t n = 0; n <= 9; ++n)
        if (n != 8 && venus_tm7_slot(ids, n, 0, 68) != -1)
            return 3;
    if (venus_tm7_slot(ids, SIZE_MAX, 0, 68) != -1)
        return 3;
    if (visit(ids, 0) || permutations != 40320)
        return 5;
    for (size_t i = 0; i < sizeof(rows)/sizeof(rows[0]); ++i)
        if (venus_tm7_slot(rows[i].ids, 8, rows[i].sid, rows[i].channel) != rows[i].slot)
            return rows[i].slot == -1 ? 4 : 6;
    return 0;
}
