#include "../tools/pci_intx.h"
#include <intx.inc>

int main(void)
{
    uint8_t storage[162] = {0};
    uint8_t *map = storage + 1;
    for (size_t n = 0; n < sizeof(rows)/sizeof(rows[0]); ++n) {
        for (size_t i = 0; i < 160; ++i)
            map[i] = rows[n].map[i];
        if (venus_pci_intx(map, 160, rows[n].parent, rows[n].pin) != rows[n].result)
            return rows[n].result < 0 ? 2 : 3;
    }
    for (size_t i = 0; i < 160; ++i)
        map[i] = rows[0].map[i];
    if (venus_pci_intx(NULL, 160, rows[0].parent, 0) != -1)
        return 4;
    for (size_t len = 0; len <= 161; ++len)
        if (len != 160 && venus_pci_intx(map, len, rows[0].parent, 0) != -1)
            return 5;
    if (venus_pci_intx(map, SIZE_MAX, rows[0].parent, 0) != -1)
        return 5;
    return 0;
}
