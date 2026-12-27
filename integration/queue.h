#ifndef VENUS_QUEUE_H
#define VENUS_QUEUE_H
#include "delivery.h"
#include "fifo.h"

/* Serialized detached simulation. Start zeroed at trusted idle. Own all
 * storage through teardown. Never edit/import state. Use only venus_ready,
 * venus_return and venus_gap directly on d. Only venus_next may stage.
 * Stop permanently on any error, gap, ambiguity or lost continuity. */
struct venus_queue {
    struct venus_delivery d;
    uint8_t events[256];
    uint16_t end[32];
    unsigned count, cursor;
};

/* Accept one complete synthetic drain, with externally established frame
 * ends (bit i marks event i as last in a frame). Use stable disjoint spans
 * per fifo.h. Only enqueue between submissions with no unstaged frames.
 * Zero on success, -1 on failure. Scratch bytes unspecified on error. */
int venus_enqueue(struct venus_queue *q, struct venus_read head,
                  struct venus_read tail, uint32_t cuts);

/* Reserve one simulated call for the next queued frame. Require readiness.
 * Same result and packet lifetime rules as venus_stage. */
int venus_next(struct venus_queue *q);
#endif
