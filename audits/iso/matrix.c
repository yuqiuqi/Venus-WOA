#include <stdint.h>

int venus_iso_evidence(unsigned, unsigned, uint32_t, unsigned, uint32_t);

/* Direct tables for the five documented periods, independent of bit arithmetic. */
static int oracle(unsigned high, unsigned raw, uint32_t us, unsigned pipe, uint32_t packets)
{
    static const unsigned periods[] = {0, 125, 250, 500, 1000};
    static const unsigned units[] = {0, 8, 4, 2, 1};
    unsigned value = high ? 125 : 1000;
    int bits = 0;
    for (unsigned i = 1; i <= 16; ++i, value *= 2) {
        if (us == value)
            bits = i == (high ? raw : 1) ? 3 : 1;
    }
    if (high && pipe <= 4 && us == periods[pipe])
        bits += packets && packets <= 1024 && packets % units[pipe] == 0 ? 12 : 4;
    if (!high && pipe == 1 && us == 1000)
        bits += packets && packets <= 255 ? 12 : 4;
    return bits;
}

int main(void)
{
    const unsigned invalid[] = {0, 17, 255, UINT32_MAX};
    for (unsigned i = 0; i < 4; ++i)
        if (venus_iso_evidence(1, invalid[i], 125, 1, 8) != -1 ||
            venus_iso_evidence(1, 1, 125, invalid[i], 8) != -1)
            return 1;
    if (venus_iso_evidence(2, 1, 125, 1, 8) != -1)
        return 1;
    if (venus_iso_evidence(1, 1, 375, 1, 8) != 0 ||
        venus_iso_evidence(0, 2, 2000, 1, 1) != 1 ||
        venus_iso_evidence(0, 2, 1000, 1, 1) != 15 ||
        venus_iso_evidence(1, 5, 2000, 5, 1) != 3 ||
        venus_iso_evidence(1, 1, 500, 3, 2) != 13)
        return 2;

    for (unsigned high = 0; high <= 1; ++high) {
        for (unsigned raw = 1; raw <= 16; ++raw)
            for (unsigned pipe = 1; pipe <= 16; ++pipe) {
                uint32_t us = high ? 125 : 1000;
                for (unsigned i = 0; i <= 16; ++i, us *= 2)
                    for (uint32_t t = us - 1; t <= us + 1; ++t)
                        if (venus_iso_evidence(high, raw, t, pipe, 8) !=
                            oracle(high, raw, t, pipe, 8))
                            return 3;
            }
        unsigned complete = 0;
        for (unsigned pipe = 1; pipe <= (high ? 4U : 1U); ++pipe) {
            const unsigned periods[] = {0, 125, 250, 500, 1000};
            unsigned us = high ? periods[pipe] : 1000;
            for (unsigned n = 0; n <= 1025; ++n) {
                int result = venus_iso_evidence(high, pipe, us, pipe, n);
                if (result != oracle(high, pipe, us, pipe, n))
                    return 4;
                complete += result == 15;
            }
            if (venus_iso_evidence(high, pipe, us, pipe, UINT32_MAX) != 7)
                return 4;
        }
        if (complete != (high ? 1920U : 255U))
            return 5;
        uint32_t x = 1;
        for (unsigned i = 0; i < 4096; ++i) {
            x = x * 1664525U + 1013904223U;
            unsigned raw = x % 16 + 1, pipe = (x >> 8) % 16 + 1;
            if (venus_iso_evidence(high, raw, x, pipe, 1) != oracle(high, raw, x, pipe, 1))
                return 6;
        }
        if (venus_iso_evidence(high, 1, 0, 1, 1) != 0 ||
            venus_iso_evidence(high, 1, UINT32_MAX, 1, 1) != 0)
            return 7;
    }
    return 0;
}
