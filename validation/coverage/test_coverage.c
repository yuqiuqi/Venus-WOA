#include "coverage.h"

static const struct {
    venus_span query;
    size_t count;
    venus_span rows[64];
    int expected;
} cases[] = {
#include "frames.inc"
};

int main(void)
{
    venus_span full[65];
    for (size_t i = 0; i < 65; ++i)
        full[i] = (venus_span){i, 1};

    venus_span query = {0, 64};
    if (venus_coverage(query, NULL, 1) != -1 ||
        venus_coverage(query, full, 65) != -1 ||
        venus_coverage(query, full, SIZE_MAX) != -1 ||
        venus_coverage(query, NULL, 0) != 1 ||
        venus_coverage(query, full, 64) != 2)
        return 1;

    full[63].length = 0;
    if (venus_coverage(full[0], full, 64) != -1)
        return 2;

    for (size_t i = 0; i < sizeof cases / sizeof *cases; ++i)
        if (venus_coverage(cases[i].query, cases[i].rows, cases[i].count)
            != cases[i].expected)
            return 3;
    return 0;
}
