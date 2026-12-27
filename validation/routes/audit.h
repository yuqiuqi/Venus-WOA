#ifndef VENUS_ROUTE_AUDIT_H
#define VENUS_ROUTE_AUDIT_H
#include <stddef.h>
#include <stdint.h>

/* Host-order observations from one independently identified SMMU scope.
 * Component labels are local: 1 UFS0, 2 SDC2. A DT stream label may
 * additionally be 3 for any other client. Include disabled declarations.
 * The caller supplies complete, stable, readable detached arrays. */
struct venus_route {
    uint32_t component, input, count, output, reference, flags;
};
struct venus_stream {
    uint32_t label, id, mask;
};

/* Return -1 outside the profile. Otherwise four nibbles from least to
 * most significant, keyed by UFS inputs 0/1 then SD inputs 0/1.
 * 0 no hit, 1..3 sole matching tuple's label, 4 multiple tuples.
 * A numerical hit implies neither ownership nor an active mapping. */
int venus_route_hits(const struct venus_route *routes, size_t total,
                     const struct venus_stream *streams, size_t n);
#endif
