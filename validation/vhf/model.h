/* Project test stand-ins only. Never include in an installed-kit build. */
#ifndef VENUS_VHF_MODEL_H
#define VENUS_VHF_MODEL_H
#include <stddef.h>
#include <stdint.h>
typedef int32_t NTSTATUS;
typedef void *VHFOPERATIONHANDLE;
typedef struct {
    uint8_t *reportBuffer;
    uint32_t reportBufferLen;
    uint8_t reportId;
} HID_XFER_PACKET;
#define STATUS_SUCCESS 0
#define STATUS_INVALID_PARAMETER (-1073741811)
#define STATUS_NOT_SUPPORTED (-1073741637)
NTSTATUS mock_finish(VHFOPERATIONHANDLE token, NTSTATUS status);
NTSTATUS venus_get_feature(VHFOPERATIONHANDLE op, HID_XFER_PACKET *packet);
#endif
