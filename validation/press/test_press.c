#include "press.h"
#include "../palm/palm.h"

static const struct {
    unsigned state, path;
    size_t bytes;
    int expected;
    unsigned x, y, area, overlap;
    uint8_t records[256];
} cases[] = {
#include "frames.inc"
};

int main(void)
{
    static const uint8_t marker[16] = {0x53,2,24,0,0,0,0,1};
    static const uint8_t single[8] = {0x53,2,24};
    struct venus_press result = {0};
    if (venus_press_decode(0, 0, NULL, 16, &result) != -1 ||
        venus_press_decode(0, 0, marker, 16, NULL) != -1 ||
        venus_press_decode(16, 0, marker, 16, &result) != -1 ||
        venus_press_decode(0, 2, marker, 16, &result) != -1 ||
        venus_press_decode(0, 0, marker, SIZE_MAX, &result) != -1 ||
        venus_palm_batch(0, 0, single, 8) != 4 ||
        venus_press_decode(0, 0, single, 8, &result) != -1)
        return 1;
    for (size_t i = 0; i < sizeof cases / sizeof cases[0]; ++i) {
        result = (struct venus_press){123,456,789,1011};
        int rc = venus_press_decode(cases[i].state, cases[i].path, cases[i].records,
                                    cases[i].bytes, &result);
        if (rc != cases[i].expected || result.x != cases[i].x || result.y != cases[i].y ||
            result.area != cases[i].area || result.overlap != cases[i].overlap)
            return 2;
    }
    return 0;
}
