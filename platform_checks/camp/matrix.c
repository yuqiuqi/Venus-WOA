#include <stdint.h>
#include <stddef.h>

int venus_camp_compare(const uint8_t *, size_t);

static const struct {
    unsigned length;
    int result;
    uint8_t bytes[120];
} rows[] = {
#include "oracle.inc"
};

int main(void)
{
    uint8_t buf[121] = {0};
    if (venus_camp_compare(NULL, 119) != -1 || venus_camp_compare(buf, SIZE_MAX) != -1)
        return 2;
    for (size_t i = 0; i < sizeof rows / sizeof *rows; ++i) {
        for (unsigned j = 0; j < 120; ++j)
            buf[j+1] = rows[i].bytes[j];
        if (venus_camp_compare(buf+1, rows[i].length) != rows[i].result)
            return 1;
    }
    return 0;
}
