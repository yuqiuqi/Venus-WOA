#include <stddef.h>
#include <stdint.h>
#include "cases.inc"

int venus_dsp_map(const uint8_t *, size_t);

int main(void)
{
    if (venus_dsp_map(NULL, 48) != -1 ||
        venus_dsp_map(cases[0].data, SIZE_MAX) != -1)
        return 1;
    for (size_t i = 0; i < sizeof cases / sizeof cases[0]; ++i) {
        const uint8_t *p = cases[i].data;
        if (venus_dsp_map(p, 48) != cases[i].result)
            return 2;
        if (cases[i].result >= 0) {
            for (size_t length = 0; length <= 49; ++length)
                if (length != 48 && venus_dsp_map(p, length) != -1)
                    return 1;
        }
    }
    return 0;
}
