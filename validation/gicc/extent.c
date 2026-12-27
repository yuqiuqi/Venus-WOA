#include "extent.h"

int venus_gicc_trbe(const uint8_t *records, size_t count, uint32_t uid)
{
    if (!records || count < 640 || count > 656 || uid > 7)
        return -1;
    unsigned seen = 0;
    int result = -2;
    for (unsigned i = 0; i < 8; ++i) {
        if (count < 80 || records[0] != 11)
            return -1;
        unsigned length = records[1];
        if ((length != 80 && length != 82) || length > count)
            return -1;
        unsigned id = records[8];
        if (id > 7 || records[9] || records[10] || records[11] || (seen & (1u << id)))
            return -1;
        seen |= 1u << id;
        if (id == uid && length == 82)
            result = records[80] + 256 * records[81];
        count -= length;
        records += length;
    }
    return count == 0 ? result : -1;
}
