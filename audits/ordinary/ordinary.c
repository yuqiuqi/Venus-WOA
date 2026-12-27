/* Read-only predicate for a complete, synthetic connector observation. */
#include <stddef.h>
#include <stdint.h>

int venus_ordinary_observation(const uint32_t *v, size_t count)
{
    if (!v || count != 8)
        return -1;
    const uint32_t ui = v[0], cap = v[1], flags = v[2], seen = v[3];
    const uint32_t deferred = v[4], drm = v[5], mi = v[6], argument = v[7];
    if (ui > 2047 || cap > 2047 || flags > 63)
        return 0;

    if (!(flags & 8) && (flags & 48))
        return !seen && !deferred && !drm && !mi && !argument;

    const uint32_t value = (flags & 7) ? 0 : ui;
    const uint32_t bounded = value > cap ? cap : value;
    const uint32_t level = bounded && bounded < 4 ? 4 : bounded;
    if (flags & 8)
        return seen == 1 && deferred == level && !drm && !mi && !argument;
    const uint32_t expected = 4 | 8 | (bounded != 0 ? 2 : 0);
    return seen == expected && !deferred && drm == bounded &&
           mi == bounded && argument == level;
}
