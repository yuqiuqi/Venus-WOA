#include "gamut.h"

struct point { int64_t x, y; };

static int64_t read_cell(const uint8_t *p)
{
    return ((uint32_t)p[0] << 24) | ((uint32_t)p[1] << 16) |
           ((uint32_t)p[2] << 8) | p[3];
}

static struct point point_at(const uint8_t *p)
{
    struct point value = {read_cell(p), read_cell(p + 4)};
    return value;
}

static uint64_t magnitude(int64_t delta)
{
    /* Each difference is in [-UINT32_MAX, UINT32_MAX]. */
    return (uint64_t)(delta < 0 ? -delta : delta);
}

static int side(struct point a, struct point b, struct point w)
{
    int64_t dx = b.x - a.x, dy = b.y - a.y;
    int64_t x = w.x - a.x, y = w.y - a.y;
    /* Compare signed products without forming a signed 64-bit determinant.
     * Both magnitudes fit in uint64_t. Zero has no negative sign. */
    uint64_t left = magnitude(dx) * magnitude(y);
    uint64_t right = magnitude(dy) * magnitude(x);
    int neg_left = left != 0 && ((dx < 0) != (y < 0));
    int neg_right = right != 0 && ((dy < 0) != (x < 0));
    if (neg_left != neg_right)
        return neg_left ? -1 : 1;
    int order = (left > right) - (left < right);
    return neg_left ? -order : order;
}

int venus_white_inside(const uint8_t *data, size_t bytes)
{
    if (!data || bytes != 32)
        return -1;
    struct point white = point_at(data);
    struct point red = point_at(data + 8);
    struct point green = point_at(data + 16);
    struct point blue = point_at(data + 24);
    int first = side(red, green, white);
    return first != 0 && first == side(green, blue, white) &&
           first == side(blue, red, white);
}
