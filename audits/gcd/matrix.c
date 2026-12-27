#include <stdint.h>

int venus_gcd_pair(uint64_t, uint64_t, unsigned, unsigned, uint64_t, uint64_t, unsigned);

int main(void)
{
    /* Tiny map oracle visits bytes individually. The candidate uses intervals. */
    for (unsigned start = 0; start < 8; ++start)
        for (unsigned end = start; end < 8; ++end)
            for (unsigned first = 0; first < 8; ++first)
                for (unsigned last = first; last < 8; ++last)
                    for (unsigned flags = 0; flags < 4; ++flags) {
                        unsigned covered = 0, outside = 0;
                        for (unsigned pos = first; pos <= last; ++pos) {
                            if (pos < start)
                                outside |= 2;
                            else if (pos > end)
                                outside |= 4;
                            else if (flags)
                                covered = 1;
                        }
                        int expected = covered ? (int)(covered | outside) : 0;
                        for (uint64_t offset = 0; offset <= (1ULL << 32); offset += 1ULL << 32)
                            if (venus_gcd_pair(start+offset, end-start+1, flags&1, flags>>1,
                                               first+offset, last-first+1, 33) != expected)
                                return 1;
                    }
    if (venus_gcd_pair(0, 1, 1, 0, 1ULL<<32, 1, 33) != 0 ||
        venus_gcd_pair(0, 1, 1, 0, 1ULL<<32, 1, 32) != -1 ||
        venus_gcd_pair(0, 1, 1, 0, 3, 1, 1) != -1 ||
        venus_gcd_pair(0, 1, 1, 0, 0, 2, 1) != 5 ||
        venus_gcd_pair(0, 2, 1, 0, 0, 1, 1) != 1 ||
        venus_gcd_pair(0, 3, 1, 0, 0, 1, 1) != -1 ||
        venus_gcd_pair(0, 1, 1, 0, 0, 1, 0) != -1 ||
        venus_gcd_pair(0, 1, 1, 0, 0, 1, 64) != -1)
        return 2;
    if (venus_gcd_pair(0, 0, 1, 0, 0, 1, 32) != -1 ||
        venus_gcd_pair(0, 1, 1, 0, 0, 0, 32) != -1 ||
        venus_gcd_pair(0, 1, 2, 0, 0, 1, 32) != -1 ||
        venus_gcd_pair(0, 1, 0, 2, 0, 1, 32) != -1 ||
        venus_gcd_pair(0, 1, 1, 0, 2, UINT64_MAX, 63) != -1 ||
        venus_gcd_pair(UINT64_MAX, 2, 1, 0, 1, 1, 63) != -1 ||
        venus_gcd_pair(0, 1ULL<<63, 1, 0, (1ULL<<63)-1, 1, 63) != 1)
        return 3;
    return 0;
}
