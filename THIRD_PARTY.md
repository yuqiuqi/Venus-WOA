# Third-party rights and publication gate

This repository is independent research. Xiaomi, Windows, Qualcomm, Snapdragon and other marks belong to their respective owners; no endorsement, affiliation, or official support is implied. The project's noncommercial license governs only original material that the licensor is entitled to license. It cannot override upstream terms, grant rights to third-party binaries or eliminate legal risk.

## Permitted public content
Original analysis, independently written tools, test fixtures without protected data, conclusions, public references, factual identifiers, measured hashes, and reproducible build instructions when their distribution is lawful. Link to sources rather than republishing restricted material. Use only lawfully obtained, authorized inputs. Maintain origin, exact revision, license and permission records for every dependency.

## Do not publish
Windows installation images, activation material, product keys, proprietary Xiaomi/Qualcomm/Microsoft/third-party firmware or drivers, extracted binary components, or any source with unknown redistribution rights. Never upload device-specific calibration/identity/keys or userdata, persist, modemst, QCN, secret logs, credentials, or personal information. Redact screenshots and logs before upload. No unauthorized circumvention or advice to defeat protections.

## Source boundaries
- [Project Aloha UEFI](https://github.com/Project-Aloha/mu_aloha_platforms): inspect source and its component-specific terms at a pinned revision; do not assume referenced binaries are redistributable.
- [MiCode Venus kernel](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/tree/venus-r-oss) and [device trees](https://github.com/MiCode/kernel_devicetree/tree/venus-r-oss): GPL and file-specific terms apply; do not incorporate GPL-covered code into PolyForm-covered derivative works without resolving license compatibility. Prefer original independent implementations; keep any legitimately reused code in separately licensed components with all required notices and source obligations.
- [WOA Qualcomm platform reference](https://github.com/WOA-Project/windows_qcom_platforms) and [Lahaina license](https://github.com/WOA-Project/windows_silicon_qcom_lahaina/blob/adcb75a632b57bd2f6c93e61bef303b1b0dbe1b8/LICENSE.md): vendor rights remain with their owners; Surface Duo-specific firmware is restricted to Surface Duo devices. Reference metadata is not authorization to install or redistribute.
- [Microsoft WDK](https://learn.microsoft.com/en-us/windows-hardware/drivers/download-the-wdk): use official tools under their terms; do not publish SDK/WDK or Windows binaries.

Before any public commit, release, or artifact: inventory each file; verify source, license, redistribution rights and attribution; scan for secrets, binary payloads and personal data; fail closed for unknown rights. If uncertain, hold the material outside the public repository and seek qualified legal review. Do not claim that a disclaimer or noncommercial use makes potentially unlawful copying legal.
