#include "extent.h"

static uint8_t bytes[8*82+4];

static size_t make(unsigned mask, unsigned rotation)
{
    size_t at = 1;
    for (unsigned i = 0; i < 8; ++i) {
        unsigned uid = (i+rotation)%8;
        unsigned size = mask & (1u << uid) ? 82 : 80;
        for (unsigned j = 0; j < size; ++j)
            bytes[at+j] = 0;
        bytes[at] = 11;
        bytes[at+1] = (uint8_t)size;
        bytes[at+8] = (uint8_t)uid;
        if (size == 82) {
            bytes[at+80] = (uint8_t)uid;
            bytes[at+81] = 0x15;
        }
        at += size;
    }
    bytes[at] = 12;
    bytes[at+1] = 25;
    return at-1;
}

int main(void)
{
    uint8_t *p = bytes+1;
    size_t n = make(0, 0);
    if (venus_gicc_trbe(NULL, n, 0) != -1 || venus_gicc_trbe(p, SIZE_MAX, 0) != -1 ||
        venus_gicc_trbe(p, n, 8) != -1 || venus_gicc_trbe(p, n, UINT32_MAX) != -1)
        return 1;
    for (unsigned mask = 0; mask < 256; ++mask) {
        for (unsigned rot = 0; rot < 8; ++rot) {
            n = make(mask, rot);
            for (unsigned id = 0; id < 8; ++id) {
                int want = mask & (1u << id) ? (int)(0x1500+id) : -2;
                if (venus_gicc_trbe(p, n, id) != want)
                    return 2;
            }
        }
    }
    n = make(255, 0);
    for (size_t i = 0; i < n; ++i)
        if (venus_gicc_trbe(p, i, 0) != -1)
            return 3;
    static uint8_t missing_both[654], missing_high[655];
    for (size_t i = 0; i < sizeof missing_high; ++i) {
        missing_high[i] = p[i];
        if (i < sizeof missing_both)
            missing_both[i] = p[i];
    }
    if (venus_gicc_trbe(missing_both, sizeof missing_both, 7) != -1 ||
        venus_gicc_trbe(missing_high, sizeof missing_high, 7) != -1)
        return 10;
    for (unsigned word = 0; word < 65536; ++word) {
        p[n-2] = (uint8_t)word;
        p[n-1] = (uint8_t)(word>>8);
        if (venus_gicc_trbe(p, n, 7) != (int)word)
            return 4;
    }
    n = make(0, 0);
    if (venus_gicc_trbe(p, n+1, 0) != -1 || venus_gicc_trbe(p, n+2, 0) != -1)
        return 5;
    for (unsigned i = 0; i < 8; ++i) {
        size_t pos = 80*i;
        for (unsigned j = 0; j < 256; ++j) {
            p[pos+1] = (uint8_t)j;
            if (j != 80 && venus_gicc_trbe(p, n, 0) != -1)
                return 6;
            p[pos+1] = 80;
            p[pos] = (uint8_t)j;
            if (j != 11 && venus_gicc_trbe(p, n, 0) != -1)
                return 7;
            p[pos] = 11;
            p[pos+8] = (uint8_t)j;
            if (j != i && venus_gicc_trbe(p, n, 0) != -1)
                return 8;
            p[pos+8] = (uint8_t)i;
        }
        for (unsigned hi = 9; hi <= 11; ++hi) {
            p[pos+hi] = 1;
            if (venus_gicc_trbe(p, n, 0) != -1)
                return 9;
            p[pos+hi] = 0;
        }
    }
    return 0;
}
