# Pria Speaker

Pria Mark II is a 3D-printed mono speaker with a 4-inch woofer and a 20 mm tweeter in a 3.17 L sealed cabinet. I built two versions. They share the cabinet, front and drivers. Each amplifier needs its own rear panel and firmware.

**Got the Spotify version and its QR card?** [Connect Pria to Wi-Fi and play your first song](mk-ii/spotify/README.md#connect-to-wi-fi). You’ll need your phone, your Wi-Fi password and the card that came with your speaker.

![Pria Mark II with the front installed and a second shell showing the two internal braces](mk-ii/images/pria.png)

*Two views of the same design. I rendered the print files with simplified drivers. The parts list covers one speaker.*

## Choose your amplifier

| Version | What works | Before you buy parts |
| --- | --- | --- |
| [Spotify Connect](mk-ii/spotify/README.md) · Arylic Up2Stream Amp V4 | The speaker played Spotify on wall power before the Wi-Fi update. Playback needs another check. The [rear panel](mk-ii/print/README.md#arylic-amp-v4) fits. | [Test the Amp V4 audio firmware on your computer](mk-ii/firmware/amp-v4/). There’s no public installer for a stock board. |
| [AirPlay](mk-ii/build.md) · Louder ESP32-S3 Plus | [Firmware and setup](mk-ii/setup.md), [measurements](mk-ii/measurements.md) and both listening modes are available. | The Louder tray needs a redesign to hold the board securely and let the power plug seat fully. |

[Print files for both versions](mk-ii/print/README.md) · [Spotify setup source](mk-ii/spotify/setup/README.md) · [What we tested on the Amp V4](mk-ii/spotify/README.md#what-we-tested)

> [!WARNING]
> Keep both drivers disconnected until you’ve verified the crossover on your board. A full-range signal can damage the tweeter.

## Build the AirPlay version

**[Firmware 0.3.0-pria11c](mk-ii/setup.md)** fixes a repeating AirPlay dropout. Pria11 starts automatically. [Try Smooth](mk-ii/setup.md#switch-modes) for less bass on sustained loud passages. Restart to switch back.

- **About $118 in parts** at the example US prices. [Price your build](mk-ii/build.md#shopping-list).
- **35 hours of printing** on a Bambu Lab X2D. The three prints use 1,017 g of PETG. Have a second spool handy.
- **142 × 230 × 168.5 mm** wide, tall, and deep. The woofer and tweeter sit 90 mm apart.
- **You’ll solder wires and install firmware.** You'll need a soldering iron, a multimeter, a computer with USB, and a way to print the parts.

1. [Check the parts and print the fit test](mk-ii/build.md). It takes about an hour and 22 g of plastic.
2. [Download the STL or Bambu Studio files](mk-ii/print/) and [review the print notes](mk-ii/build.md#print-the-parts). The rear tray is for reference only.
3. [Flash the board and verify the crossover](mk-ii/setup.md) while the USB port is easy to reach.
4. Once you have a secure mount and plug clearance, [wire and seal the cabinet](mk-ii/build.md#wire-and-assemble), then [check the first playback](mk-ii/setup.md#first-playback).

![Exploded view of the two drivers, front, braced shell, and Louder tray for reference](mk-ii/images/assembly.png)

## How the AirPlay version measures

![Pria11 and Smooth in-room response at 30 inches, with a broad bass rise near 100 Hz.](mk-ii/images/response11.png)

At a moderate level, **Pria11 and Smooth measured almost the same**. From 50 Hz to 16 kHz, the median absolute difference between the smoothed curves was 0.07 dB. Smooth makes its biggest change when sustained bass pushes the woofer harder. The shaded area falls below the range we could measure reliably in this room.

![An 11 dB increase at the input produced a 10.88 dB increase at the mic across 35 test tones.](mk-ii/images/multitone.png)

With 35 tones playing together, an 11 dB increase at the input gave us **10.88 dB more output** in Pria11. The limiter never activated during this test. At maximum volume, a bass-heavy track can still lose some punch.

[Methods and limits](mk-ii/measurements.md) · [Six sweeps](mk-ii/data/response11.csv) · [Bass experiments](mk-ii/measurements.md#bass-and-distortion) · [AirPlay fix](mk-ii/measurements.md#airplay-dropouts)

## Already built the original?

The [original Pria guide](https://github.com/cameronspears/pria-speaker/blob/396eead55aa8a79089c356df6206d499a3a7ae63/README.md) covers the Dayton KABD-250 and two passive radiators. Its print files and tuning are different. Choose your Mark II files by [amplifier](#choose-your-amplifier).

[CC BY-NC 4.0](LICENSE) covers the design and documentation. The [firmware source](mk-ii/firmware/) uses [GPL-3.0-or-later](mk-ii/firmware/LICENSE).
