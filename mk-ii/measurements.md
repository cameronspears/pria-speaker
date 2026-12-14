# How Pria Mk II measures

One sealed cabinet, no batting, one calibrated miniDSP UMIK-1, and one room. The plots show relative levels. They don't establish maximum SPL, continuous output, or how another room will sound.

[Build guide](build.md) · [Setup](setup.md) · [Download the data](data/)

## Frequency response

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

![Measured startup response at the center and 30 degrees left and right](images/response.png)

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

Each point averages an ascending and descending pass. The distortion trace combines harmonics 2 through 5 by root sum of squares. At 88% input, the result was **7.34% at 56 Hz** and **1.71% at 100 Hz**. That difference is one reason the optional controller backs off deep bass before reducing gain at higher frequencies.

## Why the woofer gets a delay

![Average vertical spread near the crossover for 0, 45, 68, and 113 microseconds of delay](images/delay.png)

I tried four woofer delays with the earlier EQ. The mic stayed 30 inches out at three heights, centered and 5 inches above and below. For each frequency from 1.6 to 2.5 kHz, take the difference between the loudest and quietest height. Average those differences. The smallest spread was **0.89 dB at 68 µs**. I kept that delay in the final profile.

[Delay sweeps](data/delay.csv)

## Why there's a second listening mode

![Measured response compared with the predicted effect of the 3.1 kHz cut](images/presence.png)

A listener described the treble as whiny. All three angles showed a small rise near 3.1 kHz. The optional `cut` mode applies a narrow [peaking filter](https://www.w3.org/TR/audio-eq-cookbook/) to both drivers before the crossover. It lowers the level at 3.1 kHz by 2 dB with Q 5.

The blue line shows the calculated change to the on-axis curve at fixed gain. We verified the filter in software. We haven't repeated the mic sweeps with it active. Try [both modes](setup.md#compare-the-optional-controller) at the same volume.

## What the simulation tells you

We screened 500,000 combinations of gain, frequency splits, and recovery settings. We rendered 2,074 candidates sample by sample and compared five finalists on 24 fresh inputs. Pria8 gained a median 0.24 dB in deep bass and 0.50 dB in the mids over Pria7 in paired tests. The largest midrange change over 50 ms rose from 0.122 to 0.169 dB.

Those are electrical predictions. They don't replace the mic results. The control model targets 4.2 mm of travel and 18.8 V peak. Stress tests reached 4.44 mm and 19.45 V in simulation. Treat the extra gain as an experiment.
