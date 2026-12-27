/* Only for the normalized, two-byte synthetic maximum feature.
 * One fresh operation per invocation. Caller owns synchronization and
 * guarantees a valid writable span of the advertised size on acceptance.
 * No packet, buffer or handle access after the completion attempt. */
#include "../../integration/touch_packet.h"

_Static_assert(sizeof(HID_XFER_PACKET) == 16, "transfer size");
_Static_assert(offsetof(HID_XFER_PACKET, reportBuffer) == 0, "buffer");
_Static_assert(offsetof(HID_XFER_PACKET, reportBufferLen) == 8, "length");
_Static_assert(offsetof(HID_XFER_PACKET, reportId) == 12, "identifier");
_Static_assert(sizeof(NTSTATUS) == 4, "status");

NTSTATUS venus_get_feature(VHFOPERATIONHANDLE op, HID_XFER_PACKET *packet)
{
    if (!op)
        return STATUS_INVALID_PARAMETER;

    NTSTATUS status = STATUS_INVALID_PARAMETER;
    if (packet && packet->reportBuffer && packet->reportBufferLen == 2) {
        if (packet->reportId != 2)
            status = STATUS_NOT_SUPPORTED;
        else if (venus_touch_max(packet->reportBuffer, 2) == 2)
            status = STATUS_SUCCESS;
    }
    return VENUS_FINISH(op, status);
}
