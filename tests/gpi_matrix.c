#include "../tools/gpi.h"
#include <gpi.inc>

int main(void)
{
    if (venus_gpi_pair(NULL, 48, 1, 1, 1))
        return 2;
    for (size_t n = 0; n <= 49; ++n)
        if (n != 48 && venus_gpi_pair(rows[0].data + 1, n, 1, 1, 1))
            return 3;
    if (venus_gpi_pair(rows[0].data + 1, SIZE_MAX, 1, 1, 1))
        return 3;
    for (size_t i = 0; i < sizeof(rows)/sizeof(rows[0]); ++i) {
        int match = venus_gpi_pair(rows[i].data + 1, 48, rows[i].provider,
                                   rows[i].engine, rows[i].protocol);
        if (match != rows[i].expected)
            return match ? 4 : 5;
    }
    return 0;
}
