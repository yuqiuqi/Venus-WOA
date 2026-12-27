#include <stddef.h>
#include <stdint.h>

int venus_gpio_domain(const uint8_t *, size_t);

/* Independent synthetic encodings, zero electrical fields. */
int main(void)
{
    uint8_t data[37] = {
        140,32,0,1,0,1,0, 0,0,0,0,0,0,0, 23,0,0,25,0,35,0,0,0,0,0,
        '\\','_','S','B','.','G','I','O','0',0,1
    };
    if (venus_gpio_domain(NULL, 35) != -1 || venus_gpio_domain(data, SIZE_MAX) != -1)
        return 1;
    for (unsigned profile = 0; profile < 6; ++profile) {
        const unsigned extra = profile >= 2;
        const size_t length = 35 + extra;
        data[1] = (uint8_t)(length - 3);
        data[4] = profile != 0;
        data[16] = extra ? (uint8_t)(profile - 2) : 0;
        data[21] = (uint8_t)extra;
        for (unsigned pin = 0; pin <= UINT16_MAX; ++pin) {
            data[23] = (uint8_t)pin;
            data[24] = (uint8_t)(pin / 256);
            int expected = 3;
            if (pin < 203)
                expected = (pin - 52u < 8u) ? 1 : 0;
            if (pin == 203)
                expected = 2;
            expected += (int)(profile * 4);
            if (venus_gpio_domain(data, length) != expected)
                return 2;
        }
        for (size_t i = 7; i <= 13; ++i) {
            data[i] = 255;
            if (venus_gpio_domain(data, length) != (int)(profile * 4 + 3))
                return 6;
            data[i] = 0;
        }
        for (size_t n = 0; n <= 37; ++n)
            if (n != length && venus_gpio_domain(data, n) != -1)
                return 3;
        for (size_t i = 0; i < length; ++i) {
            if ((i >= 7 && i <= 13) || i == 23 || i == 24)
                continue;
            data[i] ^= 128;
            if (venus_gpio_domain(data, length) != -1)
                return 4;
            data[i] ^= 128;
        }
    }
    data[4] = 0;
    if (venus_gpio_domain(data, 36) != -1)
        return 5;
    data[4] = 1;
    data[16] = 4;
    if (venus_gpio_domain(data, 36) != -1)
        return 5;
    data[1] = 32;
    data[21] = 0;
    data[16] = 1;
    if (venus_gpio_domain(data, 35) != -1)
        return 5;
    return 0;
}
