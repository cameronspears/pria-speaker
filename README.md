# Pria

**Mk II** is a 3D-printed, two-way mono speaker. It runs AirPlay over Wi-Fi and fits a 4-inch woofer, a 20 mm tweeter, and a programmable amplifier into a 3.17 L sealed box.

> [!WARNING]
> **The rear tray (back panel) needs a redesign.** It doesn't support the amplifier securely or leave enough room to insert the DC plug fully. Unless you plan to redesign the tray, wait before ordering parts or printing the enclosure.
>
> **This build plays over AirPlay only.** The board and firmware don't offer native Spotify Connect or Bluetooth audio. You can't select Pria directly in Spotify on Android.

![Pria Mk II with the front installed and a second shell showing the two internal braces](mk-ii/images/pria.png)

*Two views of the same design. I rendered the print files with simplified drivers. The parts list builds one speaker.*

[Build guide](mk-ii/build.md) · [Print files](mk-ii/print/) · [Firmware and setup](mk-ii/setup.md) · [Measurements](mk-ii/measurements.md)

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

**Dynamic is the default.** In simulation, the quieter passage before each bass hit dropped by 1 dB while the hits stayed about as loud. It also brings the bass back faster after a peak. [Switch to Balanced](mk-ii/setup.md#compare-listening-modes) for the previous sound. A normal restart restores Dynamic.

The charts below show **Balanced**. Dynamic uses the same EQ, crossover and delay. Its gain changes with the music. [See the simulated comparison](mk-ii/measurements.md#dynamic-and-balanced).

![Pria Mk II in Balanced mode from 20 Hz to 20 kHz at 30 inches. The dashed section below 50 Hz has low confidence.](mk-ii/images/full.png)

I measured six sweeps with a calibrated UMIK-1 at 30 inches. The curve includes room reflections. I used 1/3-octave smoothing so you can see the broad bass rise. Below 50 Hz, room noise makes it hard to tell how much sound came from Pria.

![The previous and Balanced tunes compared from 50 to 400 Hz. Most of the change falls between 125 and 200 Hz.](mk-ii/images/balanced.png)

In a separate comparison, I applied the same 145 Hz cut on the Mac. It took **2.7 dB** out of the 125–160 Hz band and **0.7 dB** out of 70–100 Hz. I haven't measured maximum clean SPL.

[See the crossover, distortion and earlier off-axis measurements](mk-ii/measurements.md) · [Download the six sweeps and smoothed curves](mk-ii/data/full.csv) · [Compare modes](mk-ii/setup.md#compare-listening-modes)

## Already built the original?

The [original Pria guide](https://github.com/cameronspears/pria-speaker/blob/396eead55aa8a79089c356df6206d499a3a7ae63/README.md) covers the Dayton KABD-250 and two passive radiators. Its print files and tuning are different. Use the files under [mk-ii](mk-ii/) together for this build.

[CC BY-NC 4.0](LICENSE) covers the design and documentation. The [firmware source](mk-ii/firmware/) uses [GPL-3.0-or-later](mk-ii/firmware/LICENSE).
