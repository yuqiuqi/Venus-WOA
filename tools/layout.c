/* Give the pure helper an external symbol for cross-target inspection. */
#include "layout.h"
#include <stddef.h>

_Static_assert(sizeof(struct mode) == 24 && offsetof(struct mode, capacity) == 16,
               "unexpected input layout");
_Static_assert(sizeof(struct layout) == 24 && offsetof(struct layout, red) == 16,
               "unexpected output layout");

int venus_check(struct mode m, struct layout *out)
{
    return venus_layout(m, out);
}
