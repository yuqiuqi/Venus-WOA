#include <stddef.h>
#include <stdint.h>
#include "cases.inc"

int venus_revision_compare(const uint8_t *, size_t, const uint8_t *, size_t);

int main(void)
{
    if (venus_revision_compare(NULL, sizeof legacy, patch, 4) ||
        venus_revision_compare(NULL, 0, patch, 4) ||
        venus_revision_compare(legacy, SIZE_MAX, patch, 4) ||
        venus_revision_compare(legacy, sizeof legacy, NULL, 4) ||
        venus_revision_compare(modern, sizeof modern, patch, SIZE_MAX) ||
        venus_revision_compare(modern, sizeof modern, patch, 0) ||
        venus_revision_compare(legacy, sizeof legacy, NULL, 0) ||
        venus_revision_compare(modern, sizeof modern, NULL, 0) != 2)
        return 1;
    for (size_t i = 0; i < sizeof cases / sizeof cases[0]; ++i) {
        if (venus_revision_compare(cases[i].compat, cases[i].n,
                                   cases[i].id, cases[i].m) != cases[i].expected)
            return 2;
    }
    return 0;
}
