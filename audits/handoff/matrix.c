#include <stdint.h>

int venus_handoff_paths(unsigned, unsigned, unsigned, unsigned);
int venus_stack_evidence(uint64_t, uint64_t, uint64_t, uint64_t, uint64_t, uint64_t);

int main(void)
{
    /* Columns distinguish neither condition, system memory, runtime data and both. */
    static const int expected[5][4] = {
        {4, 4, 4, 4}, {5, 7, 7, 7}, {5, 7, 7, 7}, {1, 3, 3, 3}, {4, 6, 6, 6}
    };
    for (unsigned mode = 0; mode < 5; ++mode)
        for (unsigned flags = 0; flags < 4; ++flags)
            for (unsigned used = 0; used <= 128; ++used) {
                int want = expected[mode][flags];
                if (used + !!(want & 4) + 1 > 128)
                    want = -1;
                if (venus_handoff_paths(mode, flags % 2, flags / 2, used) != want)
                    return 1;
            }
    if (venus_handoff_paths(5, 0, 0, 0) != -1 || venus_handoff_paths(1, 2, 0, 0) != -1 ||
        venus_handoff_paths(1, 0, 2, 0) != -1 || venus_handoff_paths(1, 0, 0, UINT32_MAX) != -1)
        return 2;
    for (unsigned base = 0; base < 4; ++base)
        for (unsigned heap = 1; heap <= 8; ++heap)
            for (unsigned size = 1; size <= 9; ++size)
                for (unsigned named = 0; named < 12; ++named)
                    for (unsigned entry = 0; entry < 12; ++entry) {
                        int want = (entry == named) | ((named + size == base + heap) << 1) |
                                   ((entry + size == base + heap) << 2);
                        if (size > heap)
                            want = -1;
                        for (uint64_t shift = 0; shift <= (1ULL << 32); shift += 1ULL << 32)
                            if (venus_stack_evidence(base+shift, heap, named+shift, size,
                                                     entry+shift, size) != want)
                                return 3;
                    }
    if (venus_stack_evidence(1, 4, 2, 3, 2, 2) != 2 ||
        venus_stack_evidence(0, 8, 4, 4, (1ULL<<32)+4, 4) != 2)
        return 4;
    if (venus_stack_evidence(0, 2, 0, 0, 0, 1) != -1 ||
        venus_stack_evidence(0, 2, 0, 1, 0, 0) != -1 ||
        venus_stack_evidence(UINT64_MAX, 1, 0, 1, 0, 1) != -1 ||
        venus_stack_evidence(0, 4, UINT64_MAX, 1, 0, 1) != -1 ||
        venus_stack_evidence(0, 4, 0, 1, UINT64_MAX, 1) != -1 ||
        venus_stack_evidence(UINT64_MAX-1, 1, UINT64_MAX-1, 1, UINT64_MAX-1, 1) != 7)
        return 5;
    return 0;
}
