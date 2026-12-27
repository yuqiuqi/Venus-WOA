#include <stddef.h>
#include <stdint.h>

int venus_gpio_domain(const uint8_t *, size_t);

/* Only the shapes used for the two repeated in-range pin numbers.
 * The domain helper validates the fixed lengths and controller string. */
static int supported(const uint8_t *p, size_t n)
{
    int domain = venus_gpio_domain(p, n);
    if (domain < 0 || (domain & 3) || p[16] != 0 || p[8] || p[10] || p[11])
        return 0;
    if (p[4] == 0)
        return p[7] == 13 && p[9] == 1 && p[12] == 136 && p[13] == 19;
    return (p[7] == 0 || p[7] == 8) && (p[9] == 1 || p[9] == 3) && !p[12] && !p[13];
}

/* Each pointer must identify a readable span of the stated size. */
int venus_gpio_pair(const uint8_t *a, size_t na, const uint8_t *b, size_t nb)
{
    if (!supported(a, na) || !supported(b, nb))
        return -1;
    if (a[23] != b[23] || a[24] != b[24])
        return 0;
    unsigned sa = a[7] & 8, sb = b[7] & 8;
    int flags = 1;
    if (a[4] != b[4])
        flags |= 2;
    if (!sa || !sb)
        flags |= 4;
    if (a[9] != b[9])
        flags |= 8;
    if (na == 36 || nb == 36)
        flags |= 16;
    if (sa != sb)
        flags |= 32;
    return flags;
}
