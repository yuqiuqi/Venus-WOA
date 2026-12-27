#ifndef VENUS_LOCATION_H
#define VENUS_LOCATION_H
#include <stddef.h>
#include <stdint.h>

/* Readable detached ACPI revision 2 _PLD buffer only, no AML.
 * Return -1 for unsupported shape, size, revision, rotation, panel or
 * reserved nibble. Difference bits 0..6 denote user visible, lid, panel,
 * shape, rotation, vertical offset and horizontal offset versus SEN2.
 * Zero is only selected-field agreement. No sensor axis inference. */
int venus_location(const uint8_t *p, size_t n);
#endif
