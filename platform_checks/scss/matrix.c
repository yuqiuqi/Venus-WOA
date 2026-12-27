#include <stddef.h>
#include <stdint.h>
#include "cases.inc"

int venus_pdc_spi(const uint32_t (*)[3], size_t, uint32_t);
int venus_scss_diff(const uint8_t *, size_t, const uint8_t *, size_t);

int main(void)
{
    const uint8_t acpi[] = {137,6,0,3,1,198,0,0,0,121,0};
    uint8_t dt[] = {0,0,0,0,0,0,0,166,0,0,0,4};
    if (venus_scss_diff(NULL, 11, dt, 12) != -1 ||
        venus_scss_diff(acpi, 11, NULL, 12) != -1 ||
        venus_scss_diff(acpi, SIZE_MAX, dt, 12) != -1 ||
        venus_scss_diff(acpi, 11, dt, SIZE_MAX) != -1)
        return 1;
    for (size_t i = 0; i <= 13; ++i)
        if ((i != 11 && venus_scss_diff(acpi, i, dt, 12) != -1) ||
            (i != 12 && venus_scss_diff(acpi, 11, dt, i) != -1))
            return 1;

    if (venus_scss_diff(acpi, 11, dt, 12) != 2)
        return 2;
    for (unsigned i = 0; i < 2; ++i) {
        int spi = venus_pdc_spi(ranges, 13, i ? 130 : 9);
        if (spi != (i ? 615 : 489))
            return 2;
        dt[6] = (uint8_t)(spi >> 8);
        dt[7] = (uint8_t)spi;
        if (venus_scss_diff(acpi, 11, dt, 12) != 3)
            return 2;
    }

    for (size_t i = 0; i < sizeof rows / sizeof rows[0]; ++i) {
        const uint8_t *p = rows[i].data;
        if (venus_scss_diff(p, 11, p + 11, 12) != rows[i].result)
            return 3;
    }
    return 0;
}
