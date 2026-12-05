# iOS 16 on iPhone 6s — paper feasibility check (2026-12-05)

Side project, separate from the sweet/sargo bring-up. Goal: run iOS 16 on an
iPhone 6s (N71AP/N71mAP, A9 S8000/S8003; Apple's last release is iOS 15),
in the spirit of the iPad 6 → iPadOS 18 port (asdfugil/ipad6-ipados18, upRa1n),
which borrows a same-SoC sibling's newer OS.

The user's 6s is on iOS 15.8.8 (19H422, the newest signed build). Its chip
foundry (Samsung S8000 vs TSMC S8003) is not known yet; read CPID over USB.

## Firmware compared (pulled file-by-file with HTTP range requests, nothing kept in git)

| Device | Build | Kernel | Device tree |
|---|---|---|---|
| iPhone 6s | iOS 15.8.8 19H422 | kernelcache.release.n71 (prelinked, 219 kexts) | DeviceTree.n71ap / n71map |
| iPad 5 (same A9) | iPadOS 16.7.16 20H392 | kernelcache.release.ipad6f (prelinked, 220 kexts) | DeviceTree.j71sap / j71tap / j72sap / j72tap |
| iPhone 8 (A11) | iOS 16.7.16 20H392 | kernelcache.release.iphone10 (FAT wrapper → prelinked arm64, 241 kexts) | DeviceTree.d20ap |

Notes:
- iPad 5 and iPhone 8 are on the same build (20H392). iOS 16 splits the dyld
  shared cache into a Cryptex1 SystemOS image; iPad 5 (087-86624-047.dmg) and
  iPhone 8 (087-86580-047.dmg) have different ones; the AppOS cryptex
  (087-86715-047.dmg) is identical. The iPad rootfs tree name is
  `SydneyUpdate20H392.J71bJ72bJ71sJ72sJ71tJ72tOS` (shared with iPad 6).
- The iPad 5 kernel is shared by Wi-Fi (J71) and cellular (J72) models.

## Finding 1 — the iPad 5 kernel alone does not cover the 6s

6s iOS 15 kexts missing from the iPad 5 iOS 16 kernel:
ApplePinotLCD, AppleChestnutDisplayPMU (display), AppleMultitouchSPIN71
(touch product kext), AppleD2255PMU (PMU), AppleC26Charger, AppleSN2400Charger
(charging), AppleCS42L71Audio, AppleCS35L19Amp, IOBorealisOwl (audio; the
CS35L19 also drives the Taptic Engine), AppleBasebandN71, AppleBasebandPCI,
AppleBasebandPCIMAVControl/PDP (cellular), AppleBCMWLANFirmware.Hashstore,
LSKDIOKit, ProvInfoIOKit.

Unlike the iPad 6 → iPad 7 case, the donor kernel lacks the phone's display,
power and audio drivers, so the iPad 6 recipe cannot be applied as-is.

## Finding 2 — the iPhone 8 iOS 16 kernel has several of the missing drivers

Present in iPhone 8 iOS 16 and matching the 6s device-tree IDs exactly:
- `ApplePinotLCD` (matches `lcd,pinot`; 6s and iPhone 8 both have `arm-io/mipi-dsim/lcd = lcd,pinot`)
- `AppleChestnutDisplayPMU` (matches `display-pmu,chestnut`)
- `AppleC26Charger`
- `AppleBasebandPCI` (+ ICE/MAV Control/PDP); 6s and iPhone 8 baseband node are both `baseband,n41`

Already in the iPad 5 kernel and matching 6s hardware: AppleSynopsysMIPIDSI
(DSI host), AppleLMBacklight (6s `backlight,lm3539`), display engine
(`adbe0,s8000`, same as iPad 5), AppleHDQGasGaugeControl (`gas-gauge,bq27540`,
same part), AppleH6CameraInterface (same ISP), AppleActuatorDriver,
AppleStockholmControl (NFC), AppleMultitouchSPI (generic), Bluetooth
(`bluetooth,n88` on all three).

No iOS 16 driver anywhere for: `pmu,d2255` (iPad 5 has D2365, iPhone 8 D2422
over SPMI), `charger,sn2400` (Tigris), `audio-control,cs42l71`,
`audio-control,cs35l19`, IOBorealisOwl, AppleBasebandN71 board glue.

Wi-Fi: 6s has `wlan-pcie,bcm4350`; iPad 5 has bcm4355, iPhone 8 bcm4357.
Not checked yet: whether iPadOS 16 for iPad Pro (2016, A9X) ships bcm4350
firmware that the iOS 16 AppleBCMWLAN driver can use.

## Verdict

Possible as research, not as a recipe. A working path would be a hybrid
kernelcache: iPad 5 iOS 16 kernel (A9 platform) + ApplePinotLCD and
AppleChestnutDisplayPMU (and optionally C26Charger/BasebandPCI) transplanted
from the iPhone 8 iOS 16 kernelcache. Both are the same XNU build and plain
arm64 (no PAC), but prelinked kexts are already linked against their own
kernel, so a transplant needs a relinker that remaps every kernel reference
(none known publicly).

Best case expected result: iOS 16 boots with screen, probably touch,
Bluetooth, maybe Wi-Fi and camera; no speaker/mic/earpiece or haptics
(CS42L71/CS35L19), no cellular; power button, RTC, shutdown and charging
control uncertain without a D2255 PMU driver. Bluetooth and Lightning/USB
audio would still work.

Biggest unknown: whether XNU 16 runs acceptably without a D2255 PMU driver,
or whether the iOS 15 AppleD2255PMU (subclass of AppleDialogPMU, present in
both versions) can be carried across versions.

## Device tree for the test boot (done)

The iPad 5 device tree changed very little from iPadOS 15.7 to 16.7.16
(13 additions). `tools/mkadt-6s-ios16.py` applies the same additions to the
6s iOS 15.8.8 tree, with the exact byte values Apple ships in the iPhone 8
and iPad 5 iOS 16 trees: `/target-sub-type` (N71AP / N71mAP),
`/chosen/boot-type` (12-byte 'local'), `/chosen/unique-device-id` (16 zero
bytes), `/product/has-applelpm` and `has-boot-chime` (u32 0),
`usb-device/ncm-interrupt-ep-disabled` (u32 1), `compatible =
'apcie-bridge'` on pci-bridge0/1/2, `built-in` on the Wi-Fi and baseband
bridges (iPhone 8 does both) and `built-in` + `crash-terminate-self-only` on
`wlan`. Left out: `/country-of-origin` (syscfg placeholder unknown to a 15.x
iBoot) and the iPad-only `/product/multiuser-sessions`. Verified: unmodified
parse+serialize is byte-identical; the diff of the result against the input
is exactly those properties. Input must be the decompressed tree (the repo's
`adt.py load` shells out to an `lzfse` binary for IM4P input).

## Suggested next step (no writes to the phone)

Tethered test boot, like `fastboot boot` on sargo: checkm8 pwned DFU →
6s iOS 15.8.8 iBSS/iBEC (patched) → 6s device tree → iPad 5 iOS 16
kernelcache (patched) with `-v`, no rootfs change. Shows how far the iOS 16
kernel gets on 6s hardware using iBoot's framebuffer for the verbose log.
Needs the user's Mac (or Linux PC) with the 6s on USB. Nothing is written
to the 6s's storage.

## Reproduce

Firmware URLs come from api.ipsw.me; IPSWs are on updates.cdn-apple.com
(the `ios-sargo` cloud environment allows both). Pull single members with
range requests (tools/remotezip.py in this repo, or any remote-zip reader),
decode IM4P with pyimg4 (kernel LZSS/LZFSE), list kexts from
`__PRELINK_INFO` (CFBundleIdentifier), and dump device trees with
`tools/adt.py dump`. The `.dmg.mtree` IM4P (fourcc `msys`) is a pbze
(chunked LZFSE) Apple Archive holding `mtree.txt` and `digest.db`.
