#ifndef VENUS_PUMP_H
#define VENUS_PUMP_H
#if defined(VENUS_PUMP_MODEL)
#include "model.h"
#else
#if !defined(_WIN64) || !defined(_M_ARM64) || defined(_M_ARM64EC)
#error venus:plain_windows_arm64_required
#endif
#include <ntddk.h>
#include <vhf.h>
#endif
#include "../../integration/queue.h"

/* Detached serialized simulation only. Start zeroed, never move or
 * reuse. Do not edit members or call nested queue functions directly.
 * Only a return of 1 reserves a new simulated transfer. Zero waits.
 * -1 is terminal. Keep storage alive through independent teardown. */
struct venus_pump {
    struct venus_queue queue;
    HID_XFER_PACKET transfer;
};

int venus_pump_ready(struct venus_pump *p);
int venus_pump_load(struct venus_pump *p, struct venus_read head,
                    struct venus_read tail, uint32_t cuts);
int venus_pump_result(struct venus_pump *p, uint32_t serial, uint32_t status);
int venus_pump_gap(struct venus_pump *p);
#endif
