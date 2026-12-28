/* Compile-only check against an independently installed native ARM64 SDK. */
#include <stddef.h>
#include <windows.h>
#include <winioctl.h>

#if !defined(_WIN64) || !defined(_M_ARM64) || defined(_M_ARM64EC)
#error Native ARM64 target required
#endif

#define CHECK(T, F, N) _Static_assert(offsetof(T, F) == N, #F)
#define D(F, N) CHECK(DRIVE_LAYOUT_INFORMATION_EX, F, N)
#define P(F, N) CHECK(PARTITION_INFORMATION_EX, F, N)
_Static_assert(PARTITION_STYLE_GPT == 1, "GPT");
_Static_assert(sizeof(DRIVE_LAYOUT_INFORMATION_EX) == 192, "layout");
_Static_assert(sizeof(PARTITION_INFORMATION_EX) == 144, "entry");
_Static_assert(sizeof(((PARTITION_INFORMATION_GPT *)0)->Name) == 72, "name");
D(PartitionStyle, 0);
D(PartitionCount, 4);
D(Gpt.DiskId, 8);
D(Gpt.StartingUsableOffset, 24);
D(Gpt.UsableLength, 32);
D(Gpt.MaxPartitionCount, 40);
D(PartitionEntry, 48);
P(PartitionStyle, 0);
P(StartingOffset, 8);
P(PartitionLength, 16);
P(PartitionNumber, 24);
P(RewritePartition, 28);
P(Gpt.PartitionType, 32);
P(Gpt.PartitionId, 48);
P(Gpt.Attributes, 64);
P(Gpt.Name, 72);
