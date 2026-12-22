# Pria Speaker

**The Mk II AirPlay build** is a 3D-printed, two-way mono speaker. It runs AirPlay over Wi-Fi and fits a 4-inch woofer, a 20 mm tweeter, and a programmable amplifier into a 3.17 L sealed box.

> [!WARNING]
> **The rear tray (back panel) needs a redesign.** It doesn't support the amplifier securely or leave enough room to insert the DC plug fully. Unless you plan to redesign the tray, wait before ordering parts or printing the enclosure.
>
> **This build plays over AirPlay only.** The board and firmware don't offer native Spotify Connect or Bluetooth audio. You can't select Pria directly in Spotify on Android.

![Pria Mk II with the front installed and a second shell showing the two internal braces](mk-ii/images/pria.png)

*Two views of the same design. I rendered the print files with simplified drivers. The parts list builds one speaker.*

[Build guide](mk-ii/build.md) · [Print files](mk-ii/print/) · [Firmware and setup](mk-ii/setup.md) · [Measurements](mk-ii/measurements.md)

**[Firmware 0.3.0-pria11c](mk-ii/setup.md)** fixes a repeating AirPlay dropout. Pria11 starts automatically. [Try Smooth](mk-ii/setup.md#switch-modes) for less bass on sustained loud passages. Restart to switch back.

## Before you buy anything

- **About $118 in parts** at the example US prices. [Price your build](mk-ii/build.md#shopping-list).
- **35 hours of printing** on a Bambu Lab X2D. The three prints use 1,017 g of PETG. Have a second spool handy.
- **142 × 230 × 168.5 mm** wide, tall, and deep. The woofer and tweeter sit 90 mm apart.
- **You’ll solder wires and install firmware.** You'll need a soldering iron, a multimeter, a computer with USB, and a way to print the parts.

> [!WARNING]
> Leave both drivers disconnected while you set up the amplifier. The tweeter relies on a digital high-pass filter. Verify the filter on the chip before you connect it.

## Explore the prototype

1. [Check the parts and print the fit test](mk-ii/build.md). It takes about an hour and 22 g of plastic.
2. [Download the STL or Bambu Studio files](mk-ii/print/) and [review the print notes](mk-ii/build.md#print-the-parts). The rear tray is for reference only.
3. [Flash the board and verify the crossover](mk-ii/setup.md) while the USB port is easy to reach.
4. Once you have a secure mount and plug clearance, [wire and seal the cabinet](mk-ii/build.md#wire-and-assemble), then [check the first playback](mk-ii/setup.md#first-playback).

![Exploded view of the two drivers, front, braced shell, and removable amplifier tray](mk-ii/images/assembly.png)

## How it measures

![Pria11 and Smooth in-room response at 30 inches, with a broad bass rise near 100 Hz.](mk-ii/images/response11.png)

At a moderate level, **Pria11 and Smooth measured almost the same**. From 50 Hz to 16 kHz, the median absolute difference between the smoothed curves was 0.07 dB. Smooth makes its biggest change when sustained bass pushes the woofer harder. The shaded area falls below the range we could measure reliably in this room.

![An 11 dB increase at the input produced a 10.88 dB increase at the mic across 35 test tones.](mk-ii/images/multitone.png)

With 35 tones playing together, an 11 dB increase at the input gave us **10.88 dB more output** in Pria11. The limiter never activated during this test. At maximum volume, a bass-heavy track can still lose some punch.

[Methods and limits](mk-ii/measurements.md) · [Six sweeps](mk-ii/data/response11.csv) · [Bass experiments](mk-ii/measurements.md#bass-and-distortion) · [AirPlay fix](mk-ii/measurements.md#airplay-dropouts)

## Already built the original?

The [original Pria guide](https://github.com/cameronspears/pria-speaker/blob/396eead55aa8a79089c356df6206d499a3a7ae63/README.md) covers the Dayton KABD-250 and two passive radiators. Its print files and tuning are different. Use the files under [mk-ii](mk-ii/) together for this build.

[CC BY-NC 4.0](LICENSE) covers the design and documentation. The [firmware source](mk-ii/firmware/) uses [GPL-3.0-or-later](mk-ii/firmware/LICENSE).
