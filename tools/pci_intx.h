#ifndef VENUS_PCI_INTX_H
#define VENUS_PCI_INTX_H
#include <stddef.h>
#include <stdint.h>

/* One readable five-row DT interrupt-map, verified GIC phandle and zero-based
 * ACPI pin. Return a numeric GIC ID or -1 on shape/range error. The caller
 * verifies topology, mask, names, controller and equality to the ACPI route. */
int venus_pci_intx(const uint8_t *map, size_t bytes, uint32_t parent, uint32_t pin);
#endif
