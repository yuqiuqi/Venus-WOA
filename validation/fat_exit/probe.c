/* Detached source experiment. Tokens and fields have no firmware ABI. */
#include <stddef.h>
#include <stdint.h>

#define IN
#define VOID void
#define STATIC static
#define EFIAPI
#define DEBUG(x) record_debug x
#define EFI_ERROR(x) ((x) != EFI_SUCCESS)
#define LShiftU64(a,b) ((uint64_t)(a) << (b))
typedef int EFI_STATUS, EFI_EVENT, IO_MODE, FAT_TASK, CACHE_DATA_TYPE;
typedef uint64_t UINT64;
typedef uint8_t UINT8;
typedef size_t UINTN;
typedef struct { unsigned char token; } FAT_INFO_SECTOR;
enum { FALSE, TRUE, ReadDisk, WriteDisk, WriteFat, Fat12, Fat32, FAT_VOLUME_SIGNATURE };
enum { EFI_SUCCESS, Fault };
enum { CacheFat, CacheData, CacheMaxType };
typedef struct {
    unsigned Dirty, RealSize, PageNo;
} CACHE_TAG;
typedef struct {
    unsigned Dirty, GroupMask, PageAlignment, BaseAddress, LimitAddress;
    unsigned char *CacheBase;
    CACHE_TAG CacheTag[1];
} DISK_CACHE;
typedef struct Block Block;
struct Block { int (*FlushBlocks)(Block *); };
typedef struct {
    unsigned Signature, Valid, ReadOnly, DiskError, CachingDisabled;
    unsigned FreeInfoValid, FreeInfoPos, FatDirty, FatType, NotDirtyValue;
    unsigned NumFats, FatSize;
    FAT_INFO_SECTOR FatInfoSector;
    DISK_CACHE DiskCache[2];
    Block *BlockIo;
} FAT_VOLUME;

enum { DEBUG_WARN, DEBUG_ERROR, DEBUG_INFO };
static unsigned events, busy, fail, bad, held, warnings, errors;
/* Ignore all format arguments. Flag any unexpected level. */
#define record_debug(level,...) ((level) == DEBUG_ERROR ? ++errors : (level) == DEBUG_WARN ? ++warnings : ++bad)
static unsigned char page[2];
static FAT_VOLUME v;

/* Trace digits distinguish lock, hint, marker, copies, data, flush, unlock. */
static int emit(unsigned event) {
    if (event != 1 && (!held || v.CachingDisabled)) bad = 1;
    events = events * 10 + event;
    return event == fail ? Fault : EFI_SUCCESS;
}
static int FatAcquireLockOrFail(void) {
    emit(1);
    held = !busy;
    return busy ? Fault : EFI_SUCCESS;
}
static void FatReleaseLock(void) {
    if (!held || !v.CachingDisabled) bad = 1;
    events = events * 10 + 8;
    held = 0;
}
static int FatDiskIo(FAT_VOLUME *p, int mode, unsigned pos, size_t len,
                     FAT_INFO_SECTOR *buf, FAT_TASK *task) {
    if (p != &v || mode != WriteDisk || pos != 1 || len != sizeof *buf ||
        buf != &v.FatInfoSector || task || !v.FatDirty) bad = 1;
    return emit(2);
}
static int FatAccessVolumeDirty(FAT_VOLUME *p, int mode, unsigned *token) {
    if (p != &v || mode != WriteFat || token != &v.NotDirtyValue || v.FatDirty) bad = 1;
    return emit(3);
}
static int CacheFatDiskIo(CACHE_TAG *tag, int kind, FAT_VOLUME *p, int mode,
                          UINT64 offset, UINTN len, void *data, FAT_TASK *task) {
    if (mode != WriteDisk || len != 1 || task || p != &v ||
        tag != v.DiskCache[kind].CacheTag || data != page + kind) bad = 1;
    if (kind == CacheData && offset == 70) return emit(6);
    if (kind == CacheFat && offset == 10) return emit(4);
    if (kind == CacheFat && offset == 30) return emit(5);
    bad = 1;
    return Fault;
}
static void ClearCacheTagDirtyState(CACHE_TAG *tag) { tag->Dirty = 0; }
static int flush(Block *b) {
    if (b != v.BlockIo) bad = 1;
    return emit(7);
}
#include "selected.inc"

/* Each case starts fresh. No retry and no backing medium. */
static int trial(unsigned guard, unsigned dirty, unsigned hint, unsigned pos,
                 unsigned copies, unsigned fault, unsigned trace,
                 unsigned metadata, unsigned fat, unsigned data) {
    static Block block = {flush};
    events = held = bad = warnings = errors = 0;
    busy = guard == 5;
    fail = fault;
    v.Signature = guard == 1 ? 0 : FAT_VOLUME_SIGNATURE;
    v.Valid = guard != 2;
    v.ReadOnly = guard == 3;
    v.DiskError = guard == 4;
    v.CachingDisabled = 0;
    v.FatDirty = dirty;
    v.FreeInfoValid = hint;
    v.FreeInfoPos = pos;
    v.FatType = Fat32;
    v.NumFats = copies;
    v.FatSize = 20;
    v.BlockIo = &block;
    for (unsigned i = 0; i < 2; ++i) {
        DISK_CACHE *cache = &v.DiskCache[i];
        cache->BaseAddress = i ? 70 : 10;
        cache->CacheBase = page + i;
        cache->Dirty = cache->CacheTag[0].Dirty = dirty;
        cache->CacheTag[0].RealSize = 1;
    }
    FatOnBeforeExitBootServices(0, guard == 6 ? NULL : &v);
    return warnings == busy && errors == (fail != 0) &&
           !bad && !held && events == trace && v.CachingDisabled == !guard &&
           v.FatDirty == metadata && v.DiskCache[0].Dirty == fat &&
           v.DiskCache[0].CacheTag[0].Dirty == fat && v.DiskCache[1].Dirty == data &&
           v.DiskCache[1].CacheTag[0].Dirty == data;
}

int main(void) {
    for (unsigned i = 1; i <= 6; ++i)
        if (!trial(i,1,1,1,2,0, i == 5 ? 1 : 0, 1,1,1)) return 41;
    if (!trial(0,0,1,1,2,0, 178, 0,0,0)) return 42;
    if (!trial(0,1,1,1,2,0, 12345678, 0,0,0)) return 43;
    if (!trial(0,1,0,1,2,0, 1345678, 0,0,0)) return 44;
    if (!trial(0,1,1,0,2,0, 1345678, 0,0,0)) return 45;
    if (!trial(0,1,1,1,1,0, 1234678, 0,0,0)) return 46;
    if (!trial(0,1,1,1,2,2, 128, 1,1,1)) return 47;
    if (!trial(0,1,1,1,2,3, 1238, 0,1,1)) return 48;
    if (!trial(0,1,1,1,2,7, 12345678, 0,0,0)) return 52;
    if (!trial(0,1,1,1,2,4, 12348, 0,1,1)) return 49;
    if (!trial(0,1,1,1,2,5, 123458, 0,1,1)) return 50;
    if (!trial(0,1,1,1,2,6, 1234568, 0,0,1)) return 51;
    return 0;
}
