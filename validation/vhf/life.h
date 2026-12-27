#ifndef VENUS_LIFE_H
#define VENUS_LIFE_H
#include <stddef.h>
#include <stdint.h>

/* Passive local trace, after synthetic creation with cleanup registered.
 * 1..64 host-order words. Low byte per enum. High byte zero except on
 * submit/returned and feature/completed pairs, numbered separately from 1.
 * Only successful calls, synchronous passive deletion and no lost events.
 * Return 1 for closed trace, 0 for possible prefix, -1 for rejection.
 * Never authorizes an operation, resource release or reuse. */
enum venus_observation {
    LIFE_START = 1, LIFE_STARTED, LIFE_READY, LIFE_SUBMIT, LIFE_RETURNED,
    LIFE_FEATURE, LIFE_COMPLETED, LIFE_DELETE_WAIT, LIFE_CLEANED, LIFE_DELETED
};
int venus_life(const uint16_t *events, size_t count);
#endif
