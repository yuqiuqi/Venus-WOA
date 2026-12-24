#include <ntddk.h>

DRIVER_INITIALIZE DriverEntry;

_Use_decl_annotations_
NTSTATUS DriverEntry(PDRIVER_OBJECT object, PUNICODE_STRING path)
{
    UNREFERENCED_PARAMETER(object);
    UNREFERENCED_PARAMETER(path);
    return STATUS_NOT_SUPPORTED;
}
