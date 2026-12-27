#include "audit.h"

static const struct {
    struct venus_route routes[4];
    struct venus_stream streams[128];
    size_t n;
    int result;
} cases[] = {
#include "cases.inc"
};

int main(void)
{
    const struct venus_route *r = cases[0].routes;
    const struct venus_stream *s = cases[0].streams;
    if (venus_route_hits(NULL, 4, s, 2) != -1 || venus_route_hits(r, 4, NULL, 2) != -1)
        return 1;
    static struct venus_stream oversized[129];
    for (size_t i = 0; i < 129; ++i) {
        oversized[i].label = 2;
        oversized[i].mask = 65535;
    }
    if (venus_route_hits(r, 3, s, 2) != -1 || venus_route_hits(r, 5, s, 2) != -1 ||
        venus_route_hits(r, SIZE_MAX, s, 2) != -1 || venus_route_hits(r, 4, s, 0) != -1 ||
        venus_route_hits(r, 4, oversized, 129) != -1 || venus_route_hits(r, 4, s, SIZE_MAX) != -1)
        return 2;
    for (size_t i = 0; i < sizeof cases / sizeof cases[0]; ++i)
        if (venus_route_hits(cases[i].routes, 4, cases[i].streams, cases[i].n) != cases[i].result)
            return 3;
    return venus_route_hits(r, 4, oversized, 128) == 0x4444 ? 0 : 4;
}
