# Display reservation and frame-size boundary

**Do not treat the 36 MiB firmware reservation as GOP capacity.** The Venus firmware source groups two separate Android reservations. In all three stock overlay results and the Aloha Android reference, DSI PHY0 at ae94900 references the second region through memory-region. The exact owner and lifetime under Windows are unknown.

| Declaration | Start | End exclusive | Size |
|---|---|---|---:|
| Firmware Display Reserved | 0xe2a00000 | 0xe4e00000 | 36 MiB |
| DT splash_region | 0xe2a00000 | 0xe4d00000 | 35 MiB |
| DT dfps_data_region | 0xe4d00000 | 0xe4e00000 | 1 MiB |

The device PCDs specify 1440 by 3200 for both MIPI framebuffer and video resolution. At the minimum pitch for the two fixed 32-bit [GOP formats](platform-profile.md), one frame takes 18,432,000 bytes. Two would appear to fit in the combined range with 884,736 bytes left. They exceed the splash portion by **163,840 bytes**. Padding can only increase this requirement. This is a hypothetical packing check. It does not assume double buffering, prove a conflict in a running system, or identify any address as usable.

The [checker](../../tools/reservation.py) verifies exact source Git blobs, DSC device-path markers, library source selection, the named reservation and accessor, PCD values, four DT hashes, cell widths, interval adjacency, full coverage and the PHY reference. It reads source text and DT data only. It does not preprocess the platform, compile firmware or execute a display driver. V01 and V03 still require an authorized selected-mode and memory-ownership contract including actual GOP FrameBufferBase, FrameBufferSize, pixel format, stride and handoff lifetime. Do not use the DT region or firmware reservation as a substitute for those inputs.

## Reproduction

Use the private SAMPLES and MERGED directories from the [platform profile](platform-profile.md). Prepare a separate trusted private directory SOURCE with exact unmodified text from [Project Aloha revision b0dbf0c](https://github.com/Project-Aloha/mu_aloha_platforms/tree/b0dbf0c74a8b6cfb3996f258167d9395dfbc4d5e). Use these paths relative to that repository.

| Local name | Source path |
|---|---|
| lic | LICENSE |
| dsc | Platforms/SurfaceDuo2Pkg/SurfaceDuo2.dsc |
| PcdsFixedAtBuild.dsc.inc | Platforms/SurfaceDuo2Pkg/Device/xiaomi-venus/PcdsFixedAtBuild.dsc.inc |
| PlatformMemoryMapLib.inf | Platforms/SurfaceDuo2Pkg/Device/xiaomi-venus/Library/PlatformMemoryMapLib/PlatformMemoryMapLib.inf |
| PlatformMemoryMapLib.c | Platforms/SurfaceDuo2Pkg/Device/xiaomi-venus/Library/PlatformMemoryMapLib/PlatformMemoryMapLib.c |

The upstream license and notices govern those files. Only original analysis, code and tests are included here. No display binary is required.

~~~sh
python3 -B -m unittest discover -s tests
python3 -B -m tools.reservation "$SAMPLES" "$MERGED" "$SOURCE"
~~~

Expected JSON stdout SHA-256 with LF is 3d54d80aec5723bc3091bfffda0cc09bc34918d56fba67983c61afd623eb56d5. The result supplements the six historical ledger receipts. No acceptance status changes.
