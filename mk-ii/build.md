# Build Pria Mk II

> [!WARNING]
> **The rear tray (back panel) needs a redesign.** It doesn't support the amplifier securely or leave enough room to insert the DC plug fully. Unless you plan to redesign the tray, wait before ordering parts or printing the enclosure.
>
> **This build plays over AirPlay only.** The board and firmware don't offer native Spotify Connect or Bluetooth audio. You can't select Pria directly in Spotify on Android.

If you want to experiment, start with the tweeter fit test. If the driver doesn't sit flat, you've spent an hour on the problem instead of a day.

[Overview](../README.md) · [Setup](setup.md) · [Measurements](measurements.md)

## Shopping list

These quantities make one speaker. Prices are a US planning example in December 2026. Check the links for stock and local prices. I budgeted $20 for the supply and $15 for small parts. Tax, shipping, tools, and failed prints are extra.

![Parts budget, from the $29 amplifier down to the $15 hardware allowance](images/cost.png)

| Buy | What to check | USD |
|---|---|---:|
| 1 [Peerless SDS-100F25CP09-04](https://www.parts-express.com/Peerless-by-Tymphany-SDS-100F25CP09-04-SDS-Series-4-Woofer-4-Ohm-264-1011) | 4 Ω woofer, six holes, flats at top and bottom | $17.25 |
| 1 [Peerless DX20BF00-04](https://www.parts-express.com/Peerless-DX20BF00-04-3-4-Silk-Dome-Tweeter-4-Ohm-264-1472) | 4 Ω tweeter, 66.3 mm faceplate, three holes | $16.50 |
| 1 [Sonocotta Louder ESP32 Plus](https://lectronz.com/products/louder-esp32-plus) | Prototype board only. **ESP32-S3 Plus**, built-in antenna, TAS5825M, 85 × 56 mm A1. AirPlay only. | $29.00 |
| 1 enclosed, regulated DC adapter | 24 V, at least 2.5 A. Check plug clearance on your revised panel first. | $20.00 |
| Black PETG | 1.017 kg used at an assumed $20/kg | $20.34 |
| Fasteners, wire, jack, and seals | See below. Buying whole packs can cost more. | $15.00 |
| **Total** | Material used | **$118.09** |

Buying two full $20 spools brings the example total to **$137.75**.

The [board drawings](https://github.com/sonocotta/esp32-audio-dock) matter more than the product title. Check the three post locations before ordering another revision. Relative to the board corner by the connector edge, the holes are at (3.5, 3.5), (3.5, 52.5), and (61.5, 52.5) mm.

### Small parts

| Joint | M3 inserts | Suggested M3 screws |
|---|---:|---|
| Body to front | 6 | 6 × 12 mm, low head |
| Rear tray to body | 4 | 4 × 10 mm, socket head |
| Amplifier to tray | 3 | 3 × 6 mm, check board clearance |
| Woofer to front | 6 | 6 × 8 mm with washers |
| Tweeter to front | 3 | 3 × 8 mm, check the recess and grip on your driver |

Use **22 Ruthex RX-M3×5.7** heat-set inserts. The holes are about 4.15 mm across and 7 mm deep. Test each screw through its part before tightening. Aim for 3–5 mm of thread engagement. Shorten the screw or use a washer if it bottoms out. Keep screw heads clear of circuit traces.

- 1 × 8 mm closed-cell foam tape for the front joint and driver seals. Trim it to the flat land around the openings.
- Two pairs of flexible insulated speaker wire, a short DC pair rated for the supply current, heat-shrink, and sealant for the wire hole. Leave enough slack to lift the front and slide the tray out.
- A panel jack rated for the supply voltage and current. The hole is 11.8 mm across on a 2.2 mm mounting surface. The prototype used a 5.5 × 2.1 mm plug. The jack dimensions alone don't guarantee clearance. The board's own socket takes a 2.5 mm center pin. Use one power input at a time.
- Optional plug for the unused 8.6 mm button hole. The electronics compartment sits outside the sealed chamber.

Bring a 0.4 mm nozzle, a soldering iron with an insert tip, hex keys, wire strippers, a multimeter, a USB data cable, and a computer. A calibrated mic is optional.

## Print the parts

![Print time and material for the body, front, and tray](images/print.png)

Open a 3MF as a project in [Bambu Studio](https://github.com/bambulab/BambuStudio/releases). For a different printer, use the STL in millimeters and slice it with your own machine profile. The STLs retain bed coordinates. Center each part and drop it to the bed without scaling.

| Part | Files | Time | PETG |
|---|---|---:|---:|
| Optional tweeter fit test | [3MF](print/fit.3mf) · [STL](print/fit.stl) | 1.1 h | 22 g |
| Body | [3MF](print/body.3mf) · [STL](print/body.stl) | 26 h | 786 g |
| Front | [3MF](print/front.3mf) · [STL](print/front.stl) | 6.4 h | 174 g |
| Rear tray (reference only) | [3MF](print/bay.3mf) · [STL](print/bay.stl) | 2.8 h | 57 g |

The prototype used a Bambu Lab X2D, black PETG Basic, 0.20 mm layers, three walls, 30% infill, no brim, and no supports. The nozzle ran at 245 °C on layer one and 240 °C after that. Flow ratio was 0.93, fan 50–70%, retraction 1.2 mm at 50 mm/s. These are starting points for that combination.

Print the shell back down, the front driver pockets up, and leave the rear tray out until you resolve the fit issues. The body footprint is about 142 × 230 mm. Inspect the first layer and the two braces in the slicer preview. The optional coupon checks the tweeter's rim, mounting holes, and terminal cutouts. Include the foam when you check the height.

## Wire and assemble

![Exploded view from drivers through front and body to the rear tray](images/assembly.png)

1. Fit the inserts square and flush with a heated tip. Let each cool. Don't drive one through the bottom of a blind hole.
2. Dry-fit both drivers. The woofer flats face up and down. Line the tweeter terminals up with the side notches. Make sure the tabs clear the plastic.
3. **[Install and verify the firmware and crossover](setup.md) with both drivers disconnected.** Flash before mounting. The USB socket sits about 25.5 mm inside the rear opening.
4. Unplug USB and DC. **Stop here with the supplied tray.** With a revised panel, check that the board sits securely, all solder joints clear the posts, and the DC plug seats fully without force.
5. Fit the jack. Check the adapter polarity and identify the jack contacts with a multimeter. With power disconnected, wire positive to the board's positive DC terminal and negative to negative. Insulate both connections.

![Panel jack to DC input, A or L to the woofer, B or R to the tweeter, each with its own return wire](images/wiring.png)

6. Route two labeled pairs through the 6.4 mm hole next to the speaker terminals. Connect **A / L to the woofer** and **B / R to the tweeter**. Follow + and − on each pair. Keep both negative leads separate from each other and from ground. Leave the two outputs in stereo hardware mode. The software feeds the same mono signal to both filters.
7. Run the wires through the brace openings. Secure them clear of the woofer cone. Seal around the wires where they pass into the electronics bay. The rear tray needs no gasket.
8. Apply continuous foam seals under the driver flanges and around the front joint. Keep the screw holes clear. Fit the drivers, tighten opposite screws a little at a time, and fasten the front. Leave the sealed chamber empty. The measured build has no batting.
9. Check for loose strands and pinched leads. Close the rear tray and follow [first playback](setup.md#first-playback).

If you hear a buzz on bass notes, power down and check the wire seal, the foam joints, and whether a lead touches the cone or a brace. Don't add bass EQ to fix an air leak.
