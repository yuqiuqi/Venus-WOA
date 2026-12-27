/* Offline timing evidence only. No endpoint or request construction. */
#include <stdint.h>

int venus_iso_evidence(unsigned high, unsigned raw, uint32_t us, unsigned pipe, uint32_t packets)
{
    if (high > 1 || raw < 1 || raw > 16 || pipe < 1 || pipe > 16)
        return -1;
    const uint32_t base = high ? 125 : 1000;
    const uint32_t multiple = us / base;
    if (us % base || !multiple || multiple > 32768 || (multiple & (multiple - 1)))
        return 0;

    int result = 1;
    const unsigned exponent = high ? raw - 1 : 0;
    if (multiple == (1U << exponent))
        result |= 2;

    /* Restrict Windows comparisons to explicitly documented pipe intervals. */
    if (pipe > (high ? 4U : 1U) || multiple != (1U << (pipe - 1)))
        return result;
    result |= 4;
    const unsigned group = high ? 1U << (4 - pipe) : 1U;
    if (packets && packets <= (high ? 1024U : 255U) && packets % group == 0)
        result |= 8;
    return result;
}
