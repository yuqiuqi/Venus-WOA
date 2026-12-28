#include <stddef.h>
#include <stdint.h>
#include "vectors.inc"

int venus_thermal_pin(const char *, size_t, uint32_t, const uint8_t *, size_t);

int main(void)
{
    const char *hid = "QCOM1AC8";
    if (venus_thermal_pin(NULL,8,0,raw,35) != -1 ||
        venus_thermal_pin(hid,8,0,NULL,35) != -1 ||
        venus_thermal_pin(hid,7,0,raw,35) != -1 ||
        venus_thermal_pin(hid,9,0,raw,35) != -1 ||
        venus_thermal_pin(hid,8,1,raw,35) != -1 ||
        venus_thermal_pin(hid,8,256,raw,35) != -1 ||
        venus_thermal_pin(hid,8,0,raw,SIZE_MAX) != -1)
        return 1;
    /* With byte 24 set, pin 192 becomes 448. Truncation aliases them. */
    raw[24] = 1;
    if (venus_thermal_pin(hid,8,0,raw,35) != -1)
        return 6;
    raw[24] = 0;
    for (unsigned i = 0; i < 4; ++i) {
        uint8_t *p = raw + 35*i;
        for (size_t n = 0; n <= 37; ++n)
            if (venus_thermal_pin(ids[i],8,0,p,n) != (n == 35 ? pins[i] : -1))
                return 2;
        for (unsigned j = 0; j < 4; ++j)
            if (venus_thermal_pin(ids[j],8,0,p,35) != (i == j ? pins[i] : -1))
                return 3;
        for (unsigned k = 0; k < 35; ++k) {
            uint8_t before = p[k];
            for (unsigned v = 0; v < 256; ++v) {
                p[k] = (uint8_t)v;
                if (venus_thermal_pin(ids[i],8,0,p,35) != (v == before ? pins[i] : -1))
                    return 4;
            }
            p[k] = before;
        }
        for (unsigned k = 0; k < 8; ++k) {
            char before = ids[i][k];
            for (unsigned v = 0; v < 128; ++v) {
                ids[i][k] = (char)v;
                if (venus_thermal_pin(ids[i],8,0,p,35) != (v == (unsigned)before ? pins[i] : -1))
                    return 5;
            }
            ids[i][k] = before;
        }
    }
    return 0;
}
