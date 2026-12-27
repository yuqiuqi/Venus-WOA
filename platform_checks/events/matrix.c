#include <stddef.h>
#include <stdint.h>

int venus_event_compare(const uint8_t *, size_t);

/* Independent source dispatch tables, indexed by the synthetic low byte.
 * A zero means no corresponding case. Labels are local to this test. */
static const int vendor[256] = {
    [48]=1, [50]=2, [52]=3, [80]=4, [128]=1
};
static const int upstream[256] = {
    [48]=1, [50]=2, [52]=3, [128]=1, [129]=5, [131]=1
};

int main(void)
{
    uint8_t buffer[6] = {0,48,0,0,0,0};
    uint8_t *p = buffer + 1;
    if (venus_event_compare(NULL, 4) != -1 ||
        venus_event_compare(p, SIZE_MAX) != -1)
        return 1;
    for (size_t n = 0; n <= 5; ++n)
        if (n != 4 && venus_event_compare(p, n) != -1)
            return 1;

    unsigned common = 0, conflict = 0, neither = 0;
    for (unsigned h = 0; h <= 768; ++h) {
        for (unsigned j = 1; j < 4; ++j)
            p[j] = h > 765 ? (h == 766 ? 255 : h == 767 ? 1 : 170) :
                   h && (h-1)/255 + 1 == j ? (uint8_t)((h-1)%255 + 1) : 0;
        for (unsigned low = 0; low < 256; ++low) {
            p[0] = (uint8_t)low;
            int a = h ? 0 : vendor[low], b = upstream[low];
            int expected = a != b ? -2 : a ? a : -1;
            if (venus_event_compare(p, 4) != expected)
                return 2;
            if (expected == -2)
                ++conflict;
            else if (expected == -1)
                ++neither;
            else
                ++common;
        }
    }
    return common == 4 && conflict == 4611 && neither == 192249 ? 0 : 3;
}
