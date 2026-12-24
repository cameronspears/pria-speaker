# How Pria Mark II measures

These acoustic measurements come from the **Louder ESP32-S3 Plus**. The [Amp V4 tests](spotify/README.md#what-we-tested) compare digital output and check the Wi-Fi radio. We haven’t repeated the microphone sweeps with the Amp V4.

[Response](#frequency-response) · [Compression](#compression) · [Bass](#bass-and-distortion) · [AirPlay](#airplay-dropouts) · [All data](data/)

We tested one unlined, sealed 3.17 L cabinet. A calibrated UMIK-1 sat 30 inches (76 cm) from the front, level with the midpoint between the drivers and aimed straight at it. These readings include the room and desk. We haven't measured how loud the speaker can play without audible distortion.

## Frequency response

![Pria11 and Smooth at the same level. The two curves overlap across most of the measured range.](images/response11.png)

We measured both modes on firmware **0.3.0-pria11c**. Each line combines three sweeps. The bass rise near 100 Hz includes reflections from the room. Below 50 Hz, the noise floor and variation between runs made the results unreliable. We kept those readings in the [20 Hz–20 kHz data](data/response11.csv) and left that part of the graph blank.

In Pria11, the smoothed curve stayed between −0.8 and +1.5 dB from 500 Hz to 10 kHz. The broad rise around 100 Hz peaked at +7.7 dB relative to the 800–1,600 Hz reference. If the bass sounds boomy, try moving the speaker before changing the EQ. One position can’t tell us how much bass comes from the room.

At this level, the median absolute difference between modes was **0.07 dB** from 50 Hz to 16 kHz. That's small enough to get lost in repeat measurements. A short sweep tells you little about how the controller handles a long bass line.

<details>
<summary>Reproduce the chart</summary>

1. We sent identical left and right logarithmic sweeps from 16 Hz to 21.6 kHz over AirPlay at 44.1 kHz. Each lasted three seconds with a half-second gap. Peak amplitude was 12% of full scale. Pria reported an AirPlay setting of −3 dB.
2. We recorded at 48 kHz, recovered each impulse response with an inverse sweep and aligned it to the main peak. We used a tapered window from 50 ms before the peak to 300 ms after it. We subtracted the reference sweep response and the mic calibration curve.
3. Each run uses its mean level from 800 to 1,600 Hz as zero. Take the median of the three runs at each of 721 logarithmically spaced frequencies. The noise margin compares the response with the quiet lead-in from the same set.
4. Smooth the median in dB using Gaussian weights, 1/3 octave wide at half height. Truncate at ±0.6 octave and normalize the weights at each frequency. The CSV includes the individual runs, median, plotted curve and margin for both modes.

</details>

## Compression

![Measured increases of 10.99, 10.81, 10.95 and 11.03 dB in four bands for an 11 dB input increase.](images/multitone.png)

In Pria11, **11 dB more input produced 10.88 dB more output**. The largest shortfall across the four bands was 0.19 dB. The protection counters recorded no new limiting during the test. With louder material the controller can reduce bass gain to keep the woofer within its modeled range.

We used 35 simultaneous tones from 50 Hz to 12.5 kHz on Pria11a. Pria11c uses the same Pria11 processing. We tested three signal levels at the same volume setting and repeated them in reverse order. We also ran two controls without the five lowest tones. We excluded interrupted captures and any analysis window that included the fade.

To reproduce the bars, use [the eight passes](data/multitone.csv). Convert each tone level to power with `10 ** (dB / 10)`. Sum within each band and average the two passes at each level. Compare passes 3 and 5 with passes 1 and 8 using `10 * log10(high / low)`. Sum all 35 tones before taking the ratio for the overall result.

## Bass and distortion

![A 3 dB cut to the five lowest tones reduced unwanted output in the 120–200 Hz band by 5.1 dB.](images/bass-controls.png)

We kept the upper tones fixed and lowered different combinations of bass tones by 3 dB. Lowering all five reduced unwanted output between 120 and 200 Hz by **5.1 dB**. Lowering only 50 and 58 Hz reduced it by 1.6 dB. Each change also reduces some of the bass you want to hear.

Following [Klippel’s multitone method](https://docs.klippel.de/db-lab/latest/frequencyresponse-distortion/mtd/mtd.html), we looked for sound at frequencies absent from the input. Our custom test compares the root-sum-square of those components in one band. It includes room noise. It doesn't isolate the woofer or measure total harmonic distortion.

[Download the controls](data/bass-controls.csv). We used a 1.5-second Hann window, corrected for clock drift and excluded each input frequency and the adjacent bin on either side. The chart compares two repeats per cut against three full-signal passes. Those three reference readings agreed within 0.1 dB.

**These cuts were in the test signal.** Smooth uses a variable cut of up to 3.2 dB around 69 Hz. We haven’t measured a 5.1 dB improvement from Smooth itself.

## AirPlay dropouts

One late packet could leave an old block in the playback buffer. Every 4.45 seconds the receiver tried to reuse that slot and rejected new audio. Pria11c lets it reclaim samples whose playback time has passed.

| Check | Before | After |
|---|---:|---:|
| [Replay one late packet over 100 buffer cycles](firmware/check_airplay.py) | 101 gaps | 1 initial gap |
| [Live playback](data/airplay.csv) | 9 rejected packets in 40 seconds | 0 in over 2 minutes |

The output buffer ran dry once near startup on the updated board. The count stayed at one during the remaining playback. The live logs cover different listening sessions. Run `python3 mk-ii/firmware/check_airplay.py ../pria-airplay` after the [patch step](setup.md#build-and-flash-over-usb) to repeat the controlled test with Python 3 and a C compiler.

## Woofer delay

![Measured variation across three microphone heights for four woofer delays.](images/delay.png)

At 30 inches, we measured the midpoint and 5 inches above and below it. From 1.6 to 2.5 kHz, we averaged the difference between the loudest and quietest height at each frequency. **68 µs** gave the smallest spread, 0.89 dB. That delay is separate from the 200 ms preview shared by both drivers.

[Delay sweeps](data/delay.csv) · [Earlier short-window measurements at three angles](data/sweeps.csv)

Those earlier sweeps helped us choose the delay. We haven’t mapped how the current modes sound at every angle. [Floyd Toole’s research](https://aes.org/publications/elibrary/elibrary-page/?id=5270) explains why measurements from several directions help predict what listeners prefer.

## Protection limits

| Highest prediction in [412 simulations](data/stress.csv) | Pria11 | Smooth |
|---|---:|---:|
| Woofer travel | 4.155 mm | 3.995 mm |
| Peak voltage | 18.274 V | 18.012 V |
| RMS voltage over 160 ms | 8.392 V | 8.368 V |

The CSV calls Pria11 `prior`. We ran the controller in software and evaluated its output with a separate model of the unlined cabinet. These figures are predictions. The speaker has no cone position or coil temperature sensor. Don't play the overload tests through a speaker.
