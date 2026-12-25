---
name: firmware-ota
description: Designs firmware over-the-air update systems for microcontrollers and embedded Linux - A/B slots and swap strategies, MCUboot and ESP-IDF rollback, image signing with imgtool or espsecure, anti-rollback counters, signed release manifests, resumable downloads, power-loss safety, health checks before confirming an image, and staged fleet rollouts. Use when adding OTA to a device, a bad update bricked units, choosing between MCUboot, ESP-IDF OTA, Mender, RAUC or SWUpdate, setting up signing keys, or planning a rollout with automatic halt.
license: MIT
---

# Firmware OTA

Done well means: no single bad image, power cut or network drop can leave a device without
a bootable firmware; only images signed by keys you control are accepted; a device never
downgrades below a security fix; and a release reaches the fleet in stages that halt on
their own when health metrics drop.

## Inspect first

1. Read `AGENTS.md`, the bootloader config (MCUboot `sysbuild.conf`/`mcuboot.conf`,
   ESP-IDF `sdkconfig.defaults`, U-Boot environment), the partition or slot layout and the
   current update code.
2. Answer these before designing anything; they decide the architecture:
   - Flash size versus image size: is there room for two full slots?
   - Transport: HTTPS, MQTT, BLE, cellular with metered data, USB?
   - Who holds the signing key today, and where? (A key in the repo is already compromised.)
   - Is there any secure boot or eFuse state already set on shipped units?

## Choosing the mechanism

| Platform | Default | Notes |
|---|---|---|
| Zephyr / nRF Connect SDK | MCUboot via sysbuild, swap-using-move | Upload with MCUmgr (SMP) over UART, BLE or UDP |
| ESP32 (ESP-IDF) | Two OTA app partitions plus `otadata`, app rollback enabled | Secure Boot v2 for signature checks in the bootloader |
| STM32 / other Cortex-M bare metal | MCUboot ported, or vendor SBSFU | Do not write a custom bootloader unless forced |
| Embedded Linux | RAUC, SWUpdate or Mender with A/B root filesystems | U-Boot or GRUB boot counter decides fallback |
| Flash too small for two slots | MCUboot overwrite-only or a recovery/loader partition | Power loss mid-update must fall back to the loader, not brick |

## Slot strategies (MCUboot terms)

| Mode | Flash cost | Rollback | Use when |
|---|---|---|---|
| Swap using move / offset | 2 slots, no scratch | Yes | Default for internal flash |
| Swap using scratch | 2 slots + scratch area | Yes | Slots with unequal sector sizes |
| Overwrite only | 2 slots | No | Very tight flash; accept no rollback |
| Direct XIP | 2 slots, each linked for its address | Yes, by version choice | External flash or no time for swapping |

## Update lifecycle (device side)

```
- [ ] 1. Fetch manifest; verify its signature; check hardware, version > current,
         min_version <= current, security counter >= device counter
- [ ] 2. Download to the inactive slot in chunks; resume with HTTP Range after drops
- [ ] 3. Verify the image digest and signature before marking it pending
- [ ] 4. Mark pending ("test" in MCUboot), reboot
- [ ] 5. Bootloader swaps or selects; boots the new image unconfirmed
- [ ] 6. App runs health checks (peripherals init, network up, server reachable, no crash
         for N minutes); only then confirm
- [ ] 7. If it never confirms (crash, watchdog, power loss), next boot reverts
- [ ] 8. Report the result with version, slot and reason to the backend
```

Confirming at the top of `main()` defeats rollback: an image that crashes later, or cannot
reach the update server, is now permanent. Confirm after the checks that prove the device
can receive the next update.

```c
/* Zephyr + MCUboot */
#include <zephyr/dfu/mcuboot.h>
if (!boot_is_img_confirmed() && self_test_passed()) {
    boot_write_img_confirmed();
}

/* ESP-IDF */
esp_ota_img_states_t st;
const esp_partition_t *run = esp_ota_get_running_partition();
if (esp_ota_get_state_partition(run, &st) == ESP_OK && st == ESP_OTA_IMG_PENDING_VERIFY) {
    if (self_test_passed()) esp_ota_mark_app_valid_cancel_rollback();
    else esp_ota_mark_app_invalid_rollback_and_reboot();
}
```

## Signing

```bash
# MCUboot: generate once, offline, then move the private key to an HSM/KMS or vault
imgtool keygen -k signing-ec-p256.pem -t ecdsa-p256
imgtool getpub -k signing-ec-p256.pem > boot_pub_key.c       # compiled into MCUboot

imgtool sign --key signing-ec-p256.pem --header-size 0x200 --pad-header --align 4 \
  --version 1.4.0+0 --security-counter 3 --slot-size 0x67000 app.bin app.signed.bin
imgtool verify --key signing-ec-p256.pem app.signed.bin
```

- With Zephyr sysbuild, set `SB_CONFIG_BOOT_SIGNATURE_KEY_FILE` in `sysbuild.conf` and the
  build signs automatically. The default key shipped in the MCUboot tree is public; a
  device built with it accepts anyone's firmware.
- ESP-IDF Secure Boot v2 signs with `espsecure.py sign_data --version 2` (hyphenated
  `sign-data` in esptool v5). Enabling Secure Boot and flash encryption burns eFuses and is
  irreversible; get explicit user confirmation and test on sacrificial units first.
- Keep private keys out of the repository and CI logs. Sign in a dedicated CI job with the
  key in a KMS or HSM, or with a protected secret limited to release branches
  (`secrets-management`).
- Plan key rotation now: MCUboot can hold several public keys; ship the next key's public
  half before you need it.

## Release manifest

Publish a small signed manifest next to each image so the device can decide before
downloading:

```bash
python3 scripts/ota_manifest.py create build/app.signed.bin --version 1.4.0 --hw rev-b \
  --min-version 1.2.0 --security-counter 3 --rollout 5 \
  --url https://updates.example.com/rev-b/1.4.0.bin -o manifest.json
python3 scripts/ota_manifest.py verify build/app.signed.bin manifest.json \
  --current 1.3.2 --current-counter 3 --hw rev-b
```

`scripts/ota_manifest.py` (standard library only) writes version, hardware, size, SHA-256,
minimum source version, security counter and rollout percentage, and `verify` runs the same
checks the device should run: digest, size, hardware match, no downgrade, min-version gate
and anti-rollback counter. It exits 1 on any failure. It does not sign; sign the manifest
with the release key so the device can trust its fields.

## Anti-rollback

- Version checks stop accidental downgrades; a security counter stops deliberate ones.
  Raise the counter only on releases that fix vulnerabilities, because devices can never
  go back below it.
- Hardware-backed counters (eFuses on ESP32, OTP or a TPM on Linux) are one-way. Every
  increment is permanent; confirm with the user before releasing one.

## Fleet rollout

| Stage | Share | Gate to continue |
|---|---|---|
| Internal / test bench | Lab units | All units confirm; soak 24 h |
| Canary | 1-5 % | Crash rate, rollback rate and check-in rate within baseline for 24-72 h |
| Wider | 25 % | Same gates, plus support tickets |
| Full | 100 % | Keep the previous image available for re-flash |

- Automate the halt: if rollbacks or missing check-ins exceed a threshold, pause the
  rollout without waiting for a human.
- Randomise device selection and download times to avoid stampeding the server.
- Ask for explicit confirmation before starting or widening a rollout to production devices.

## Gotchas

- Downloading into the running slot or erasing the only good image before the new one is
  verified: one power cut bricks the unit.
- Battery devices: refuse to start an update below a charge threshold.
- Changing the partition layout or bootloader cannot be done by a normal app OTA; plan it
  as a separate, much riskier procedure, or never.
- A new image that changes stored data formats must migrate forward and still let the old
  image boot after a rollback (keep both readers for one release).
- Delta updates save bandwidth but depend on an exact base image; always keep a full-image
  fallback.

## Verification

- [ ] Pull power at every stage (download, verify, swap, first boot): device always boots
- [ ] Image signed with an unknown key is rejected by the bootloader
- [ ] Image that crashes before confirming reverts on the next boot
- [ ] Downgrade and lower-security-counter images are refused
- [ ] Interrupted download resumes rather than restarting from zero
- [ ] Canary rollout halts automatically when a test metric breaches its threshold

## Report

```markdown
**Device:** nRF52840, Zephyr 4.1 + MCUboot swap-using-move, 2 x 412 KB slots
**Signing:** ECDSA P-256, key in cloud KMS, signing in release CI job only
**Confirm policy:** after network up + server check-in + 10 min without reset
**Tests:** power-cut matrix 12/12 boot; unsigned image rejected; crash-before-confirm reverted
**Rollout:** 5 % canary with auto-halt at > 1 % rollback rate
```
