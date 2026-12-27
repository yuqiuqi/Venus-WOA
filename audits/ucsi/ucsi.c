/* Diagnostic projection of a serialized Linux notification path only. */
#include <stddef.h>
#include <stdint.h>

int venus_ucsi_classify(const uint8_t *data, size_t len, uint32_t offset,
                        unsigned pending, unsigned prior_audio)
{
    if (!data || len != 9 || offset > 39 || pending > 1 || prior_audio > 1)
        return -1;
    if (!pending || offset != 16 || !(data[1] & 8))
        return 0;

    const unsigned kind = data[3] >> 5;
    int summary = 16;
    if (kind == 6)
        summary |= 1;
    else if (kind == 5)
        summary |= 2;
    else if (kind >= 1 && kind <= 4)
        summary |= 4;
    else
        summary |= 64;  /* Source default branch, never a validated partner. */

    if (data[2] & 0x20)
        summary |= 4;
    if (data[2] & 0x40)
        summary |= 8;
    if (kind != 5 && (kind == 6) != prior_audio)
        summary |= 32;
    return summary;
}
