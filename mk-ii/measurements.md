# How Pria Mk II measures

[Setup](setup.md) · [Frequency response](#frequency-response) · [Dynamics](#how-much-of-a-loud-passage-comes-through) · [Download the data](data/)

**Concert is the startup mode.** We tested one 3.17 L sealed cabinet without batting. The microphone readings include the room. The controller tests show how the firmware changes gain. We haven't measured how loud Pria can play without audible distortion.

## Frequency response

![Estimated Concert response over the measured in-room reference, with the unreliable region below 50 Hz marked.](images/concert.png)

The gray line comes from six completed sweeps with a calibrated UMIK-1, 30 inches from the front panel and aimed between the drivers. The blue line is an **estimate at moderate volume**. We applied the change in EQ to the measured reference. We haven't taken a new full-range microphone sweep in Concert.

The rise around 125–160 Hz includes the desk and room. Below 50 Hz, the recording picked up enough noise to obscure the bass roll-off. The axis runs from 20 Hz to 20 kHz so you can see the full test range.

[Six sweeps and noise estimates](data/full.csv) · [Concert estimate and volume correction](data/concert.csv)

<details>
<summary>Reproduce the response curve</summary>

1. The Mac sent three-second logarithmic sweeps from 16 Hz to 21.6 kHz over AirPlay at 44.1 kHz. Peak input was 6.7% and receiver gain was 0 dB. The mic recorded at 48 kHz. We discarded interrupted attempts.
2. We recovered each impulse response with an inverse sweep, aligned it to the main peak and applied the mic calibration. The room window runs from 50 ms before the peak to 300 ms after it. The short window runs from 1 ms before to 2.6 ms after it.
3. For each pass, subtract its mean from 800 to 1,600 Hz. Take the median across passes at each frequency. The result is the reference on a 721-point log scale.
4. The reference already includes the 145 Hz cut. Add the 175 Hz filter below and replace the 2 dB cut at 3,100 Hz with the 1 dB cut. Calculate the [peaking filters](https://www.w3.org/TR/audio-eq-cookbook/) at 44.1 kHz. Subtract the new mean from 800 to 1,600 Hz.
5. Average dB values with [fractional-octave smoothing](https://www.roomeqwizard.com/help/help_en-GB/html/graph.html). Use Gaussian weights with a full width of 1/3 octave at half height, truncated at ±0.6 octave. Normalize the weights at each frequency.

The CSV also estimates the response at maximum volume with a small input. It includes the deep bass reserve before protection acts. The actual curve changes with the signal.

</details>

| Shared Concert and Clarity EQ | Gain | Q |
|---|---:|---:|
| 145 Hz | −3 dB | 1.6 |
| 175 Hz | −1.8 dB | 1.45 |
| 3,100 Hz | −1 dB | 5 |

These filters run in the controller before the two 15-stage amplifier filters. The [setup tool](setup.md) loads the amplifier profile. Don't add these three cuts again.

## How much of a loud passage comes through?

![Simulated level rise from a 6.02 dB input step. Concert kept 5.26 dB and Clarity kept 3.83 dB.](images/contrast.png)

At high volume Concert gives quieter deep bass up to 3.2 dB less boost and restores gain up to 50% faster than Clarity after a peak. Both changes fade out by 8 dB of input attenuation.

| Median of four simulated tests at maximum volume | Concert | Clarity |
|---|---:|---:|
| Output rise for a 6.02 dB input step | 5.26 dB | 3.83 dB |
| Output rise at 40–200 Hz | 5.14 dB | 3.56 dB |
| Dip in a steady 57 Hz tone after a bass hit | 2.88 dB | 5.00 dB |

We doubled the amplitude of the same noise and compared equal 650 ms windows in the quiet and loud sections. Median loud output changed by less than 0.01 dB. In 12 additional tests with three-second sections, the median rise went from 5.58 to 5.81 dB. Median loud output fell by 0.40 dB.

For the dip test, we added a 200 ms burst at 68, 85, 105 or 140 Hz. We compared the tone before the burst with its lowest 100 ms reading from 100 to 500 ms after the burst ended. These are electrical levels from the [controller](firmware/pria.c), before room acoustics.

[Download the simulation results](data/contrast.csv)

## What limits the kick drum?

![In a live comparison, the kick band was unrestricted 27 percent of the time in Concert and 20 percent in Clarity.](images/limits.png)

We compared two plays of the same passage at maximum volume. We aligned 56 seconds by matching changes in kick gain. Pria reports the track title without a playback timestamp, so the alignment is approximate.

The kick band spent **32.3% of the time recovering in Concert**, down from 39.7% in Clarity. Predicted woofer travel still limited both for about 40% of the passage. The upper band stayed unrestricted in both runs. These percentages describe time, not loudness.

[One-second counter totals](data/limits.csv) · [Read your own speaker](setup.md#switch-modes)

The controller counts one decision per band every 84 audio frames. Divide each count by the row total for its share of time. The chart groups travel, peak voltage, digital headroom and sustained voltage under “Limited.” A held peak keeps its original label. The counters exclude Concert's deliberate bass reserve and precede gain smoothing.

## Bass distortion

![Harmonics from two near-field passes at six frequencies, with the weak 48 Hz result highlighted.](images/nearfield.png)

This microphone test predates Concert. The mic sat 1 inch from the center of the woofer. We sent 500 ms bursts at 2.7% peak input, separated by 500 ms of silence. The second pass reversed the order and polarity.

We combined harmonics two through five by root sum of squares, divided by the fundamental and averaged the two percentages. At 62 Hz both passes measured 2.83%. At 48 Hz the fundamental was about 21 dB weaker than at 85 Hz, making the ratio particularly sensitive to the weak signal. We couldn't isolate the driver from the rest of the playback and recording chain.

[Both passes and their margins above the silent gaps](data/nearfield.csv)

## Woofer delay

![Measured variation across three microphone heights for four woofer delays.](images/delay.png)

At 30 inches, we measured the midpoint and 5 inches above and below it. From 1.6 to 2.5 kHz, we averaged the difference between the loudest and quietest height at each frequency. **68 µs** gave the smallest spread, 0.89 dB. That delay is separate from the 200 ms preview shared by both drivers.

[Delay sweeps](data/delay.csv) · [Gated measurements at three angles](data/sweeps.csv)

## Protection limits

| Quantity | Model target | Highest prediction across 340 cases |
|---|---:|---:|
| Woofer travel | 4.2 mm | 4.155 mm |
| Peak voltage | 18.8 V | 18.274 V |
| RMS voltage over 160 ms | 8.6 V | 8.349 V |

We ran 128 broadband cases, 71 sine bursts and 141 square-wave overloads through Concert in software. We evaluated the output against a separate model of the unlined 3.17 L enclosure. No sensor measured cone travel or coil temperature. These results don't guarantee safe output for every signal. Don't play the overload tests through a speaker.

[All 340 simulations](data/bench.csv)
