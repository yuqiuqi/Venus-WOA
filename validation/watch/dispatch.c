/* Host-only observations. Integer tokens are deliberately not a firmware ABI. */
#include <stdint.h>
#include <stddef.h>
#define VOID void
#define EFIAPI
#define IN
#define DEBUG(x) ((void)0)
#define REPORT_STATUS_CODE(...) (events = events * 10 + 1)
typedef uint64_t UINT64;
typedef int EFI_STATUS;
typedef int EFI_EVENT;
typedef int EFI_WATCHDOG_TIMER_ARCH_PROTOCOL;
enum { EFI_SUCCESS, EFI_INVALID_PARAMETER, Failure, TimerRelative, TimerCancel,
       EfiResetCold, EFI_TIMEOUT };
static unsigned events, calls;
static int result, kind, seen_event;
static UINT64 argument, delay, observed, mWatchdogTimerPeriod;
static EFI_EVENT mWatchdogTimerEvent = 41;
static void (*mWatchdogTimerNotifyFunction)(UINT64);

static int record_timer(int event, int mode, UINT64 value) {
    ++calls;
    seen_event = event;
    kind = mode;
    delay = value;
    observed = mWatchdogTimerPeriod;
    return result;
}

static void record_request(int type, int status, int size, void *data) {
    events = events * 10 + ((type == EfiResetCold && status == EFI_TIMEOUT &&
                             !size && !data) ? 3 : 9);
}

static void record_argument(UINT64 value) {
    events = events * 10 + 2;
    argument = value;
}

static struct { int (*SetTimer)(int, int, UINT64); } boot = {record_timer}, *gBS = &boot;
static struct { void (*ResetSystem)(int, int, int, void *); } rt = {record_request}, *gRT = &rt;
#include "selected.inc"

int main(void) {
    UINT64 readback;
    const UINT64 samples[] = {3000000000ULL, 0, 1, 0x100000001ULL, UINT64_MAX};
    if (WatchdogTimerDriverGetTimerPeriod(NULL, NULL) != EFI_INVALID_PARAMETER) return 1;
    for (unsigned i = 0; i < sizeof samples / sizeof samples[0]; ++i) {
        UINT64 period = samples[i];
        for (unsigned fault = 0; fault < 2; ++fault) {
            result = fault ? Failure : EFI_SUCCESS;
            calls = 0;
            mWatchdogTimerPeriod = ~period;
            if (WatchdogTimerDriverSetTimerPeriod(NULL, period) != result) return 2;
            if (calls != 1 || seen_event != 41 || delay != period ||
                kind != (period ? TimerRelative : TimerCancel)) return 3;
            if (observed != period) return 4;
            readback = ~period;
            if (WatchdogTimerDriverGetTimerPeriod(NULL, &readback) != EFI_SUCCESS ||
                readback != period) return 5;
            if (fault || !period) continue;
            for (unsigned handler = 0; handler < 2; ++handler) {
                events = 0;
                argument = ~period;
                mWatchdogTimerNotifyFunction = handler ? record_argument : NULL;
                WatchdogTimerDriverExpires(41, NULL);
                if (events != (handler ? 123u : 13u)) return 6;
                if (argument != (handler ? period : ~period)) return 7;
                if (mWatchdogTimerPeriod != period) return 8;
            }
        }
    }
    return 0;
}
