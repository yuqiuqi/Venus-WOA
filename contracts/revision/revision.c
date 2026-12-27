#include <stddef.h>
#include <stdint.h>

static int same(const uint8_t *input, const char *text, size_t n)
{
    for (size_t i = 0; i < n; ++i)
        if (input[i] != (uint8_t)text[i])
            return 0;
    return 1;
}

/* Exact DT property bytes, including string terminators. Return 1 or 2 for
 * patch 0 or 1 respectively. Zero means no consistent in-scope evidence. */
int venus_revision_compare(const uint8_t *compat, size_t n, const uint8_t *id, size_t m)
{
    static const char legacy[] = "qcom,kgsl-3d0";
    static const char modern[] = "qcom,adreno-660.1\0qcom,adreno";
    if (!compat)
        return 0;
    int current = n == sizeof modern && same(compat, modern, sizeof modern);
    if (!current && !(n == sizeof legacy && same(compat, legacy, sizeof legacy)))
        return 0;
    if (!id)
        return current && m == 0 ? 2 : 0;
    if (m != 4 || id[0] != 6 || id[1] != 6 || id[2] != 0 || id[3] > 1)
        return 0;
    if (current && id[3] == 0)
        return 0;
    return 1 + id[3];
}
