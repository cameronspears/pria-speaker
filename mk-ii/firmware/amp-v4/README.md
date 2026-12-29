# Pria Mark II audio firmware for the Arylic Amp V4

**Keep both drivers disconnected from a stock Amp V4.** It can send bass straight to the tweeter. Pria’s [crossover](engine.c) splits the sound so that one channel drives the woofer and the other drives the tweeter.

This source builds a test on your computer. It has no installer, board image or connection to the speaker. The AirPlay installer is for a different board.

## Try it without a speaker

Use Python 3.9 or newer, Clang and `patch`. On a Mac, the Xcode command line tools include Clang and `patch`. From the repository root, run

```sh
python3 mk-ii/firmware/amp-v4/check.py
```

The test creates a temporary copy of the [controller](../pria.c). It applies the [memory changes](compact.patch) and [audio thread changes](amp_owner.patch), then builds the two sets of filters from the [Mark II settings](../../profile.json). It needs no keys, downloads or audio device.

A pass ends with this line.

```text
PASS  24,576 stereo frames, both outputs, volume, startup, mute and recovery
```

## What the test covers

- [The audio processor](amp_v4.c) reads 44,100 stereo frames per second. The [test](amp_selftest.c) feeds it 96 blocks of 256 frames, changes the volume halfway through and compares the output with a saved result. It also skips a block and checks that both outputs go silent.
- [The startup code](amp_startup.c) waits until the simulated board can play. The test interrupts the clock, changes the sample rate and tries to adjust the volume from an old session. It checks that the board returns to mute.
- The test uses a lower output level than the finished speaker. It can’t tell you how loud the speaker gets or whether your wiring is correct.

I used a separate test to compare the two driver signals with the original AirPlay controller in Smooth mode. Across [412 saved comparisons](converter.csv), the biggest differences were less than one step in a 16-bit sample on each channel. Those are digital samples. I haven’t compared both amplifiers at full volume.

## What runs on the speaker

The A31 handles Spotify Connect. Pria runs the crossover and controls woofer movement on a separate audio processor. I heard both drivers play on wall power with USB unplugged. That listening test came before the Wi-Fi update.

This folder contains the portable audio code and a simulated board. It leaves out the software that controls the board’s hardware, the updater, the streaming software and the speaker’s private setup details. The [phone setup source](../../spotify/setup/README.md) has its own simulator. See [the build and test record](../../spotify/README.md) before buying parts.

[GPL-3.0-or-later](../LICENSE) covers the audio code.
