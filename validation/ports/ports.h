#ifndef VENUS_PORTS_H
#define VENUS_PORTS_H
#include <stddef.h>
#include <stdint.h>

/* Stable, readable detached copies only. Compare PORT before UPAN, synthetic
 * PBUF and USBC after USBR, with the two numeric notification arguments.
 * Returns -1 for invalid shape or bank. Mismatch bits in ascending order
 * cover INFO, UPDT, bank 0, bank 1, UCS0 and CFSA. Excludes both SVS spans
 * (9..16 and 24..31). Zero cannot establish event validity or freshness. */
int venus_port_diff(const uint8_t *prior, size_t prior_n,
                    const uint8_t *event, size_t event_n,
                    const uint8_t *after, size_t after_n,
                    uint32_t ucs, uint32_t cfsa);
#endif
