#include "palm.h"
#include "../../integration/fifo.h"

static const struct {
    unsigned state, path;
    size_t bytes;
    int expected;
    uint8_t records[256];
} cases[] = {
#include "frames.inc"
};

int main(void)
{
    static const uint8_t near[8] = {0x43,10,1};
    if (venus_palm_batch(0, 0, NULL, 8) != -1 ||
        venus_palm_batch(16, 0, near, 8) != -1 ||
        venus_palm_batch(0, 2, near, 8) != -1 ||
        venus_palm_batch(0, 0, near, SIZE_MAX) != -1)
        return 1;
    for (size_t i = 0; i < sizeof cases / sizeof cases[0]; ++i)
        if (venus_palm_batch(cases[i].state, cases[i].path, cases[i].records,
                             cases[i].bytes) != cases[i].expected)
            return 2;

    /* Two complete single-event drains with different dummy bytes. */
    static const uint8_t marker[9] = {1,0x53,2,24};
    static const uint8_t next[9] = {2,0x43,10,1};
    const struct venus_read absent = {NULL,0,0};
    uint8_t payload[8];
    if (venus_fifo((struct venus_read){marker,9,1}, absent, payload, 8) != 8)
        return 3;
    int first = venus_palm_batch(0, 0, payload, 8);
    if (first != 4 || venus_fifo((struct venus_read){next,9,1}, absent, payload, 8) != 8)
        return 3;
    if (venus_palm_batch((unsigned)first, 1, payload, 8) != 23 ||
        venus_palm_batch((unsigned)first, 0, payload, 8) != 2048)
        return 3;
    return 0;
}
