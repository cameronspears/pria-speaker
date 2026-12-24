# Print Pria Mark II

**Choose the rear panel by amplifier.** Both versions use the same sealed body, flush front and optional tweeter fit test. Check your board before printing the fourth part.

| Shared part | Bambu Studio | Other slicers | Time | PETG |
| --- | --- | --- | ---: | ---: |
| Tweeter fit test | [3MF](fit.3mf) | [STL](fit.stl) | 1.1 h | 22 g |
| Body with two braces | [3MF](body.3mf) | [STL](body.stl) | 26 h | 786 g |
| Front | [3MF](front.3mf) | [STL](front.stl) | 6.4 h | 174 g |

## Arylic Amp V4

**[Download the Amp V4 project](amp-v4/Pria_Mark_II_Amp_V4.3mf)** · [STL](amp-v4/Pria_Mark_II_Amp_V4.stl) · [Fit report](amp-v4/fit.json) · [Slice report](amp-v4/slice.json)

The [Spotify prototype](../spotify/README.md) uses a four-post tray. I installed the board in the cabinet with this print. The fit report records the model before printing. Check your particular cables.

Print with the **outside face down**. The Bambu Studio project uses an X2D with a 0.4 mm nozzle, black PETG Basic, three walls, 30% infill and no supports or brim. The slicer estimated **2 hours 54 minutes and 56.7 g**. Open the 3MF as a project and check the printer, plate and filament before slicing. For the STL, use millimeters and drop the part to the bed without scaling.

### Check the fit

1. Disconnect USB and wall power. Viewed from outside the cabinet, the round power opening sits on the right. The micro-USB opening sits just left of center. The heatsink faces up.
2. Line up all four mounting holes. Remove the board before installing four Ruthex M3×5.7 inserts. Choose screws that grip without bottoming out. Keep the antennas clear.
3. Seat the green terminal block. Route the four insulated wires up over the power jack, then down to the cabinet hole. Stack them in two pairs at the hole. Leave slack and keep the vents clear.
4. Check that the straight DC plug seats as deeply as it does on the bare board. Check the USB plug and all four cabinet screws too. Stop if the panel bows, pinches a wire or pulls on the green plug.

The green plug projects **11.54 mm** from the board. That leaves **11.46 mm** for the bend. I modeled four wires up to 2 mm in diameter including insulation, a 16 mm round power grip and a 14 × 8 mm USB grip. The tightest modeled bend radius was 4.31 mm. The smallest gap was 0.63 mm at the cabinet hole.

### Rebuild the panel

[panel.py](amp-v4/panel.py) checks the cable paths, standoffs and clearance against the published body. [tray.py](amp-v4/tray.py) defines the mounting points. From the repository root, run these commands in a Python environment with the listed packages. I used Python 3.9.6.

```sh
python3 -m pip install numpy==2.0.2 scipy==1.13.1 shapely==2.0.7 trimesh==4.7.4 manifold3d==3.5.2 rtree==1.4.1
out=$(mktemp -d)
python3 mk-ii/print/amp-v4/panel.py "$out/panel"
cmp "$out/panel/Pria_Mark_II_Amp_V4.stl" mk-ii/print/amp-v4/Pria_Mark_II_Amp_V4.stl
cmp "$out/panel/fit.json" mk-ii/print/amp-v4/fit.json
```

Both comparisons ran without differences on the build Mac. The script creates an STL and a fit report. It leaves the Bambu project unchanged.

## Louder ESP32-S3 Plus

> [!WARNING]
> The three-post AirPlay tray needs a redesign. It doesn't hold the board securely or leave enough space to seat the power plug. The Amp V4 tray won’t fit this board.

Keep [bay.3mf](bay.3mf) and [bay.stl](bay.stl) for reference only. [AirPlay parts and print settings](../build.md#print-the-parts) · [Back to Pria](../../README.md)
