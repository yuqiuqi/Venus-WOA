#ifndef VENUS_RTC_H
#define VENUS_RTC_H
#include <stddef.h>
#include <stdint.h>

/* One copied little-endian EFI_TIME record. Caller supplies a readable span.
 * 1 matches the pinned Mu calendar profile, 0 rejects. No clock access. */
int venus_efi_calendar(const uint8_t *p, size_t bytes);
#endif
