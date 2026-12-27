#ifndef VENUS_EXPANDED_H
#define VENUS_EXPANDED_H
#include "requirements.h"

int venus_battery_history(const uint8_t *, size_t, const uint64_t *, size_t,
                          const uint8_t *, size_t);
int venus_dsi_ranges(const uint32_t *, size_t);
int venus_winusb_profile(const uint8_t *, size_t, unsigned);

#endif
