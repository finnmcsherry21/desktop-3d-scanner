# Assembly (Rev 3)

The picture version is [ASSEMBLY_GUIDE.pdf](ASSEMBLY_GUIDE.pdf). Hardware is listed in [CAD/BOM.csv](../CAD/BOM.csv).

![Build sequence](assembly_steps.png)

## Print

Open `CAD/DesktopScanner_P2S_PLA_0.4.3mf` in Bambu Studio. All PLA, 0.4 mm nozzle, 0.20 mm layers, no supports. Settings are stored in the file.

![Print plates](plate_layout.png)

| Plate | Parts | PLA | Time |
|---|---|---|---|
| 1 | Base front, 2 splice bars, motor deck | 376 g | 11.5 h |
| 2 | Base rear | 351 g | 10.3 h |
| 3 | Platter | 235 g | 7.9 h |
| 4 | Two arm halves | 221 g | 9.5 h |
| 5 | Phone vise, battery hatch | 157 g | 6.3 h |
| 6 | Knobs, clamp screw, thumbwheel, camera stop, pinion, pins | 50 g | 2.8 h |

Masses and times are slicer estimates.

- **Print plate 6 first.** It is the cheapest check of your fits: try a bearing on an axle pin and the pinion on the motor shaft before the long plates.
- **Clear the thin membranes.** Some stepped holes have a 0.2 mm skin so they print without support. Push the screw or a 3 mm drill through.
- **Expect rough undersides on the base bridges.** The slicer flagged long bridges on both base halves. The widest is about 13 mm, inside the 30 mm Bambu gives for PLA.

## Heat-set inserts

| Where | Insert | Qty |
|---|---|---|
| Motor posts, inside the base | M3x6x4.2 | 4 |
| Battery hatch screws | M3x6x4.2 | 2 |
| Arm half | M3x6x4.2 | 4 |
| Camera stop holes, under the arm deck | M3x6x4.2 | 2 |
| Arm deck seam | M2x6x3.2 | 1 |
| Vise shoe | M4x8x6 | 2 |

Set them at about 225 °C and hold them flush until cool.

## Build

1. **Join the base.** Press two 6 x 30 mm dowels into one half and push the halves together. Drop eight M3 nuts into the two splice bars and pull them down with eight M3x12 screws from below.
2. **Motor and pinion.** Bolt the motor under the deck with four M3x8. Bolt the deck to its posts with four M3x12. Slide the pinion on and tighten the grub screw onto the flat of the shaft.
3. **Bearings.** Put six 608ZZ on the printed axle pins and drop them into the slotted posts. Press the seventh into the centre seat.
4. **Electronics.** Set the regulator to 5.00 V before connecting the ESP32. Lay in the boards with the ESP32's USB socket at the rear wall. Wire from [WIRING.md](WIRING.md).
5. **Platter.** Lower it onto the rollers with the pilot pin in the centre bearing. Turn it by hand until the teeth drop into mesh. Glue on the calibration mat, printed at 100%.
6. **Battery and feet.** Slide the pack in from below, plug it into the power jack through the opening, hook the hatch and add two M3x8. Stick on the six 12 mm feet. For a wall adapter, mount the jack in the rear port instead; leave the pack in as weight, unplugged.
7. **Arm.** Press the 1/4"-20 x 3/4" bolt into the thumbwheel. Trap the wheel between the arm halves, then add four M3x18 and one M2x20. The bolt should stand about 4.4 mm above the deck.
8. **Hang the arm.** Put an M4x45 through the pivot with a nut, snug but free to swing. Press the M4x50 into the knob. Push it through the hole for your angle and turn it into the captive nut on the far side.
9. **Phone vise.** Press a 1/4"-20 nut into the shoe and bolt the body to it with two M4x30. Slide the clamp screw in, lock it with two 2 x 10 mm pins, and wind the jaw on. Stick foam on the jaws, lips and ledge.

## Swap the phone and the camera

**Phone:** hook the vise over the back edge of the deck and turn the thumbwheel until it is snug. Open the jaw, stand the phone on the ledge, and turn the side knob until it is firm. Tug the phone before you let go.

**Camera:** undo the thumbwheel and lift the vise off. Put foam on the deck, set the camera on it and turn the wheel into its tripod socket. Bolt on the camera stop with two M3x8 if the body can twist.

**Changing the angle:** hold the arm with one hand before you pull the lock bolt. Without it the arm swings freely.
