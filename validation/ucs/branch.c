#include <stdint.h>
#include <stddef.h>

static int same(const char *a, const char *b)
{
    for (size_t i = 0; i < 8; ++i)
        if (a[i] != b[i])
            return 0;
    return 1;
}

/* Exact detached reference profile only. Both labels are eight readable
 * bytes. Require complete observations of a single configuration.
 * Supply just the two serial descriptors or confirmed absence (NULL, 0).
 * Returns 0 for CRS0, 1 for CRS1, -1 for an unsupported/inconsistent tuple.
 * Never use an absent or failed observation as evidence of an empty list. */
int venus_ucs_branch(const char *platform, size_t length, uint32_t subtype,
                     const char *sub, size_t width, const uint8_t *serial, size_t size)
{
    if (!platform || !sub || length != 8 || width != 8)
        return -1;
    int qrd = same(platform, "QRD08350");
    if (!qrd && !same(platform, "MTP08350"))
        return -1;
    if (!qrd || subtype != 3)
        return same(platform, sub) && !serial && !size ? 1 : -1;
    if (!same(sub, "QRDR8350") || !serial || size != 56)
        return -1;

    for (unsigned i = 0; i < 2; ++i) {
        const uint8_t *d = serial + 28 * i;
        if (d[0] != 0x8e || d[1] != 25 || d[2] || d[3] != 2 || d[4] ||
            d[5] != 1 || d[6] != 2 || d[7] || d[8] || d[9] != 1 ||
            d[10] != 6 || d[11] || d[16] != 8 + 4 * i || d[17])
            return -1;
        uint32_t hz = d[12] | ((uint32_t)d[13] << 8) |
                      ((uint32_t)d[14] << 16) | ((uint32_t)d[15] << 24);
        if (hz != 400000)
            return -1;
        for (unsigned j = 0; j < sizeof "\\_SB.IC22"; ++j)
            if (d[18+j] != (uint8_t)"\\_SB.IC22"[j])
                return -1;
    }
    return 0;
}
