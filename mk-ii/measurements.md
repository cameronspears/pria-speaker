# How Pria Mk II measures

One sealed cabinet, no batting, one calibrated miniDSP UMIK-1, and one room. The plots show relative levels. They don't establish maximum SPL, continuous output, or how another room will sound.

[Build guide](build.md) · [Setup](setup.md) · [Download the data](data/)

## Dynamic and Balanced

Dynamic is the startup mode. It uses the same filters as Balanced and reduces the maximum boost from 10 to 9 dB. It lets the gain recover faster after a peak. The microphone charts below show Balanced. The following comparison uses the controller code on a computer.

| Median of 12 simulated bass hits | Balanced | Dynamic |
|---|---:|---:|
| Gain before the hit | 6.02 dB | 5.02 dB |
| Gain during the hit | 3.28 dB | 3.28 dB |
| Gain lost during the hit | 2.40 dB | 1.40 dB |
| Gain still missing 0.7 to 1.1 seconds after the hit began | 1.16 dB | 0.14 dB |

The hits stayed about as loud while the quieter passage dropped by 1 dB. For each hit I subtracted the gain during the hit from the gain before it, then took the median of those differences. That's why subtracting the first two rows gives a different number.

The [pulse data](data/dynamics.csv) cover 56, 68, 79 and 96 Hz at three input levels. I measured gain below 150 Hz with 3.5 dB of input attenuation. The [270 stress comparisons](data/dynamics_stress.csv) include 128 broadband tests and 142 single-frequency bursts and overloads. The `base` columns refer to Balanced. Dynamic reached a modeled 4.39 mm and 19.21 V peak under overload. Both exceed the design targets. These tests don't establish maximum clean SPL.

## Frequency response

### Balanced from 20 Hz to 20 kHz

![Median in-room response of six Balanced sweeps. The dashed line below 50 Hz includes substantial background noise.](images/full.png)

I pointed the calibrated UMIK-1 at the midpoint between the drivers, 30 inches from the front panel. I recorded these sweeps on Pria8d, which started in Balanced. Both sets of three sweeps finished without a reported audio dropout. I excluded the interrupted attempts.

**The dashed section is unreliable.** Below 50 Hz the microphone picked up enough background noise to obscure the roll-off. The axis spans 20 Hz to 20 kHz. Don't read 20 Hz as the speaker's bass limit.

[Download all six sweeps, the noise estimates and both smoothing widths](data/full.csv)

<details>
<summary>How to reproduce the charts</summary>

1. The Mac sent three-second logarithmic sweeps over AirPlay at 44.1 kHz. The signal swept from 16 Hz to 21.6 kHz to leave room at the ends. Peak input was 6.7% with the receiver at 0 dB. The mic recorded at 48 kHz.
2. I recovered the impulse response with an inverse sweep, aligned each pass to its main peak and applied the mic calibration. The in-room window extends from 50 ms before to 300 ms after the peak. The short window extends from 1 ms before to 2.6 ms after it.
3. The CSV has 721 evenly spaced points on a log frequency axis. For each pass, subtract its mean level from 800 to 1,600 Hz. Take the median of those six relative levels at each frequency. The two noise estimates use the first 3.2 seconds before each set. The margin compares the unnormalized median to the higher noise estimate.
4. I compared [fractional-octave smoothing widths](https://www.roomeqwizard.com/help/help_en-GB/html/graph.html). The overview averages dB with Gaussian weights, 1/3 octave wide at half height. Use 1/6 octave for detail. Truncate at 0.6 octave on either side and normalize the weights at the ends. Above 50 Hz the two independently smoothed sets differed by a median of 0.11 dB.

</details>

### Crossover and treble

![Short-window Balanced measurement with a 1/6-octave curve over the unsmoothed median](images/direct.png)

The short window reduces reflections. It can't resolve low bass, so I limited this chart to 800 Hz through 12 kHz. The unsmoothed median varied by **0.84 dB RMS** around the midrange reference on axis. The gray trace shows the dips near 4 and 8.5 kHz that smoothing softens.

### What Balanced changed

![In-room response before and after the 145 Hz adjustment at the same volume](images/balanced.png)

This paired test used the same 30-inch position and the same 3.1 kHz cut for both settings. Before installing Pria8d, I applied the 145 Hz cut on the Mac ahead of the Pria8 controller. I alternated the settings and reversed the order. The chart shows two passes per setting at 16% peak input and −7.5 dB receiver volume.

| Band | Previous tune | Balanced | Change |
|---|---:|---:|---:|
| 70–100 Hz | +4.53 dB | +3.82 dB | −0.71 dB |
| 125–160 Hz | +10.23 dB | +7.54 dB | −2.69 dB |
| 160–200 Hz | +8.96 dB | +6.83 dB | −2.13 dB |

The table averages unsmoothed dB values within each band after subtracting the 800–1,600 Hz reference. The chart uses 1/3-octave smoothing. The [tone checks](data/center-tones.csv) also include a 135 Hz alternative. At 100 Hz it removed 1.65 dB, compared with 0.99 dB for the 145 Hz cut. That's why I chose 145 Hz.

[Compare the four normalized passes](data/balanced.csv) · [Switch listening modes](setup.md#compare-listening-modes)

## Earlier measurements

The following tests document the saved crossover and the tuning process. They predate Balanced. The listening seat, close-up woofer and off-axis measurements each answer a different question.

### Estimated on-axis response

![Smoothed estimate from 48 Hz to 12 kHz with the original estimate in gray](images/combined.png)

The broad rise around 95 Hz comes from the woofer measurement. Its height depends on how we account for sound wrapping around the cabinet. The gray trace shows the estimate before smoothing. The colored line uses a 1/6-octave Gaussian average in dB. Smoothing changes the plotted level at 3.1 kHz by less than 0.1 dB.

The 2.6 ms window reduces reflections, but one cycle at 50 Hz takes 20 ms. I used [Klippel's near and far field method](https://www.klippel.de/fileadmin/klippel/Files/Know_How/Application_Notes/AN_39_Merging_Near_and_Farfield_Measurements.pdf) as a starting point. This estimates magnitude only. The woofer EQ matched across tests. The woofer delay was 113 µs up close and 68 µs in the gated test.

<details>
<summary>Reproduce the estimate</summary>

1. Average the two [5 mm woofer passes](data/woofer.csv) in dB. Start at 48 Hz, where both passes stay within 1 dB of each other and at least 20 dB above local noise through 1 kHz.
2. Approximate the cabinet effect with a 6 dB shelf. Add `10 log10((0.5 + z) / (2 + z))` dB, where `z = (frequency / 810 Hz)²`. I used 810 Hz as a rough estimate for a 142 mm wide cabinet. Moving the shelf center from 500 to 1,100 Hz changes the result by up to 2.1 dB. This test covers only one source of uncertainty.
3. Interpolate in log frequency. Match the mean level to the [gated center trace](data/response.csv) at the eight points from 817 to 990 Hz. The largest mismatch after matching is 0.91 dB. Blend in dB from 817 Hz to 1 kHz with a weight that rises linearly in log frequency. The color changes near 900 Hz.
4. For the display, resample to 3,001 equally spaced points in log frequency and average with a Gaussian 1/6 octave wide at half height. Normalize the weights at the ends. [Download the estimate and alternatives](data/combined.csv).

</details>

### At the listening seat

![Saved tune at 61 frequencies with 30 passing points and 31 flagged readings](images/seat.png)

This includes the room. Dots passed all three checks. The rising and falling passes agreed within 1 dB in each run, the two reference runs agreed within 1 dB, and the local signal margin exceeded 20 dB. Crosses failed at least one check. Zero is the mean of the passing points from 800 to 1,600 Hz.

[All 61 points and reference runs](data/seat-all.csv) · [30 passing points](data/seat.csv)

### Earlier tune from 20 Hz to 20 kHz

![Rising and falling in-room sweeps at 3 feet before the final EQ and delay changes](images/desk-full.png)

These [two sweeps](data/desk-full.csv) predate the saved tune. Both use the same reference, their combined mean from 800 to 1,600 Hz. They disagree by 6.6 dB near 32 Hz. Don't use this graph to rate bass extension.

### Gated response at three angles

![Earlier measured response at the center and 30 degrees left and right](images/response.png)

I placed the speaker at the desk edge and pointed the mic between the drivers from 30 inches away. For the side measurements, the mic sat 15 inches to either side and 26 inches out. I checked the diagonal with a tape measure and repeated both sides.

The 2.6 ms gate limits room reflections. I used only 800 Hz to 12 kHz for these curves. For each angle, take the median of six sweeps at each frequency, then subtract the mean from 800 to 1,600 Hz. Pool the three angles and calculate the root mean square of those dB values. It fell from **1.29 dB to 0.84 dB** with the revised tune. That's a measure of variation, not a ±0.84 dB guarantee.

[Six sweeps per angle](data/sweeps.csv) · [Normalized traces](data/response.csv)

The two reference runs bracket the trial. The trial became the saved profile.

## Bass response

![Near-field bass level at 32% peak input, relative to 100 Hz](images/bass.png)

I moved the mic to 1 inch from the woofer dome. At 32% peak input, 56 Hz measured **6.3 dB below 100 Hz**. At 68 Hz the difference was **2.6 dB**. This close-up test and the gated measurements have different distances and references. These bursts stop at 160 Hz. The estimate above uses a separate 5 mm test that reaches 1 kHz.

## Distortion

![Harmonic distortion at three input levels between 50 and 160 Hz](images/distortion.png)

The [bass data](data/bass.csv) include all five input levels. The Mac sent 250 ms bursts over AirPlay at 44.1 kHz, with 150 ms pauses. Receiver volume was −5.62 dB. Percentages in the legend describe digital peak input, separate from the volume slider.

Each point averages an ascending and descending pass. The distortion trace combines harmonics 2 through 5 by root sum of squares. At 88% input, the result was **7.34% at 56 Hz** and **1.71% at 100 Hz**. That difference is one reason the controller backs off deep bass before reducing gain at higher frequencies.

## Why the woofer gets a delay

![Average vertical spread near the crossover for 0, 45, 68, and 113 microseconds of delay](images/delay.png)

I tried four woofer delays with the earlier EQ. The mic stayed 30 inches out at three heights, centered and 5 inches above and below. For each frequency from 1.6 to 2.5 kHz, take the difference between the loudest and quietest height. Average those differences. The smallest spread was **0.89 dB at 68 µs**. I kept that delay in the final profile.

[Delay sweeps](data/delay.csv)

## Why we cut 3.1 kHz

![Measured response compared with the predicted effect of the 3.1 kHz cut](images/presence.png)

A listener described the treble as whiny. All three angles showed a small rise near 3.1 kHz. Balanced includes this cut by default. The `cut` mode keeps only this adjustment. Both apply a narrow [peaking filter](https://www.w3.org/TR/audio-eq-cookbook/) to both drivers before the crossover. It lowers the level at 3.1 kHz by 2 dB with Q 5.

The blue line shows the calculated change to the on-axis curve at fixed gain. We verified the filter in software. The [new gated measurement](measurements.md#crossover-and-treble) includes this cut and the 145 Hz adjustment.

## What the simulation tells you

We screened 500,000 combinations of gain, frequency splits, and recovery settings. We rendered 2,074 candidates sample by sample and compared five finalists on 24 fresh inputs. Pria8 gained a median 0.24 dB in deep bass and 0.50 dB in the mids over Pria7 in paired tests. The largest midrange change over 50 ms rose from 0.122 to 0.169 dB.

Those are electrical predictions. They don't replace the mic results. The control model targets 4.2 mm of travel and 18.8 V peak. Stress tests reached 4.44 mm and 19.45 V in simulation. Treat the extra gain as an experiment.
