/* Passive GpioClx layout arithmetic. The result indexes an ordered list,
 * never a deduplicated set. A local 64-bank cap bounds this comparison. */
int venus_bank_index(unsigned total, unsigned width, unsigned slots,
                     unsigned highest_reference, unsigned query)
{
    if (!width || width > 64 || !slots || slots > 64)
        return -1;
    if (highest_reference >= total || query >= total)
        return -1;
    if (total <= width * (slots - 1) || total > width * slots)
        return -1;
    return (int)(query / width);
}
