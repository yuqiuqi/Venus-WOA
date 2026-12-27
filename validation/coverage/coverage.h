#ifndef VENUS_COVERAGE_H
#define VENUS_COVERAGE_H
#include <stddef.h>
#include <stdint.h>

typedef struct {
    uint64_t base;
    uint64_t length;
} venus_span;

/* Detached numeric ranges only. Supply count stable readable rows (0..64).
 * NULL is allowed only for zero rows. Return -1 for invalid shape, empty
 * spans or an unrepresentable final byte. Otherwise OR the classes present
 * anywhere in query: 1 uncovered, 2 exactly one row, 4 multiple rows.
 * Counts include duplicates. No class grants ownership or access. */
int venus_coverage(venus_span query, const venus_span *rows, size_t count);
#endif
