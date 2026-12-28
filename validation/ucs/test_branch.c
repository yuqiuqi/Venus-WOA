#include <stdint.h>
#include <stddef.h>

int venus_ucs_branch(const char *, size_t, uint32_t, const char *, size_t, const uint8_t *, size_t);
#include "cases.inc"

int main(void)
{
    const char *q = "QRD08350", *r = "QRDR8350";
    if (venus_ucs_branch(NULL,8,3,r,8,pair,56) != -1 ||
        venus_ucs_branch(q,8,3,NULL,8,pair,56) != -1 ||
        venus_ucs_branch(q,8,3,r,8,NULL,56) != -1 ||
        venus_ucs_branch(q,8,3,r,8,pair,SIZE_MAX) != -1 ||
        venus_ucs_branch(q,8,2,q,8,NULL,56) != -1 ||
        venus_ucs_branch(q,9,3,r,8,pair,56) != -1 ||
        venus_ucs_branch(q,8,3,r,7,pair,56) != -1 ||
        venus_ucs_branch(q,7,3,r,8,pair,56) != -1 ||
        venus_ucs_branch(q,8,3,r,9,pair,56) != -1 ||
        venus_ucs_branch(q,8,2,q,8,pair,0) != -1)
        return 1;
    for (size_t i = 0; i < sizeof rows / sizeof rows[0]; ++i)
        if (venus_ucs_branch(rows[i].platform,8,rows[i].value,rows[i].sub,8,
                             rows[i].size ? pair : NULL,rows[i].size) != rows[i].expected)
            return 2;
    for (size_t i = 0; i < 56; ++i) {
        uint8_t saved = pair[i];
        for (unsigned v = 0; v < 256; ++v) {
            pair[i] = (uint8_t)v;
            if (venus_ucs_branch(q,8,3,r,8,pair,56) != (v == saved ? 0 : -1))
                return 3;
        }
        pair[i] = saved;
    }
    return 0;
}
