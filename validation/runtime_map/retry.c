/* Pure Linux test. All service interfaces point to local counters or RAM. */
#include "record.c"
#define EFIAPI
#define IN
#define TRUE 1
#define FALSE 0
#define EFI_ERROR(x) ((x) != 0)
#define DEBUG(x) ((void)0)
#define REPORT_STATUS_CODE(...) ((void)0)
#define ASSERT(x) do { if (!(x)) bad = 1; } while (0)
typedef uint64_t UINTN;
typedef int EFI_STATUS;
typedef void *EFI_HANDLE;
enum { EFI_SUCCESS, EFI_INVALID_PARAMETER, EfiACPIReclaimMemory = 9,
       EfiACPIMemoryNVS, EfiMaxMemoryType = 16 };
typedef struct node { struct node *ForwardLink; } LIST_ENTRY;
typedef struct { LIST_ENTRY Link; unsigned Type; UINTN Start, End; } MEMORY_MAP;
#define CR(p, t, field, signature) ((t *)(p))
static LIST_ENTRY gMemoryMap;
static struct { int Runtime; } mMemoryTypeStatistics[16] = {
    [5] = {1}, [6] = {1}, [13] = {1}
};
static const UINTN mMemoryMapKey = 12;
static UINTN granule;
#define RUNTIME_PAGE_ALLOCATION_GRANULARITY granule
static int mExitBootServicesCalled, gMemoryMapTerminated, bad;
static volatile int timer_error;
static unsigned trace;
static int gEfiEventBeforeExitBootServicesGuid = 1, gEventExitBootServicesFailedGuid = 5,
           gEfiEventExitBootServicesGuid = 6;
static void CoreNotifySignalList(int *group) { trace = trace * 10 + *group; }
static void CoreAcquireMemoryLock(void) { trace = trace * 10 + 3; }
static void CoreReleaseMemoryLock(void) { trace = trace * 10 + 4; }
static int request(void *self, UINTN value) {
    if (!self || value) bad = 1;
    trace = trace * 10 + 2;
    return timer_error;
}
static struct { int (*SetTimerPeriod)(void *, UINTN); } timer = {request}, *gTimer = &timer;
static void noop(void *self) { (void)self; }
static struct { void (*DisableInterrupt)(void *); } cpu = {noop}, *gCpu = &cpu;
static struct { int AtRuntime; } state, *gRuntime = &state;
static struct {
    int Hdr;
    void *BootServices, *ConIn, *ConsoleInHandle, *ConOut, *ConsoleOutHandle;
    void *StdErr, *StandardErrorHandle;
} table, *gDxeCoreST = &table;
typedef unsigned EFI_BOOT_SERVICES;
static EFI_BOOT_SERVICES scratch, *gBS;
#define ZeroMem(p,n) (*(p) = 0)
#define CalculateEfiHdrCrc(p) ((void)0)
#define SaveAndSetDebugTimerInterrupt(x) ((void)0)
#define MemoryProtectionExitBootServicesCallback() ((void)0)
#include "selected.inc"

static int scenario(unsigned type, UINTN start, UINTN pages, int stale) {
    uint64_t raw[6] = {type, start, 0, pages, 0, 0};
    int flags = venus_runtime_record((const uint8_t *)raw, sizeof raw, 1);
    if (flags < 0) return 1;
    int conflict = granule == 65536 && (flags & 1) && (flags & 12);
    static MEMORY_MAP entry;
    entry = (MEMORY_MAP){{&gMemoryMap}, type, start, start + pages * 4096 - 1};
    gMemoryMap.ForwardLink = &entry.Link;
    gBS = &scratch;
    mExitBootServicesCalled = gMemoryMapTerminated = state.AtRuntime = 0;
    for (unsigned attempt = 0; attempt < 2; ++attempt) {
        int reject = conflict || (!attempt && stale);
        trace = 0;
        int result = CoreExitBootServices(NULL, !attempt && stale ? 11 : 12);
        if (result != (reject ? EFI_INVALID_PARAMETER : EFI_SUCCESS)) return 2;
        unsigned prefix = attempt ? 234u : 1234u;
        if (bad || trace != 10 * prefix + (reject ? 5u : 6u)) return 3;
        if (gMemoryMapTerminated != !reject || state.AtRuntime != !reject ||
            (gBS == NULL) != !reject) return 4;
        if (!reject) break;
    }
    return 0;
}

int main(void) {
    for (granule = 4096; granule <= 65536; granule *= 16)
        for (timer_error = 0; timer_error <= 1; ++timer_error)
            for (int stale = 0; stale <= 1; ++stale)
                for (unsigned type = 0; type < 16; ++type)
                    for (unsigned page = 0; page < 16; ++page)
                        for (unsigned length = 1; length <= 16; ++length) {
                            int rc = scenario(type, 0x9fff0000ULL + 4096 * page, length, stale);
                            if (rc) return rc;
                        }
    return 0;
}
