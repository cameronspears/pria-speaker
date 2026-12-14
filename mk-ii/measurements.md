# How Pria Mk II measures

One sealed cabinet, no batting, one calibrated miniDSP UMIK-1, and one room. The plots show relative levels. They don't establish maximum SPL, continuous output, or how another room will sound.

[Build guide](build.md) · [Setup](setup.md) · [Download the data](data/)

## Frequency response

![Measured startup response at the center and 30 degrees left and right](images/response.png)

I placed the speaker at the desk edge and pointed the mic between the drivers from 30 inches away. For the side measurements, the mic sat 15 inches to either side and 26 inches out. I checked the diagonal with a tape measure and repeated both sides.

The 2.6 ms gate limits room reflections. I used only 800 Hz to 12 kHz for these curves. For each angle, take the median of six sweeps at each frequency, then subtract the mean from 800 to 1,600 Hz. Pool the three angles and calculate the root mean square of those dB values. It fell from **1.29 dB to 0.84 dB** with the revised tune. That's a measure of variation, not a ±0.84 dB guarantee.

[Six sweeps per angle](data/sweeps.csv) · [Normalized traces](data/response.csv) · [Listening seat](data/seat.csv)

The two reference runs bracket the trial. The trial became the saved profile. The seat file includes only points where the passes and reference checks agreed within 1 dB and the local signal margin exceeded 20 dB.

## Bass response

![Near-field bass level at 32% peak input, relative to 100 Hz](images/bass.png)

I moved the mic to 1 inch from the woofer dome. At 32% peak input, 56 Hz measured **6.3 dB below 100 Hz**. At 68 Hz the difference was **2.6 dB**. This close-up test and the gated measurements have different distances and references. Joining them would give a misleading full-range curve.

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
