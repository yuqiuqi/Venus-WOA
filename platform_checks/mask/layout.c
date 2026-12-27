/* Synthetic Windows-target ABI probe. Uses only compiler-provided C types. */
#include <stddef.h>

struct sample {
    unsigned long signature, size, count;
    unsigned short type, length;
    union {
        unsigned long scalar;
        unsigned char bytes[1];
    } payload;
};

_Static_assert(sizeof(struct sample) == 20, "extent");
_Static_assert(offsetof(struct sample, type) == 12, "argument");
_Static_assert(offsetof(struct sample, length) == 14, "length");
_Static_assert(offsetof(struct sample, payload) == 16, "data");

const struct sample venus_layout = {'BoeA', 20, 1, 2, 1, {3}};
