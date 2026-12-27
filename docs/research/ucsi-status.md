# U03 and U04 | Separating status changes from partner notifications

A nine-byte read can look complete to the accessory notifier even if the command reported a shorter reply. The [accessory classifier](ucsi.md) sees the requested buffer size. It cannot establish what the command reported or whether a Windows-required change is present.

## Why the distinction matters

[Microsoft's additional UCSI requirements](https://github.com/MicrosoftDocs/windows-driver-docs/blob/c779498a4d68206f49527dabb499ebb5b8e429f2/windows-driver-docs-pr/usbcon/ucsi.md) include supported provider capabilities and negotiated power level changes for both notification enable and connector status. Windows also requires GET_ALTERNATE_MODES, GET_CAM_SUPPORTED and GET_PDOS. See [documentation provenance and version caveat](ucsi-layout.md). The bit names below are Linux evidence. A mask, a command definition or successful copying cannot demonstrate Windows compliance.

The following five GPL-2.0 files are private analysis inputs only. Save unchanged texts from drivers/usb/typec/ucsi under the indicated local names for the optional check. No upstream code runs.

| Local | Pinned source | Git blob |
|---|---|---|
| mi.h | [MiCode ucsi.h](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/usb/typec/ucsi/ucsi.h) | b391496072e40f428e22242dff91170a3db6b02c |
| mi.c | [MiCode ucsi.c](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/usb/typec/ucsi/ucsi.c#L119-L184) | b75a416d1ef2edee068d5bdfc92aae54400a5594 |
| glink.c | [MiCode ucsi_glink.c](https://github.com/MiCode/Xiaomi_Kernel_OpenSource/blob/7db0abb6726f611eedbbe92bbf8a4291c0dcdb69/drivers/usb/typec/ucsi/ucsi_glink.c#L359-L469) (GPL-2.0-only) | 13a1b73dd156295bc02048a550531af81e6c4db4 |
| linux.h | [Linux v6.12 ucsi.h](https://github.com/torvalds/linux/blob/adc218676eef25575469234709c2d87185ca223a/drivers/usb/typec/ucsi/ucsi.h) | 1cf5aad4c23a9e70230449774a89573636fed164 |
| linux.c | [Linux v6.12 ucsi.c](https://github.com/torvalds/linux/blob/adc218676eef25575469234709c2d87185ca223a/drivers/usb/typec/ucsi/ucsi.c#L1191-L1266) | e0f3925e401b3d6acf794754a0255c32fe8f01b9 |

Both headers assign enable bits 21 and 22 and change bits 5 (PDOs) and 6 (power level). MiCode requests both within 0xdbe70000 at mi.c lines 964–969. The connector worker at lines 517–601 tests change bit 2 for the operating-mode handler. Linux v6.12 lines 1255–1257 additionally accept bit 6. The MiCode worker calls GET_CAM_SUPPORTED on a CAM change and discards the result. GET_PDOS is defined in mi.h but its token is absent from mi.c, unlike linux.c line 665. None of this establishes firmware rejection or support.

MiCode returns CCI length from ucsi_exec_command on success. ucsi_run_command requests the caller's size for a data read. The worker passes the packed status size and checks for negative return. The GLINK read passes the requested size on to the notifier after transport checks. Linux v6.12 lines 128–129 additionally gate the data read on nonzero length but still pass size. These are local source observations. The pinned tree path is documented in the [partner audit](ucsi.md). The installed firmware, effective driver configuration and actual delivery remain unknown.

## Isolated profile

[venus_status_events](../../validation/status/events.c) needs an independently paired synthetic legacy status and host-order CCI. The caller must supply stable readable bytes. Accept only a nine-byte buffer and CCI 0x80000900 (command complete, nine reported, all other bits clear). Reject even simultaneous connector indications by local policy. Read only the leading little-endian change word. Reject bits outside the eleven named MiCode positions. Return -1 on profile mismatch. Otherwise return a predicate mask with values 1 for PDO change, 2 for power level, 4 for MiCode mode branch, 8 for upstream mode branch and 16 for partner change. No validation of remaining fields, handling of actual commands, request correlation, freshness check or safety verdict. Error change bit 15 is a named input independent of CCI error. Zero is possible even when other changes exist.

For example, with change 0x0040 the result is 10 and the accessory classifier returns zero. With change 0x0800 and CCI 0x80000100 the size-only accessory classifier can still flag partner change given nine buffered bytes, pending true and offset 16. The new profile rejects that CCI. Both examples concern detached fixtures only.

## Reproduce

Use the [same trusted setup](ucsi-layout.md). The optional second command checks Git identities and selected textual anchors. Control flow interpretation is manual.

```sh
python3 -B -m validation.status.replay
python3 -B -m validation.status.replay --private "$events"
```

The test initially lacked events.h. After implementation the relaxed size mutant failed earlier than expected at SIZE_MAX (exit 1 instead of 2). Correcting the expected first failure and rerunning killed all 11 mutants with restoration on sanitized Linux x64 and QEMU user ARM64. Both passed null, SIZE_MAX, counts 0–10 crossed with all 256 lengths, each single-bit CCI flip and all 65,536 change words against an independent bit-position oracle. Of 2,048 in-profile words, 768 have bit 5 or 6 without partner change and yield no accessory indication with pending true, offset 16 and prior audio false. 512 have bit 6 without bit 2 and distinguish the two operating-mode predicates. Counts describe combinations, never incident rates.

SHA-256 in this setup

```text
99c80e1e810a4702a6b12458275182b7ec096c63868324c7cd7cf004ba137ed2  events.c
53084cc18cac297a2215fe5c036c94f907c24592eaa7c4c2ef4e9eb5a089c805  events.h
b634e8577ab2e5ceda60498d47d949a80a2dcb29ce6c446addc0dcacaae32599  replay.py
c8033c5151dad5add0fd5bcb81e42a6dbaaf7e17e1a7359f558314b618596a4b  test_events.c
52fe5f95c2e71a1708408167051db62dd7459379edf93349b5bfa25b414f7eff  audits/ucsi/ucsi.c
fdfb66a45600b66e57fd28b48ff1a42e305aa7119d40308877de50b5a2a4876a  ARM64 Linux ELF
af26b388994d38a29603b3637392293508cd150b411c219bc2333519019e403b  freestanding ARM64 COFF
041d352e84356ac081bafdf8efc3edb54d788a19891e436db60cc78cadfd0c8a  public stdout
8539b8835ceb5cc71fd5d5b6be736eb8c21599cd8ec93373e90a02f32f7e4376  private stdout
```

COFF has one defined external and no undefined externals. No WDK link, Windows, USB, charging or physical test. Require authorized version-specific PPM evidence with paired requests, CCI, payload lengths and delivery history before any binding inference. No power setting follows.
