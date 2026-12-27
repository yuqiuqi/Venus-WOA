#include <stdint.h>
#include <stddef.h>

/* Independent table in numeric partner order. Bits documented in the report. */
int venus_ucsi_classify(const uint8_t *, size_t, uint32_t, unsigned, unsigned);

static int expected(unsigned flags, unsigned prior)
{
    static const int classes[8] = {64, 4, 4, 4, 4, 2, 1, 64};
    const unsigned partner = flags / 8192;
    int observation = classes[partner] | 16;
    if ((flags / 32) % 2)
        observation |= 4;
    if ((flags / 64) % 2)
        observation |= 8;
    if (partner != 5 && prior != (partner == 6))
        observation |= 32;
    return observation;
}

int main(void)
{
    uint8_t bytes[11] = {0}, *data = bytes + 1;
    data[1] = 8;
    data[3] = 192;
    if (venus_ucsi_classify(NULL, 9, 16, 1, 0) != -1)
        return 1;
    for (size_t n = 0; n <= 10; ++n)
        if (n != 9 && venus_ucsi_classify(data, n, 16, 1, 0) != -1)
            return 2;
    if (venus_ucsi_classify(data, SIZE_MAX, 16, 1, 0) != -1 ||
        venus_ucsi_classify(data, 9, 16, 2, 0) != -1 ||
        venus_ucsi_classify(data, 9, 16, 1, 2) != -1)
        return 2;
    for (unsigned offset = 0; offset < 256; ++offset)
        for (unsigned pending = 0; pending < 2; ++pending)
            if (venus_ucsi_classify(data, 9, offset, pending, 0) !=
                (offset > 39 ? -1 : (offset == 16 && pending) ? 49 : 0))
                return 3;
    if (venus_ucsi_classify(data, 9, 272, 1, 0) != -1)
        return 3;
    for (unsigned i = 0; i < 65536; ++i) {
        data[0] = (uint8_t)i;
        data[1] = (uint8_t)(i / 256);
        if (venus_ucsi_classify(data, 9, 16, 1, 0) != ((i / 2048) % 2 ? 49 : 0))
            return 4;
    }
    data[0] = 0;
    data[1] = 8;
    for (unsigned i = 0; i < 65536; ++i) {
        data[2] = (uint8_t)i;
        data[3] = (uint8_t)(i / 256);
        for (unsigned prior = 0; prior < 2; ++prior)
            if (venus_ucsi_classify(data, 9, 16, 1, prior) != expected(i, prior))
                return 5;
    }
    for (unsigned bit = 0; bit < 40; ++bit) {
        data[4 + bit / 8] ^= 1U << (bit % 8);
        if (venus_ucsi_classify(data, 9, 16, 1, 1) != expected(65535, 1))
            return 6;
    }
    /* Same status slot, independently supplied pending and prior observations. */
    data[0] = 0;
    data[1] = 64; /* connection only */
    data[2] = 8;
    data[3] = 192;
    if (venus_ucsi_classify(data, 9, 16, 1, 0) != 0)
        return 7;
    data[1] = 8; /* partner change */
    if (venus_ucsi_classify(data, 9, 16, 1, 0) != 49 ||
        venus_ucsi_classify(data, 9, 16, 0, 1) != 0 ||
        venus_ucsi_classify(data, 9, 16, 1, 1) != 17)
        return 7;
    return 0;
}
