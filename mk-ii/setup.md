# Set up Pria Mk II

**Keep both drivers disconnected until the amplifier passes the readback check.** The prototype has no series capacitor on the tweeter. A reset, the wrong profile, or bypassing the crossover can put bass into the tweeter and damage it.

> [!WARNING]
> **The rear tray (back panel) needs a redesign.** It doesn't support the amplifier securely or leave enough room to insert the DC plug fully. Unless you plan to redesign the tray, wait before ordering parts or printing the enclosure.
>
> **This build plays over AirPlay only.** The board and firmware don't offer native Spotify Connect or Bluetooth audio. You can't select Pria directly in Spotify on Android.

[Build guide](build.md) · [Measured profile](profile.json) · [Measurements](measurements.md)

## Firmware release

**Build 0.3.0-pria11c.** Pria11 starts automatically. Try [Smooth](#switch-modes) if you want less bass on sustained loud passages. Both modes include the [AirPlay fix](measurements.md#airplay-dropouts).

The [firmware source](firmware/) and [profile](profile.json) go together. If you already built Pria, start with a fresh `../pria-airplay` folder for this release. The [setup tool](setup_pria.py) checks the firmware version before it writes to the board.

## Check your kit

You need the Louder ESP32-S3 Plus with 8 MB flash, a USB data cable, a 24 V supply, a trusted 2.4 GHz Wi-Fi network, and an AirPlay source. The setup commands below use a macOS or Linux shell with Git and Python 3.10 or newer.

This build uses a pinned revision of [airplay-esp32](https://github.com/rbouteiller/airplay-esp32/tree/35be6fcb58f7224a50b9f8500482fa8a2a989307) with the [Pria controller](firmware/). The stock browser installer lacks the Pria controls. The board's local HTTP controls have no password. Don't expose them to the internet.

Before reflashing or factory resetting the board, unplug power and disconnect both drivers. Use a fresh board or back up your current firmware and settings before you flash. The following steps replace the application and write a new speaker profile.

## Check the profile offline

Download the project with Git. If you already have the current Pria files, open a terminal in the folder containing `mk-ii` and skip these two commands.

```sh
git clone https://github.com/cameronspears/pria-speaker.git
cd pria-speaker
```

Run the following command from that folder. It checks the file digest, channel layout, delay, and stability of all 30 filter stages. It doesn't contact a board.

```sh
python3 mk-ii/setup_pria.py validate
```

Expect `PASS: 30 stable filters, 44.1 kHz, 68 us woofer delay. No board contacted.`

## Build and flash over USB

Install [ESP-IDF](https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/get-started/index.html) 6.1 with ESP32-S3 support. Open its shell or source its export script. Check that `idf.py --version` works. Start in the Pria repository root.

```sh
PRIA="$PWD"
git clone https://github.com/rbouteiller/airplay-esp32.git ../pria-airplay
cd ../pria-airplay
git checkout --detach 35be6fcb58f7224a50b9f8500482fa8a2a989307
git submodule update --init --recursive
python3 "$PRIA/mk-ii/firmware/apply.py" .
idf.py -DIDF_TARGET=esp32s3 \
  -DSDKCONFIG_DEFAULTS="config/sdkconfig.defaults;config/sdkconfig.defaults.louder-esp32-s3-plus" build
```

The patcher expects a clean checkout. It installs the exact prediction coefficients and firmware changes used on the prototype. A version ending in `-dirty` is expected because the patch modifies upstream sources.

Check that `sdkconfig` contains `CONFIG_BOARD_LOUDER_ESP32_S3_PLUS=y`. Plug in the board with USB. Replace the example port with yours. On macOS, look for the new entry under `/dev/cu.*` after plugging it in.

```sh
PORT=/dev/ttyACM0
idf.py -p "$PORT" flash
cd "$PRIA"
```

Use the full flash command on a blank board. It includes the bootloader, partition table, application, and web files. Keep USB accessible for recovery. The tested bootloader has no automatic rollback.

## Join Wi-Fi

1. On [first boot](https://rbouteiller.github.io/airplay-esp32/getting-started/first-boot/), join `ESP32-AirPlay-Setup` from a phone or computer. Open `http://192.168.4.1` if the setup page doesn't appear.
2. Choose a name, enter the network details, and wait for the board to restart. Rejoin the same network. Find the board's address in your router.
3. Disconnect USB. For the 24 V check with the 2.1 mm plug, use the matching panel jack wired to the DC terminals as shown in the [wiring diagram](build.md#wire-and-assemble). Check polarity and insulate the connections before applying power. The onboard socket needs a 2.5 mm plug. Keep both drivers unplugged. Leave AirPlay paused.

## Save the crossover and check the chip

Set `HOST` to your board's address. The example uses a placeholder. Run these commands from the Pria repository root.

```sh
HOST=192.0.2.10
python3 mk-ii/control.py "$HOST" off
python3 mk-ii/setup_pria.py load "$HOST" --drivers-disconnected
```

The loader replaces the saved filters. It mutes both outputs, selects the mono mix, writes separate filters, saves them, reloads them, and checks the values before unmuting. Keep the drivers disconnected if any step fails.

Power the board off and back on. Wait for Wi-Fi, confirm the address, then check that the settings survived.

```sh
python3 mk-ii/setup_pria.py check "$HOST"
python3 mk-ii/control.py "$HOST" status
```

Allow about 15 seconds for startup. Check that `enabled`, `trial`, `profile_ok` and `presence_cut` all read `true` and `faults` reads zero. After a normal restart, the board enables Pria11 only when the saved settings and power supply pass its checks. After a crash or brownout it leaves the controller off.

Start a quiet 44.1 kHz AirPlay stream with **both drivers still disconnected**. The chip must be active for this check.

```sh
python3 mk-ii/setup_pria.py readback "$HOST"
```

The firmware changes the order of the woofer filters in memory to preserve quiet bass. The checker recognizes the saved and running orders. Wait for `PASS: readback on Pria Mk II`. A pass confirms the board's settings, not the wiring. Stop playback, unplug power, and [check the rear panel at step 4](build.md#wire-and-assemble). Repeat the checks after any firmware change or factory reset.

| Setting | Woofer (A / L) | Tweeter (B / R) |
|---|---:|---:|
| Signal | (L + R) / 2 | (L + R) / 2 |
| Filter slots | 15 | 15 |
| Output trim | 0 dB | −5 dB |
| Delay | 68 µs | 0 µs |

The profile includes its level adjustment in the filter coefficients. Don't add another −23 dB. Use the 44.1 kHz profile only. Changing the sample rate moves the crossover.

## First playback

Turn down the source before reconnecting. AirPlay can remember a different volume for each speaker. Pria11 starts automatically and can add up to 9 dB of gain. Listen for both drivers at low volume. Stop if you hear scraping, harsh breakup, or repeated dropouts.

### Switch modes

Pause playback first. Both modes use the same crossover and 200 ms preview. The command and status field for Pria11 are still named `trial`. A normal restart returns to Pria11.

| Command from the repository root | Result |
|---|---|
| `python3 mk-ii/control.py "$HOST" status` | Check the active mode and fault count |
| `python3 mk-ii/control.py "$HOST" trial` | Restore Pria11 |
| `python3 mk-ii/control.py "$HOST" smooth` | Reduce sustained bass around 69 Hz as the woofer works harder |
| `python3 mk-ii/control.py "$HOST" off` | Keep the crossover and amplifier EQ without extra gain |

To check what limits a loud passage, start playback at a comfortable level and run the following command. It reads counters without recording audio.

```sh
python3 mk-ii/control.py "$HOST" limits --seconds 20
```

The results show how often each band reached a limit or was recovering. Compare those readings with the [bass measurements](measurements.md#bass-and-distortion). Pria estimates cone movement and amplifier demand. It can't measure coil temperature or actual cone travel. Avoid sustained overload and full-scale test tones. An earlier firmware build produced a loud pop and stopped playing. We added a filter check before the amp unmutes. The cause of that pop remains unknown.

## If something goes wrong

| Symptom | What to do |
|---|---|
| Setup page missing | Check the S3 Plus target and flash the full build, including the storage partition. |
| Controller rejects the profile | Check the 24 V supply, digital gain, 44.1 kHz rate, routing, driver levels, and delay. Pause playback, unplug power and disconnect both drivers. Reconnect power, wait for Wi-Fi and run the `off` command before loading. |
| Readback says the amplifier is idle | Start a quiet stream to this receiver, wait a few seconds, then retry. |
| One driver is silent | Stop, power down, and inspect its labeled pair. Recheck the profile with drivers unplugged. Never swap the tweeter onto the woofer output to test it. |
| Audio breaks up | Check for 0.3.0-pria11c first if you hear a gap every four or five seconds. If it continues, reconnect AirPlay and check whether `underruns` increases during playback. |
| Board won't boot | Disconnect the drivers and use the [upstream flashing instructions](https://rbouteiller.github.io/airplay-esp32/getting-started/flashing/). Reinstall this build and verify the profile again. |
