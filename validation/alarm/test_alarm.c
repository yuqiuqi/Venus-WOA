#include <stdint.h>
#include "cases.inc"

int venus_alarm_origins(int32_t, int32_t, int32_t, int32_t, uint32_t, uint32_t, int32_t);

int main(void)
{
    for (unsigned i = 0; i < sizeof rows / sizeof rows[0]; ++i) {
        const int64_t *r = rows[i];
        int result = venus_alarm_origins(r[0], r[1], r[2], r[3], r[4], r[5], r[6]);
        if (result != r[7])
            return 73;
    }
    return 0;
}
