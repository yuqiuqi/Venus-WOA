#include <stddef.h>
#include <stdint.h>

int64_t venus_usb_observation(const uint8_t *, size_t, const uint8_t *, size_t);

static const struct example {
    uint8_t bytes[40];
    int64_t value;
} rows[] = {
#include "oracle.inc"
};

int main(void)
{
    uint8_t evidence[18] = {0}, sample[26] = {0};
    uint8_t *t = evidence+1, *p = sample+1;
    t[0] = t[1] = t[2] = t[3] = t[4] = t[8] = 1;
    p[0] = 10;
    p[1] = 128;
    p[4] = 1;
    p[8] = 50;
    p[16] = 1;
    if (venus_usb_observation(NULL,16,p,24) != -1 ||
        venus_usb_observation(t,16,NULL,24) != -1 ||
        venus_usb_observation(t,SIZE_MAX,p,24) != -1 ||
        venus_usb_observation(t,16,p,SIZE_MAX) != -1)
        return 1;
    for (size_t i = 0; i <= 25; ++i) {
        if (i != 16 && venus_usb_observation(t,i,p,24) != -1)
            return 1;
        if (i != 24 && venus_usb_observation(t,16,p,i) != -1)
            return 1;
    }
    /* Same bytes, different provenance. Only a correlated reply qualifies. */
    if (venus_usb_observation(t,16,p,24) != 1)
        return 2;
    t[2] = 2;
    if (venus_usb_observation(t,16,p,24) != -1)
        return 3;
    t[2] = 1;
    t[3] = 0;
    if (venus_usb_observation(t,16,p,24) != -1)
        return 4;
    for (size_t i = 0; i < sizeof rows / sizeof rows[0]; ++i) {
        const uint8_t *b = rows[i].bytes;
        if (venus_usb_observation(b,16,b+16,24) != rows[i].value)
            return 5;
    }
    return 0;
}
