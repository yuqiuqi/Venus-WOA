#ifndef VENUS_CHECKED_STAGE_H
#define VENUS_CHECKED_STAGE_H
#include "delivery.h"

/* Alternative to venus_stage for a standalone, serialized delivery model.
 * All delivery.h and contact_frame.h lifetime, continuity and disjointness
 * requirements apply. Never call on an embedded queue or pump. READY must
 * have matching accepted and candidate contacts. Divergence stops the
 * session. A return of zero reserves one packet without accepting it. */
int venus_stage_checked(struct venus_delivery *d, const uint8_t *events, size_t bytes);
#endif
