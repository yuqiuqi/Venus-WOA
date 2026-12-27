/* Compile-only probe with a separately authorized matching WDK.
 * No registration, entry point, device creation or installation. */
#if !defined(_WIN64) || !defined(_M_ARM64) || defined(_M_ARM64EC)
#error venus:plain_windows_arm64_required
#endif
#include <ntddk.h>
#include <vhf.h>
#define VENUS_FINISH VhfAsyncOperationComplete
#include "feature.inc"
