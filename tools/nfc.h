#ifndef VENUS_NFC_H
#define VENUS_NFC_H
#include <stddef.h>
#include <stdint.h>

/* Compare one bounded resource buffer from a known NFCD slot.
 * Slots 0..3 correspond to _CRS, NFCS, NFCP and NFCF respectively.
 * One means exact descriptor agreement only. No ownership or enablement. */
int venus_nfc_matches(unsigned slot, const uint8_t *p, size_t size);
#endif
