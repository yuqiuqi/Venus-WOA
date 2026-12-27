/* Restricted ACPI descriptor suffix. No register or GPIO access. */
#include <stddef.h>
#include <stdint.h>

static uint32_t le32(const uint8_t *p)
{
    return p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

static int span(uint32_t base, uint32_t size)
{
    return size && size - 1 <= UINT32_MAX - base;
}

int venus_video_compare(const uint8_t *data, size_t size, uint32_t base, uint32_t bytes,
                        uint32_t spi, uint32_t line)
{
    static const uint8_t shape[58] = {
        134,9,0,1, 0,0,0,0,0,0,0,0,
        137,6,0,1,1, 0,0,0,0,
        140,32,0,1,1,1,0,0,0,1,0,0,0,0,23,0,0,25,0,35,0,0,0,0,0,
        '\\','_','S','B','.','G','I','O','0',0,121,0
    };
    if (!data || size != sizeof shape || !span(base, bytes) || spi > 987 || line > 65535)
        return -1;
    for (size_t i = 0; i < sizeof shape; ++i) {
        if ((i >= 4 && i < 12) || (i >= 17 && i < 21) || i == 44 || i == 45)
            continue;
        if (data[i] != shape[i])
            return -1;
    }
    const uint32_t start = le32(data+4), length = le32(data+8), irq = le32(data+17);
    const uint32_t pin = data[44] | ((uint32_t)data[45] << 8);
    if (!span(start, length) || irq < 32 || irq >= 1020)
        return -1;
    int result = (start == base && length == bytes) ? 1 : 0;
    if (irq == spi + 32)
        result |= 2;
    if (pin == line)
        result |= 4;
    return result;
}
