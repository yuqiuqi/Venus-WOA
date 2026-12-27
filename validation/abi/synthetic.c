/* Offline compiler experiment only. No installed-header claim. */
#if !defined(_WIN64) || !defined(_M_ARM64) || defined(_M_ARM64EC)
#error venus:plain_windows_arm64_required
#endif
#include "../../platform_checks/mask/layout.c"
#include "../../platform_checks/wait/layout.c"
#include "../../platform_checks/satellite/layout.c"

#define VALUE(installed, probe) (probe)
#define SYMBOL venus_synthetic_layout
#include "emit.inc"
