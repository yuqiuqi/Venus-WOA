/* Additional declarations for the reviewed dependency snapshot only. */
#ifndef VENUS_REQUIREMENTS_H
#define VENUS_REQUIREMENTS_H
#include "venus_offline.h"

int venus_battery_shape(unsigned, unsigned, const uint8_t *, size_t);
int venus_camp_compare(const uint8_t *, size_t);
int venus_gpi_observation(unsigned, unsigned, uint32_t, uint32_t, uint32_t);

#endif
