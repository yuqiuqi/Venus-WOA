#include "coverage.h"

static int valid(venus_span span)
{
    return span.length != 0 && span.length - 1 <= UINT64_MAX - span.base;
}

static uint64_t last(venus_span span)
{
    return span.base + (span.length - 1);
}

int venus_coverage(venus_span query, const venus_span *rows, size_t count)
{
    if (!valid(query) || count > 64 || (!rows && count))
        return -1;
    for (size_t i = 0; i < count; ++i)
        if (!valid(rows[i]))
            return -1;

    int result = 0;
    uint64_t cursor = query.base;
    for (;;) {
        uint64_t end = last(query);
        unsigned depth = 0;
        for (size_t i = 0; i < count; ++i) {
            venus_span row = rows[i];
            if (row.base > cursor) {
                if (row.base <= end)
                    end = row.base - 1;
            } else if (last(row) >= cursor) {
                ++depth;
                if (last(row) < end)
                    end = last(row);
            }
        }
        result |= depth == 0 ? 1 : depth == 1 ? 2 : 4;
        if (end == last(query))
            return result;
        cursor = end + 1;
    }
}
