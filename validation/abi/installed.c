/* Compile only with a licensed, installed desktop SDK and matching WDK. */
#if !defined(_WIN64) || !defined(_M_ARM64) || defined(_M_ARM64EC)
#error venus:plain_windows_arm64_required
#endif
#include <stddef.h>
#include <windows.h>
#include <winternl.h>
#include <winioctl.h>
#include <acpiioct.h>
#include <poclass.h>
#include <gnssdriver.h>

#define VALUE(installed, probe) (installed)
#define SYMBOL venus_installed_layout
#include "emit.inc"
