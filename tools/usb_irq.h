#ifndef VENUS_USB_IRQ_H
#define VENUS_USB_IRQ_H
#include <stddef.h>
#include <stdint.h>

/* Caller supplies readable byte and GSI spans of the given sizes.
 * Narrow two- or five-slot profile only. Returns -1 on invalid input,
 * otherwise a positional mismatch mask. Never applies routing. */
int venus_usb_irq_diff(const uint8_t *data, size_t size,
                       const uint32_t *route, size_t count);
#endif
