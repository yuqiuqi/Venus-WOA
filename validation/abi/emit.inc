/* Compile-time checks and a fixed read-only sequence of little-endian words. */
#define FACT(label, installed, probe, expected) \
    _Static_assert(VALUE(installed, probe) == (expected), "venus:" #label);
#include "facts.inc"
#undef FACT

#pragma section(".vabi", read)
__declspec(allocate(".vabi")) const unsigned int SYMBOL[] = {
#define FACT(label, installed, probe, expected) (unsigned int)VALUE(installed, probe),
#include "facts.inc"
#undef FACT
};
_Static_assert(sizeof(SYMBOL) == 92, "venus:extent");
