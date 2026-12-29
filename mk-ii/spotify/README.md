# Pria Mark II with Spotify Connect

**Have a speaker and its QR card?** Keep your home Wi-Fi password handy. You can set up the speaker with your phone. You won’t need a computer, a separate setup app or a button on your router.

## Connect to Wi-Fi

1. **Plug Pria into wall power.** Keep your phone on home Wi-Fi. Scan the printed code with your camera and open the page in your browser.
2. **Join Pria.** Tap **Copy Pria’s password**. In your phone’s Wi-Fi settings, find the locked `Pria-…` network named on the page. It may take a few minutes to appear. Tap it and paste the password. Stay connected if your phone says “No Internet.” Stop if the network has no lock or you see a security warning.
3. **Choose your home network.** Return to the browser and tap **I joined Pria**. Pick your network from the list, enter **your home Wi-Fi password** and tap **Connect Pria**.
4. **Switch your phone back to home Wi-Fi.** Play a song in Spotify, tap **Devices** and choose **Pria**.

**Keep the card private.** It belongs to this speaker. The address of the setup page alone won’t work. If you move or change routers, plug Pria in where the old network is out of range and scan the same card.

### If setup stops

- **Your network is missing.** Pria looks for visible 2.4 GHz networks on channels 1–12 with WPA2 Personal and AES. If three access points share a name, you’ll see it once. Tap **Scan again** to refresh the list.
- **Wrong password.** Stay on the page, correct your home Wi-Fi password and try again.
- **You lost contact after tapping Connect Pria.** Rejoin home Wi-Fi on your phone and check Spotify first. The speaker may have switched networks before the page received its answer.
- **The page timed out.** Tap **Start again** on the page.
- **You closed the page.** Check Spotify. If Pria still needs setup, scan the same card again.

## Building one

The [four-post panel](../print/README.md#arylic-amp-v4) fits the Arylic Up2Stream Amp V4. The speaker uses the same sealed body, Peerless SDS-100F25CP09-04 woofer and DX20BF00-04 tweeter as the [AirPlay version](../build.md). See [Arylic’s board drawings](https://developer.arylic.com/manuals/) to check the revision.

**There’s no public installer for a stock Amp V4.** The prototype runs custom software on two chips. The A31 handles Wi-Fi and Spotify Connect. The audio processor runs Smooth, with one amplified channel per driver. You can [run the audio firmware test](../firmware/amp-v4/) on your computer without a speaker. The [setup source and simulator](setup/README.md) let you test the phone flow without owning a board.

> [!WARNING]
> Leave the drivers disconnected on a stock board. Pria relies on a digital crossover to keep bass out of the tweeter. The ESP32 firmware and installer only work with the Louder board.

On the verified prototype, the switch stays in **Stereo**. With the green screws facing you and the power jack on the right, the terminals run from left to right in this order.

| 1 · L− | 2 · L+ | 3 · R− | 4 · R+ |
| --- | --- | --- | --- |
| Woofer − | Woofer + | Tweeter − | Tweeter + |

Disconnect wall power and USB before handling the wiring. Keep the two negative leads separate from each other and from ground.

## What we tested

| Check | Result |
| --- | --- |
| Listening | Both drivers played Spotify on 24 V wall power with USB disconnected. We verified USB recovery on the audio processor. This was before the Wi-Fi update. |
| Smooth tuning | Across [412 digital comparisons](../data/converter.csv) with the scaled Louder controller, the largest difference was under one sample count per channel. The [microphone sweeps](../measurements.md) used the Louder board. |
| Spotify identity | The assembled speaker kept its Spotify device ID after the Wi-Fi update, a restart and a move to an iPhone hotspot. The Mac supplied the hotspot details. |
| Setup network | With the hotspot off, we restarted the speaker. A Mac saw it in 49 of 49 scans. A second radio reported WPA2 Personal with AES in [all 49 paired readings](../data/setup-radio.csv) over 340 seconds. Gaps between samples reached 14.924 seconds. |
| Phone setup | An iPhone scanned an on-screen code and moved the spare board to home Wi-Fi. The spare rejoined after a power cut with the same Spotify ID. Its audio processor runs a silent diagnostic. |

We haven’t tested the printed card on a phone, setup on a physical Android device or playback after the Wi-Fi update. We haven’t measured whether the two amplifiers sound the same at full volume.

[Back to Pria](../../README.md) · [Print the panel](../print/README.md#arylic-amp-v4) · [Run the simulation](setup/README.md)
