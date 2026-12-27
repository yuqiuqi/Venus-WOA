# Combined diagnostics for 59 offline helpers

**Full ARM64 linking remains blocked.** The [portfolio command](../../integration/portfolio.py) requests 62 functions across 59 freestanding Windows-target objects. USB interrupt and haptic still require `__security_cookie` and `__security_check_cookie`. The normalized diagnostic must match the [previous report](joined.md), with no image produced. No protection is disabled. An initialized, supported Windows driver runtime and a compatible SDK, WDK and compiler remain prerequisites.

## Evidence boundaries

The [reviewed input tree](https://github.com/yuqiuqi/Venus-WOA/tree/5ee6fb9d5c0cd10010c4e7a3fe9a1af75633aef5) adds five helper references beyond the 54-helper inventory.

| Row | Detached comparison | Still required |
| --- | --- | --- |
| N08 | [Satellite flags](satellite.md) | Actual GNSS service, transport and receiver evidence |
| P06 | [Battery temperature arithmetic](temperature.md) | Firmware property identity, signedness and units |
| P07 | [Thermal snapshot](thermal.md) | Live zone identity and validated policy |
| P06 and P07 | [Wait intervals](wait.md) | Sensor ownership and real cancellation and timing behavior |
| P10 | [Battery changes](notify.md) | Verified event delivery and freshness |

The 68 rows include 50 with at least one helper reference. These associations measure indexing only. Three additional commands for [GPS dependencies](gps.md), [timer declarations](hyp.md) and [synthetic ABI comparison](abi.md) appear separately under audits. Their hashes describe public replays. Individual commands remain NOT_RUN in both modes. P04 remains optional. All 68 driver rows remain NOT_BUILT, NOT_MODELED, NOT_RUN and NOT_TESTED.

## Reproduce

Use the [aggregate environment](aggregate.md) and a clean LF checkout without generated files or tool overrides. The static path verifies the previous JSON digest and pins the added inputs. Combined mode also rebuilds the previous Windows diagnostics. The earlier Linux combined run has its own command in the previous report.

```sh
python3 -B -m unittest integration.check_portfolio
python3 -B -m integration.portfolio > static.json
python3 -B -m integration.portfolio --combined > combined.json 2> results.log
sha256sum static.json combined.json results.log
```

Omitting zones.obj from the new five-object group must leave exactly one unresolved reference from venus_zone_snapshot to venus_zone_pair. Restoring the provider gives a temporary ARM64 DLL with five exports, zero entry point and no imports. The DLL is never loaded or shipped. Five unit tests cover row mapping, changed pins, incomplete receipts and the missing-provider failure including unexpected output or success.

Independent review identified a missing observation in the initial six-field Windows receipt. The new regression reproduced acceptance of that receipt. The provider check now returns the observed stderr digest and the report requires it as a seventh field. A missing or altered digest fails closed.

The 101 Linux translation units plus dispatch exercise 42 synthetic matrix entry points. Each inverted dispatch must return its own index. Both the sanitized native x64 run and QEMU AArch64 user-mode run killed 42 of 42 dispatch mutants and restored their original executable hashes. This tests dispatch sensitivity only. No Windows execution, SM8350 simulation, driver loading or physical testing took place.

| Evidence | SHA-256 |
| --- | --- |
| Static JSON | `5bfcc5a6499483fa449a884e2a223b427951a05dc6ab1a21972efc579eb5fb7a` |
| Combined JSON | `18a3f38604fb057e8d00ced577b6cff41a28253435d25e261d7e58782759472c` |
| Combined stderr | `72866014815e681b45498ecc198880d941fb086fa42cd7c6a0b929518fb7f55b` |
| Linux x64 | `d7cfac8a23fe6576c0fd7be9308faf4d5a683219cb717d188512a5fe6cf4006e` |
| Linux AArch64 | `65cfe98bb4a2baea84eedc66272f68faeae1f1e6d7be3d5980aea24412a3fb8e` |
| Six-object diagnostic | `1d776d0cbc1e0e674a5546a2a7c810d25cff792424c0a99fdab3b6ab2f194185` |
