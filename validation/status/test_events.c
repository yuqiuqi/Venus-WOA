#include "events.h"

int venus_ucsi_classify(const uint8_t *, size_t, uint32_t, unsigned, unsigned);

static int expect(unsigned change)
{
    /* The oracle reads named positions, independent of the byte masks. */
    const unsigned known[] = {1,2,5,6,7,8,9,11,12,14,15};
    unsigned rest = change;
    for (unsigned i = 0; i < sizeof known / sizeof known[0]; ++i)
        rest &= ~(1u << known[i]);
    if (rest)
        return -1;
    int mode = (change >> 2) & 1;
    int level = (change >> 6) & 1;
    return ((change >> 5) & 1) + 2 * level + 4 * mode + 8 * (mode || level)
        + 16 * ((change >> 11) & 1);
}

int main(void)
{
    uint8_t data[12] = {0};
    uint8_t *p = data + 1;
    const uint32_t done = 0x80000900u;
    if (venus_status_events(done, NULL, 9) != -1 ||
        venus_status_events(done, p, SIZE_MAX) != -1)
        return 1;
    for (unsigned n = 0; n <= 10; ++n)
        for (uint32_t len = 0; len < 256; ++len)
            if (venus_status_events(0x80000000u + len * 256, p, n)
                != (n == 9 && len == 9 ? 0 : -1))
                return 2;
    for (uint32_t i = 0; i < 32; ++i)
        if (venus_status_events(done ^ (1u << i), p, 9) != -1)
            return 3;
    p[1] = 8;
    int partner = venus_ucsi_classify(p, 9, 16, 1, 0);
    if (partner < 0 || !(partner & 16) ||
        venus_status_events(0x80000100u, p, 9) != -1)
        return 7;
    unsigned lost = 0, extra = 0;
    for (unsigned i = 0; i < 65536; ++i) {
        p[0] = (uint8_t)i;
        p[1] = (uint8_t)(i >> 8);
        for (unsigned j = 2; j < 9; ++j)
            p[j] = (uint8_t)(i * j);
        int actual = venus_status_events(done, p, 9);
        if (actual != expect(i))
            return 4;
        if (actual < 0)
            continue;
        int accessory = venus_ucsi_classify(p, 9, 16, 1, 0);
        if (accessory < 0 || (accessory & 16) != (actual & 16))
            return 5;
        lost += (actual & 3) && !accessory;
        extra += (actual & 8) && !(actual & 4);
    }
    return lost == 768 && extra == 512 ? 0 : 6;
}
