#include "../tools/swr.h"
#include <samples.inc>

int main(void)
{
    if (venus_tx_index(NULL, 32) != -1)
        return 2;
    for (size_t n = 0; n <= 33; ++n)
        if (n != 32 && venus_tx_index(rows[0].data, n) != -1)
            return 5;
    if (venus_tx_index(rows[0].data, SIZE_MAX) != -1)
        return 5;
    for (size_t i = 0; i < sizeof(rows) / sizeof(rows[0]); ++i) {
        int got = venus_tx_index(rows[i].data, 32);
        if (got != rows[i].want)
            return rows[i].want < 0 ? 3 : 4;
    }
    return 0;
}
