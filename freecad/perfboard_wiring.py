"""Generator for perfboard_wiring.FCStd - the build drawing for one zone's
level-shifter perfboard (the board in each Pico_module's cradle,
pico_modules.FCStd).

It is a picture to build from, not a printed part: a 25 x 34.5 mm perfboard
(9 x 12 holes on 2.54 mm, columns A-I, rows 1-12 with row 1 on the Pico side),
its parts on top, and its wiring as bare tinned wire on the underside,
coloured by net. Look at it from below (View -> Standard views -> Bottom) to
see the wiring; the board is drawn see-through. Remember the underside view is
mirrored left-right compared with the top.

Circuit (one 74AHCT125 per zone, only gate 1 used):
  Pico GP0 --+-- U1 pin 2 (1A)     U1 pin 3 (1Y) -- R1 100R --+-- J1 DATA -> trunk data wire
             |                                               |
           R2 10k                                       D1 P6KE6.8A (band to DATA)
             |                                               |
            GND                                             GND
  Pico VBUS (pin 40) -- U1 pin 14 (VCC), C1 100 nF + C2 10 uF to GND
  U1 pin 1 (1OE) to GND: gate 1 always on.
  Unused gates 2-4: inputs (pins 5, 9, 12) and enables (pins 4, 10, 13) to GND;
  their outputs (pins 6, 8, 11) are left unconnected.
  The trunk's GND goes to the 12V buck's ground, not to this board.

Run headless to regenerate (colours are only saved when run in the GUI):
  freecadcmd perfboard_wiring.py
or in FreeCAD: Macro -> Macros... -> perfboard_wiring.py -> Execute.
"""

import os

import FreeCAD as App
import Part
from FreeCAD import Vector as V

DOC_NAME = "perfboard_wiring"
FONT = "/System/Library/Fonts/Supplemental/Arial.ttf"

PITCH = 2.54
COLS, ROWS = 9, 12
BOARD_W, BOARD_L, BOARD_T = 25.0, 34.5, 1.6
GRID_X0, GRID_Y0 = 2.34, 2.3          # first hole from the left / Pico-side edge
WIRE_D = 0.6                          # bare tinned wire on the underside
WIRE_Z = -0.45                        # its centre, just under the board
COL_NAMES = "ABCDEFGHI"

NET_COLOURS = {
    "GND": (0.08, 0.08, 0.08),
    "VCC": (0.85, 0.1, 0.1),
    "IN": (0.95, 0.8, 0.1),
    "OUT": (0.15, 0.4, 0.95),
    "DATA": (0.1, 0.7, 0.2),
}
PART_COLOUR = (0.35, 0.35, 0.4)
BOARD_COLOUR = (0.85, 0.7, 0.45)
TEXT_COLOUR = (0.1, 0.1, 0.1)


def hole(name):
    """'C4' -> (x, y) of that hole's centre."""
    c = COL_NAMES.index(name[0])
    r = int(name[1:]) - 1
    return GRID_X0 + c * PITCH, GRID_Y0 + r * PITCH


# U1 74AHCT125: pins 1-7 along row 4 (B..H), pins 14..8 along row 7 (B..H);
# the notch is at column A. Pin n's hole:
U1_PINS = {n: COL_NAMES[n] + "4" for n in range(1, 8)}
U1_PINS.update({n: COL_NAMES[15 - n] + "7" for n in range(8, 15)})

# Underside wiring: each run is a polyline through holes.
RUNS = [
    # GND: Pico GND lands at B1, joins column A's bus into the row-5 bus under U1,
    # pins 1, 4, 5, 7 down to it; the row-6 bus for pins 13, 12, 10, 9;
    # columns C and D up to C1, C2 and D1.
    ("GND", ["B1", "B2"]),
    ("GND", ["A2", "A5"]),
    ("GND", ["A5", "H5"]),
    ("GND", ["B2", "A2"]),
    ("GND", ["B4", "B5"]), ("GND", ["E4", "E5"]), ("GND", ["F4", "F5"]), ("GND", ["H4", "H5"]),
    ("GND", ["F5", "F6"]),
    ("GND", ["C6", "G6"]),
    ("GND", ["C7", "C6"]), ("GND", ["D7", "D6"]), ("GND", ["F7", "F6"]), ("GND", ["G7", "G6"]),
    ("GND", ["C7", "C11"]),
    ("GND", ["D7", "D9"]),
    # VCC: Pico VBUS lands at A8, then pin 14 and up column B to C1 and C2.
    ("VCC", ["A8", "B8"]),
    ("VCC", ["B7", "B11"]),
    # IN: Pico GP0 lands at C1, past R2 at C2, to pin 2.
    ("IN", ["C1", "C4"]),
    # OUT: pin 3 to R1's left lead at E3.
    ("OUT", ["D4", "D3", "E3"]),
    # DATA: R1's right lead (I3) up column I to J1's DATA pin, with D1's band end.
    ("DATA", ["I3", "I12"]),
    ("DATA", ["H9", "I9"]),
]

# Flying leads from the Pico, on top of the board: (net, hole, label)
LEADS = [
    ("IN", "C1", "Pico GP0"),
    ("GND", "B1", "Pico GND"),
    ("VCC", "A8", "Pico VBUS (pin 40)"),
]

BOM = [
    "U1  74AHCT125 (DIP-14), notch to column A: pin 1 B4 ... pin 7 H4, pin 8 H7 ... pin 14 B7",
    "R1  100 ohm 1/2 W (6 mm body), lying along row 3 in front of U1: E3 - I3",
    "R2  10 k pull-down, standing: B2 - C2",
    "C1  100 nF ceramic: B9 - C9",
    "C2  10 uF 16 V electrolytic, + at B11: B11 - C11",
    "D1  P6KE6.8A TVS, band (cathode) at H9: D9 - H9",
    "J1  2-way 5.08 mm pluggable terminal, wire entry to the wall: G12 = not connected, I12 = DATA to trunk",
    "Leads from the Pico (insulated, on top): GP0 -> C1, GND -> B1, VBUS (pin 40) -> A8",
    "",
    "Underside (bare tinned wire; view from below is mirrored):",
    "GND   B1-B2, A2-A5, A5-H5 (row 5, under U1), B2-A2, B4-B5, E4-E5, F4-F5, H4-H5,",
    "      F5-F6, C6-G6 (row 6, under U1), C7-C6, D7-D6, F7-F6, G7-G6, C7-C11, D7-D9",
    "VCC   A8-B8, B7-B11",
    "IN    C1-C4",
    "OUT   D4-D3-E3",
    "DATA  I3-I12 (up column I), H9-I9",
    "Unused U1 outputs G4 (pin 6), H7 (pin 8), E7 (pin 11): no connection.",
    "Trunk GND goes to the 12V buck's ground, not to this board.",
]


class Drawing:
    def __init__(self, doc):
        self.doc = doc
        self.groups = {}
        self.colours = {}

    def add(self, group, name, shape, colour, transparency=0):
        o = self.doc.addObject("Part::Feature", name)
        o.Shape = shape
        if group not in self.groups:
            self.groups[group] = self.doc.addObject("App::DocumentObjectGroup", group)
        self.groups[group].addObject(o)
        self.colours[o.Name] = (colour, transparency)
        return o


def wire_segment(p, q, z, d):
    a, b = V(p[0], p[1], z), V(q[0], q[1], z)
    length = (b - a).Length
    seg = Part.makeCylinder(d / 2, length, a, b - a)
    return seg.fuse(Part.makeSphere(d / 2, b)).fuse(Part.makeSphere(d / 2, a))


def text(s, x, y, z, size):
    """Flat text (0.15 mm thick) whose baseline starts at (x, y, z)."""
    if not s.strip():
        return None
    faces = []
    for char in Part.makeWireString(s, FONT, size, 0):
        if char:
            try:
                faces.append(Part.makeFace(char, "Part::FaceMakerBullseye"))
            except Exception:
                pass
    if not faces:
        return None
    shape = Part.makeCompound(faces).extrude(V(0, 0, 0.15))
    shape.translate(V(x, y, z))
    return shape


def axial(a, b, body_d, body_l, z):
    """Axial part (resistor, diode) lying between holes a and b, leads bent down."""
    (x1, y1), (x2, y2) = hole(a), hole(b)
    p, q = V(x1, y1, 0), V(x2, y2, 0)
    d = q - p
    mid = (p + q) * 0.5
    u = V(d).normalize()
    body = Part.makeCylinder(body_d / 2, body_l, mid - u * (body_l / 2) + V(0, 0, z), u)
    leads = [Part.makeCylinder(0.3, z, V(x1, y1, BOARD_T), V(0, 0, 1)),
             Part.makeCylinder(0.3, z, V(x2, y2, BOARD_T), V(0, 0, 1)),
             wire_segment((x1, y1), (x2, y2), BOARD_T + z, 0.6)]
    return body, Part.makeCompound(leads)


def build(doc):
    dw = Drawing(doc)
    top = BOARD_T

    # Board with its 99 holes.
    board = Part.makeBox(BOARD_W, BOARD_L, BOARD_T)
    holes = [Part.makeCylinder(0.5, BOARD_T + 2, V(*hole(COL_NAMES[c] + str(r + 1)), -1))
             for c in range(COLS) for r in range(ROWS)]
    dw.add("Board", "Perfboard", board.cut(Part.makeCompound(holes)), BOARD_COLOUR, transparency=55)

    # Hole names round the edge: columns along the far (wall) side and the
    # Pico side, rows along the left.
    for c in range(COLS):
        x, _ = hole(COL_NAMES[c] + "1")
        for y in (-2.6, BOARD_L + 0.9):
            t = text(COL_NAMES[c], x - 0.45, y, top, 1.4)
            if t:
                dw.add("Labels", "Col_%s_%d" % (COL_NAMES[c], int(y)), t, TEXT_COLOUR)
    for r in range(ROWS):
        _, y = hole("A%d" % (r + 1))
        t = text(str(r + 1), -3.4 if r + 1 >= 10 else -2.4, y - 0.5, top, 1.4)
        if t:
            dw.add("Labels", "Row_%d" % (r + 1), t, TEXT_COLOUR)

    # U1 74AHCT125.
    bx0, _ = hole("B4")
    bx1, _ = hole("H4")
    _, y4 = hole("B4")
    _, y7 = hole("B7")
    cx, cy = (bx0 + bx1) / 2, (y4 + y7) / 2
    body = Part.makeBox(19.4, 6.35, 3.3, V(cx - 9.7, cy - 3.175, top + 0.6))
    body = body.cut(Part.makeCylinder(1.0, 1, V(cx - 9.7, cy, top + 3.3), V(0, 0, 1)))       # notch
    body = body.cut(Part.makeCylinder(0.45, 1, V(bx0, cy - 1.6, top + 3.7), V(0, 0, 1)))     # pin-1 dot
    dw.add("Parts", "U1_74AHCT125", body, PART_COLOUR)
    pins = [Part.makeBox(0.5, 0.5, 1.2, V(hole(h)[0] - 0.25, hole(h)[1] - 0.25, top))
            for h in U1_PINS.values()]
    dw.add("Parts", "U1_pins", Part.makeCompound(pins), (0.75, 0.75, 0.75))

    # R1 100R 1/2 W along row 3, D1 TVS along row 9, R2 standing.
    b, l = axial("E3", "I3", 2.5, 6.5, 1.4)
    dw.add("Parts", "R1_100R", b, (0.55, 0.75, 0.9))
    dw.add("Parts", "R1_leads", l, (0.75, 0.75, 0.75))
    b, l = axial("D9", "H9", 3.6, 7.6, 2.0)
    band = Part.makeCylinder(1.85, 1.2, V(hole("H9")[0] - 3.0, hole("H9")[1], top + 2.0), V(1, 0, 0))
    dw.add("Parts", "D1_P6KE6p8A", b, (0.15, 0.15, 0.15))
    dw.add("Parts", "D1_band", band, (0.9, 0.9, 0.9))
    dw.add("Parts", "D1_leads", l, (0.75, 0.75, 0.75))
    x, y = hole("B2")
    dw.add("Parts", "R2_10k", Part.makeCylinder(1.25, 6.0, V(x, y, top + 0.5)), (0.55, 0.75, 0.9))
    x2, y2 = hole("C2")
    dw.add("Parts", "R2_leads", Part.makeCompound([
        Part.makeCylinder(0.3, 0.5, V(x, y, top)),
        Part.makeCylinder(0.3, 7.5, V(x2, y2, top)),
        wire_segment((x, y), (x2, y2), top + 7.5, 0.6)]), (0.75, 0.75, 0.75))

    # C1 100 nF disc, C2 10 uF radial.
    (x1, y1), (x2, y2) = hole("B9"), hole("C9")
    dw.add("Parts", "C1_100nF", Part.makeBox(4.0, 2.2, 4.0, V((x1 + x2) / 2 - 2, y1 - 1.1, top + 1.5)),
           (0.85, 0.55, 0.15))
    (x1, y1), (x2, y2) = hole("B11"), hole("C11")
    dw.add("Parts", "C2_10uF", Part.makeCylinder(2.5, 7.0, V((x1 + x2) / 2, y1, top + 0.5)), (0.15, 0.2, 0.55))

    # J1 2-way terminal over G12 / I12, wire entry towards the wall (+Y).
    (gx, gy), (ix, iy) = hole("G12"), hole("I12")
    term = Part.makeBox(10.2, 7.6, 10.0, V((gx + ix) / 2 - 5.1, gy - 3.8, top))
    for px in (gx, ix):
        term = term.cut(Part.makeBox(3.2, 4, 3.2, V(px - 1.6, gy + 1.0, top + 2.0)))           # wire entries
        term = term.cut(Part.makeCylinder(1.4, 3, V(px, gy - 0.8, top + 8.0)))                  # screws
    dw.add("Parts", "J1_terminal", term, (0.1, 0.45, 0.2))

    # Underside wiring by net.
    for i, (net, path) in enumerate(RUNS, start=1):
        pts = [hole(h) for h in path]
        segs = [wire_segment(pts[k], pts[k + 1], WIRE_Z, WIRE_D) for k in range(len(pts) - 1)]
        dw.add("Wiring_underside", "%s_%d" % (net, i), Part.makeCompound(segs), NET_COLOURS[net])
    # Solder blobs on every hole a wire or lead uses.
    used = {h for _, path in RUNS for h in path} | set(U1_PINS.values())
    blobs = [Part.makeSphere(0.65, V(hole(h)[0], hole(h)[1], -0.2)) for h in used]
    dw.add("Wiring_underside", "Solder_joints", Part.makeCompound(blobs), (0.8, 0.8, 0.82))

    # Leads from the Pico: insulated wires arriving over the Pico-side edge.
    for net, h, label in LEADS:
        x, y = hole(h)
        lead = Part.makeCompound([
            wire_segment((x, -9.0), (x, y), top + 2.5, 1.4),
            Part.makeCylinder(0.7, 2.5, V(x, y, top)),
        ])
        dw.add("Pico_leads", "Lead_%s" % net, lead, NET_COLOURS[net])
        t = text(label, x - 1.0, -12.5 - 2.2 * LEADS.index((net, h, label)), top, 1.3)
        if t:
            dw.add("Labels", "Lead_label_%s" % net, t, NET_COLOURS[net])

    # Reference designators on the board, and the parts list beside it.
    for ref, h, dx, dy in [("U1", "D5", 0.6, 0.6), ("R1", "G2", -1.0, -0.9), ("R2", "B2", -0.9, -2.1),
                           ("C1", "B9", -0.9, -2.0), ("C2", "B11", -3.0, -3.6), ("D1", "E9", 0, -2.2),
                           ("J1", "G12", -4.8, -1.0)]:
        x, y = hole(h)
        t = text(ref, x + dx, y + dy, top + (5.2 if ref == "U1" else 0.02), 1.2)
        if t:
            dw.add("Labels", "Ref_%s" % ref, t, TEXT_COLOUR)
    for i, line in enumerate(BOM):
        colour = TEXT_COLOUR
        for net in NET_COLOURS:
            if line.startswith(net + " "):
                colour = NET_COLOURS[net]
        t = text(line, BOARD_W + 8, BOARD_L - 1.5 - i * 2.2, 0, 1.3)
        if t:
            dw.add("Labels", "BOM_%02d" % (i + 1), t, colour)
    t = text("Zone level shifter - one per Pico module (top view; Pico side at the bottom)",
             0, BOARD_L + 4.5, 0, 1.8)
    dw.add("Labels", "Title", t, TEXT_COLOUR)
    return dw


def out_dir():
    try:
        return os.path.dirname(os.path.abspath(__file__))
    except NameError:
        return os.path.expanduser("~/git-projects/yard-lighting/freecad")


def main():
    path = os.path.join(out_dir(), DOC_NAME + ".FCStd")
    if DOC_NAME in App.listDocuments():
        App.closeDocument(DOC_NAME)
    doc = App.newDocument(DOC_NAME)
    dw = build(doc)
    doc.recompute()
    if App.GuiUp:
        import FreeCADGui as Gui
        for name, (colour, transparency) in dw.colours.items():
            vo = doc.getObject(name).ViewObject
            vo.ShapeColor = colour
            vo.Transparency = transparency
        Gui.activeDocument().activeView().viewTop()
        Gui.SendMsgToActiveView("ViewFit")
    doc.saveAs(path)
    App.Console.PrintMessage("perfboard wiring written to %s\n" % path)
    return doc, dw


# freecadcmd runs a script with __name__ set to its file name, not "__main__".
if __name__ in ("__main__", "perfboard_wiring") or App.GuiUp:
    main()
