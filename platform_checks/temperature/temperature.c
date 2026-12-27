/* Synthetic P06 conflicts. One isolated word, no telemetry or policy. */
#include <stdint.h>

int venus_temperature_conflicts(uint32_t word)
{
    int64_t value = word;
    if (word > INT32_MAX)
        value -= INT64_C(4294967296);
    int result = value < 0 ? 16 : 0;
    int64_t truncated = value / 10;
    int64_t biased = value + (value < 0 ? -5 : 5);
    if (biased < INT32_MIN || biased > INT32_MAX)
        result |= 4;
    else if (biased / 10 != truncated)
        result |= 1;

    uint64_t wide = (uint64_t)word + 5;
    if (wide > UINT32_MAX)
        result |= 8;
    if ((uint32_t)wide / 10u != truncated)
        result |= 2;
    return result;
}
