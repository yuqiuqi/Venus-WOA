/* Synthetic compiler probe, no Windows header or device operation. */
#include <stddef.h>

struct wait_fields {
    unsigned long ms, lower, upper;
};

_Static_assert(sizeof(struct wait_fields) == 12, "extent");
_Static_assert(offsetof(struct wait_fields, lower) == 4, "lower");
_Static_assert(offsetof(struct wait_fields, upper) == 8, "upper");

const struct wait_fields venus_wait_layout[] = {
    {0x11223344UL, 0x01234567UL, 0x89abcdefUL},
    {429496UL * 10000, 429497UL * 10000, sizeof(unsigned long)}
};
