#include <stdint.h>

/* Detached records only. Bits 0 and 1 indicate successful reads in KGSL
 * list order. Ignore values from failed reads. Never infer freshness. */
int venus_gpu_coverage(unsigned mask, int32_t first, int32_t second, int32_t report)
{
    if (mask > 3U)
        return -1;
    int32_t peak = 0;
    if ((mask & 1U) && first > peak)
        peak = first;
    if ((mask & 2U) && second > peak)
        peak = second;
    return report == peak ? (int)mask : -1;
}
