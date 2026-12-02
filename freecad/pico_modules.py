"""Generator for pico_modules.FCStd - the hub box's Pico mounting plate, split
into one master plate and four identical plug-in zone modules (one per zone;
NUM_SLOTS below).

  * Master_plate - the 150 x 135 mm plate that sits in the hub box on the two
    picoboardsidebraces and the picocornerstand (box-part-mounts.FCStd), with
    the 15 x 15 mm corner notch for the box's brace. It carries four module
    slots along the wall edge, each with two M3 heat-set insert holes. There
    is no 5V strip: each module's 74AHCT125 runs from its own Pico's VBUS
    (pin 40), so the area right of the USB plugs is free for the cables to
    bend up to the hub.
  * Pico_module - print one per zone. A small plate holding one Pico 2 (on
    M2 standoffs, USB end at the front edge so it points into the box) and,
    behind it towards the box wall, a cradle for that zone's perfboard (one
    74AHCT125 and its parts, and the 2-way screw terminal the trunk's data
    wire lands on; the trunk's GND goes to the 12V buck's ground, not here),
    then a zip-tie anchor for that wire. The perfboard's layout and wiring
    are in perfboard_wiring.FCStd (perfboard_wiring.py). Two M3 screws hold it to the master
    plate, between the Pico and the perfboard.

The slot modules in the document are App::Links to Pico_module, placed by the
SLOT_* cells, so a change to the module shows in every slot.

The .FCStd it writes is a normal parametric FreeCAD document - edit THAT file,
not this script: every dimension is a cell in the "Params" spreadsheet, and
every part is a Part Box/Cylinder/Cut/Fusion whose sizes and positions are
expressions on those cells. Change a cell, press Recompute. Use File -> Export
on Master_plate / Pico_module to make STLs after editing.

Re-run this script only to regenerate from scratch (it won't overwrite an
existing .FCStd unless YARD_OVERWRITE=1 is set, so hand edits aren't lost):
  freecadcmd pico_modules.py

Coordinates: X runs along the 150 mm edge that sits against the box wall,
Y across the plate towards that wall, Z up. Facing the box, the wall edge
(Y = PLATE_L) is the plate's LEFT edge, X = 0 is its lower edge, the corner
notch is lower-left and the corner stand upper-right, and the USB ports point
right (-Y), towards the plate's right edge (Y = 0). Module-local coordinates:
X across
the module, Y from its front (USB) edge towards the wall.

The Pico 2 is the standard 51 x 21 mm board (holes 2.1 mm, 11.4 x 47 mm).
Defaults that were NOT measured and should be checked against the real parts:
PLATE_T, the corner-stand position and the perfboard size.
"""

import os
import re

import FreeCAD as App
from FreeCAD import Placement, Rotation
from FreeCAD import Vector as V

DOC_NAME = "pico_modules"
NUM_SLOTS = 4           # zones; the number of slot objects is fixed when the document is
                        # generated - keep the SLOTS cell equal to it

# (name, value or "=formula", note). Formulas may reference earlier names.
PARAMS = [
    # Master plate
    ("PLATE_W", 150.0, "master plate size along X - the box-wall edge (the plate's LEFT edge, facing the box)"),
    ("PLATE_L", 135.0, "master plate size along Y (Y = PLATE_L is the wall edge; Y = 0 is the right edge, facing the box)"),
    ("PLATE_T", 4.0, "master plate thickness (4 mm so the M3 inserts have something to bite)"),
    ("NOTCH", 15.0, "corner notch size (square), for the box's corner brace"),
    ("NOTCH_X", 0.0, "notch position X (0 = the lower-left corner, facing the box)"),
    ("NOTCH_Y", "=PLATE_L - NOTCH", "notch position Y (on the wall edge)"),
    ("STAND_X", "=PLATE_W - 7.5", "picocornerstand screw X (stand's 15 mm column centred under the corner opposite the notch)"),
    ("STAND_Y", 7.5, "picocornerstand screw Y (upper-right corner, facing the box)"),
    ("STAND_SCREW_D", 3.2, "clearance hole for the screw into the stand's 2.5 mm pilot"),

    # Module fixing
    ("INSERT_D", 4.0, "M3 heat-set insert hole diameter (short M3 x 4 inserts)"),
    ("SCREW_CLEAR_D", 3.4, "M3 clearance hole in the module plate"),
    ("SCREW_HEAD_D", 6.0, "M3 screw head diameter (keep-out)"),

    # Module plate
    ("MOD_T", 2.5, "module plate thickness"),
    ("MOD_W", 32.0, "module width (X)"),
    ("MOD_EDGE", 1.0, "margin at the module's front edge, ahead of the Pico"),
    ("SCREW_ZONE", 9.0, "strip between the Pico and the perfboard cradle that holds the two fixing screws"),
    ("SCREW_DX", 9.0, "fixing screws' offset from the module centreline (X)"),

    # Pico 2
    ("PICO_L", 51.0, "Pico 2 length (module Y, USB end at the front)"),
    ("PICO_W", 21.0, "Pico 2 width"),
    ("PICO_T", 1.0, "Pico 2 PCB thickness"),
    ("PICO_HOLE_L1", 2.0, "Pico mounting hole, along the length (board-local)"),
    ("PICO_HOLE_L2", 49.0, "Pico mounting hole, along the length (board-local)"),
    ("PICO_HOLE_W1", 4.8, "Pico mounting hole, across the width (board-local)"),
    ("PICO_HOLE_W2", 16.2, "Pico mounting hole, across the width (board-local)"),
    ("PICO_STANDOFF_H", 5.0, "Pico standoff height (room for header pins under the board)"),
    ("PICO_STANDOFF_D", 5.0, "Pico standoff diameter"),
    ("PICO_PILOT_D", 1.8, "Pico standoff pilot hole (M2 self-tapping)"),
    ("PICO_X0", "=(MOD_W - PICO_W) / 2", "Pico X in the module (centred)"),
    ("PICO_Y0", "=MOD_EDGE", "Pico Y in the module (USB end at the front)"),

    # Perfboard cradle (74AHCT125 + 100 ohm resistor + wire terminals)
    ("PERF_W", 25.0, "perfboard size along X: 9 holes (DIP-14 lies across the module); see perfboard_wiring.FCStd"),
    ("PERF_L", 34.5, "perfboard size along Y: 12 hole rows, row 1 on the Pico side"),
    ("PERF_GRID_X0", 2.34, "first hole column's distance from the perfboard's left edge"),
    ("PERF_GRID_Y0", 2.3, "first hole row's distance from the perfboard's Pico-side edge"),
    ("PERF_H", 10.0, "perfboard component height (screw terminal is the tallest)"),
    ("TERM_W", 10.2, "data-out screw terminal width (2-way, 5.08 mm pitch), across the module"),
    ("TERM_L", 7.6, "data-out screw terminal depth; wire entry faces the box wall"),
    ("TERM_CX", "=PERF_GRID_X0 + 7 * 2.54", "terminal centre from the perfboard's left edge (its pins in G12 and I12)"),
    ("TERM_CY", "=PERF_GRID_Y0 + 11 * 2.54", "terminal centre from the perfboard's Pico-side edge (row 12)"),

    # Zip-tie anchor for the trunk's data wire, behind the perfboard
    ("TIE_ZONE", 8.0, "module length added behind the perfboard cradle for the anchor"),
    ("TIE_W", 9.0, "zip-tie anchor size along X"),
    ("TIE_L", 5.0, "zip-tie anchor size along Y"),
    ("TIE_H", 4.5, "zip-tie anchor height"),
    ("TIE_SLOT_W", 3.2, "zip-tie tunnel width (Y), for ties up to 2.5 mm wide"),
    ("TIE_SLOT_H", 1.6, "zip-tie tunnel height (Z)"),
    ("PCB_T", 1.6, "perfboard thickness"),
    ("CRADLE_CLEAR", 0.4, "cradle clearance around the perfboard"),
    ("CRADLE_FENCE", 1.6, "cradle bracket wall thickness"),
    ("CRADLE_LEDGE_H", 4.0, "perfboard underside height (solder joint room)"),
    ("CRADLE_LEDGE_W", 1.5, "cradle ledge reach under the board"),
    ("CRADLE_FENCE_H", 3.0, "cradle fence height above the ledge"),
    ("CRADLE_CORNER", 7.0, "cradle corner bracket arm length"),
    ("PERF_OUT_X", "=PERF_W + 2 * (CRADLE_CLEAR + CRADLE_FENCE)", "cradle outside size, X"),
    ("PERF_OUT_Y", "=PERF_L + 2 * (CRADLE_CLEAR + CRADLE_FENCE)", "cradle outside size, Y"),
    ("PERF_X0", "=(MOD_W - PERF_OUT_X) / 2", "cradle X in the module (centred)"),
    ("PERF_Y0", "=PICO_Y0 + PICO_L + SCREW_ZONE", "cradle Y in the module (behind the screws)"),
    ("MOD_L", "=PERF_Y0 + PERF_OUT_Y + TIE_ZONE", "module length (Y)"),
    ("TIE_X", "=PERF_X0 + CRADLE_FENCE + CRADLE_CLEAR + TERM_CX", "zip-tie anchor centre X (in line with the terminal's wire entry)"),
    ("TIE_Y", "=PERF_Y0 + PERF_OUT_Y + 1.5", "zip-tie anchor's Pico-side edge Y"),
    ("SCREW_Y", "=PICO_Y0 + PICO_L + SCREW_ZONE / 2", "fixing screws' Y in the module"),

    # Slots on the master plate
    ("SLOTS", 4, "number of slots (must match NUM_SLOTS in the generator script)"),
    ("SLOT_X0", "=NOTCH + 1", "slot 1 edge X (just above the corner notch; slot 1 is the lowest, facing the box)"),
    ("SLOT_END", 1.0, "gap between the last slot and the plate's upper edge"),
    ("SLOT_PITCH", "=(PLATE_W - SLOT_END - SLOT_X0 - MOD_W) / (SLOTS - 1)", "slot spacing along X (spreads the slots evenly)"),
    ("SLOT_BACK", 1.0, "gap between a module's back edge and the plate's back edge"),
    ("SLOT_Y0", "=PLATE_L - SLOT_BACK - MOD_L", "modules' front edge Y on the plate"),

]


class Builder:
    def __init__(self, doc):
        self.doc = doc
        self.sheet = doc.addObject("Spreadsheet::Sheet", "Params")
        self.names = [p[0] for p in PARAMS]
        self.sheet.set("A1", "Parameter")
        self.sheet.set("B1", "Value (mm)")
        self.sheet.set("C1", "Notes")
        for i, (name, val, note) in enumerate(PARAMS, start=2):
            self.sheet.set("A%d" % i, name)
            self.sheet.set("B%d" % i, str(val))
            self.sheet.set("C%d" % i, note)
            self.sheet.setAlias("B%d" % i, name)
        self.sheet.setColumnWidth("A", 160)
        self.sheet.setColumnWidth("C", 460)
        self._pat = re.compile(r"\b(%s)\b" % "|".join(sorted(self.names, key=len, reverse=True)))

    def expr(self, e):
        return self._pat.sub(r"Params.\1", str(e))

    def _place(self, obj, x, y, z):
        for axis, e in zip("xyz", (x, y, z)):
            obj.setExpression("Placement.Base." + axis, self.expr(e))

    def box(self, name, x, y, z, dx, dy, dz):
        o = self.doc.addObject("Part::Box", name)
        o.setExpression("Length", self.expr(dx))
        o.setExpression("Width", self.expr(dy))
        o.setExpression("Height", self.expr(dz))
        self._place(o, x, y, z)
        return o

    def cyl(self, name, x, y, z, d, h):
        o = self.doc.addObject("Part::Cylinder", name)
        o.setExpression("Radius", self.expr("(%s) / 2" % d))
        o.setExpression("Height", self.expr(h))
        self._place(o, x, y, z)
        return o

    def fuse(self, name, shapes):
        o = self.doc.addObject("Part::MultiFuse", name)
        o.Shapes = shapes
        o.Refine = True
        return o

    def cut(self, name, base, tool):
        o = self.doc.addObject("Part::Cut", name)
        o.Base, o.Tool = base, tool
        o.Refine = True
        return o


def cradle(b, tag, x0, y0, z0, L, W):
    """Open corner-bracket cradle: the board drops onto a ledge inside four L fences."""
    ox = "(%s + 2 * (CRADLE_CLEAR + CRADLE_FENCE))" % L
    oy = "(%s + 2 * (CRADLE_CLEAR + CRADLE_FENCE))" % W
    oz = "(CRADLE_LEDGE_H + CRADLE_FENCE_H)"
    inset = "(CRADLE_FENCE + CRADLE_CLEAR + CRADLE_LEDGE_W)"
    outer = b.box(tag + "_outer", x0, y0, z0, ox, oy, oz)
    tools = [
        b.box(tag + "_pocket", "%s + CRADLE_FENCE" % x0, "%s + CRADLE_FENCE" % y0, "%s + CRADLE_LEDGE_H" % z0,
              "%s + 2 * CRADLE_CLEAR" % L, "%s + 2 * CRADLE_CLEAR" % W, oz),
        b.box(tag + "_under", "%s + %s" % (x0, inset), "%s + %s" % (y0, inset), "%s - 1" % z0,
              "%s - 2 * %s" % (ox, inset), "%s - 2 * %s" % (oy, inset), "%s + 2" % oz),
        b.box(tag + "_slotX", "%s + CRADLE_CORNER" % x0, "%s - 1" % y0, "%s - 1" % z0,
              "%s - 2 * CRADLE_CORNER" % ox, "%s + 2" % oy, "%s + 2" % oz),
        b.box(tag + "_slotY", "%s - 1" % x0, "%s + CRADLE_CORNER" % y0, "%s - 1" % z0,
              "%s + 2" % ox, "%s - 2 * CRADLE_CORNER" % oy, "%s + 2" % oz),
    ]
    return b.cut(tag, outer, b.fuse(tag + "_cuts", tools))


PICO_HOLES = [("PICO_HOLE_W1", "PICO_HOLE_L1"), ("PICO_HOLE_W2", "PICO_HOLE_L1"),
              ("PICO_HOLE_W1", "PICO_HOLE_L2"), ("PICO_HOLE_W2", "PICO_HOLE_L2")]
MOD_SCREWS = [("MOD_W / 2 - SCREW_DX", "SCREW_Y"), ("MOD_W / 2 + SCREW_DX", "SCREW_Y")]


def build_module(b):
    """One zone module, in module-local coordinates (its plate's bottom at Z = 0)."""
    adds = [b.box("Mod_plate", 0, 0, 0, "MOD_W", "MOD_L", "MOD_T")]
    for i, (hx, hy) in enumerate(PICO_HOLES, start=1):
        adds.append(b.cyl("Mod_pico_standoff_%d" % i, "PICO_X0 + " + hx, "PICO_Y0 + " + hy, "MOD_T",
                          "PICO_STANDOFF_D", "PICO_STANDOFF_H"))
    adds.append(cradle(b, "Mod_perf_cradle", "PERF_X0", "PERF_Y0", "MOD_T", "PERF_W", "PERF_L"))
    adds.append(b.cut("Mod_tie_anchor",
                      b.box("Mod_tie_block", "TIE_X - TIE_W / 2", "TIE_Y", "MOD_T", "TIE_W", "TIE_L", "TIE_H"),
                      b.box("Mod_tie_slot", "TIE_X - TIE_W / 2 - 1", "TIE_Y + (TIE_L - TIE_SLOT_W) / 2",
                            "MOD_T + 1", "TIE_W + 2", "TIE_SLOT_W", "TIE_SLOT_H")))
    solid = b.fuse("Mod_solid", adds)

    holes = []
    for i, (hx, hy) in enumerate(PICO_HOLES, start=1):
        holes.append(b.cyl("Mod_pico_pilot_%d" % i, "PICO_X0 + " + hx, "PICO_Y0 + " + hy, "MOD_T + 0.5",
                           "PICO_PILOT_D", "PICO_STANDOFF_H"))
    for i, (sx, sy) in enumerate(MOD_SCREWS, start=1):
        holes.append(b.cyl("Mod_screw_%d" % i, sx, sy, -1, "SCREW_CLEAR_D", "MOD_T + 2"))
    return b.cut("Pico_module", solid, b.fuse("Mod_holes", holes))


def build_plate(b):
    solid = b.box("Plate_raw", 0, 0, 0, "PLATE_W", "PLATE_L", "PLATE_T")

    holes = [b.box("Plate_notch", "NOTCH_X - 0.01", "NOTCH_Y - 0.01", -1, "NOTCH + 0.02", "NOTCH + 0.02",
                   "PLATE_T + 2"),
             b.cyl("Stand_screw", "STAND_X", "STAND_Y", -1, "STAND_SCREW_D", "PLATE_T + 2")]
    for s in range(NUM_SLOTS):
        for i, (sx, sy) in enumerate(MOD_SCREWS, start=1):
            holes.append(b.cyl("Slot%d_insert_%d" % (s + 1, i),
                               "SLOT_X0 + %d * SLOT_PITCH + %s" % (s, sx), "SLOT_Y0 + " + sy, -1,
                               "INSERT_D", "PLATE_T + 2"))
    return b.cut("Master_plate", solid, b.fuse("Plate_holes", holes))


def build_components(b):
    """Reference placeholders for checking fit (module-local, slot 1) - not printed."""
    pz = "MOD_T + PICO_STANDOFF_H"
    usb_x = "(PICO_X0 + PICO_W / 2)"
    pico = b.fuse("Pico_2", [
        b.box("Pico_pcb", "PICO_X0", "PICO_Y0", pz, "PICO_W", "PICO_L", "PICO_T"),
        b.box("Pico_usb", "%s - 4" % usb_x, "PICO_Y0 - 1.3", "%s + PICO_T" % pz, 8, 5.7, 2.6),
        b.box("Pico_chip", "PICO_X0 + 4.5", "PICO_Y0 + 20", "%s + PICO_T" % pz, 12, 12, 1),
    ])
    # Micro-USB plug overmold + cable, to check the room in front of the modules.
    plug = b.fuse("USB_plug", [
        b.box("USB_plug_body", "%s - 5.5" % usb_x, "PICO_Y0 - 1.3 - 18", "%s + PICO_T - 2.2" % pz, 11, 18, 7),
        b.cyl("USB_cable", usb_x, "PICO_Y0 - 1.3 - 18", "%s + PICO_T + 1.3" % pz, 3.5, 1),
    ])
    off = "(CRADLE_FENCE + CRADLE_CLEAR)"
    perf = b.fuse("Perfboard", [
        b.box("Perf_pcb", "PERF_X0 + " + off, "PERF_Y0 + " + off, "MOD_T + CRADLE_LEDGE_H",
              "PERF_W", "PERF_L", "PCB_T"),
        b.box("Perf_dip14", "PERF_X0 + %s + PERF_GRID_X0 + 4 * 2.54 - 9.7" % off,
              "PERF_Y0 + %s + PERF_GRID_Y0 + 4.5 * 2.54 - 3.2" % off,
              "MOD_T + CRADLE_LEDGE_H + PCB_T", 19.4, 6.4, 4.5),
        b.box("Perf_terminal", "PERF_X0 + %s + TERM_CX - TERM_W / 2" % off,
              "PERF_Y0 + %s + TERM_CY - TERM_L / 2" % off,
              "MOD_T + CRADLE_LEDGE_H + PCB_T", "TERM_W", "TERM_L", "PERF_H"),
    ])
    return [pico, plug, perf]


def link(doc, b, name, target, slot):
    lk = doc.addObject("App::Link", name)
    lk.LinkedObject = target
    lk.setExpression("Placement.Base.x", b.expr("SLOT_X0 + %d * SLOT_PITCH" % slot))
    lk.setExpression("Placement.Base.y", b.expr("SLOT_Y0"))
    lk.setExpression("Placement.Base.z", b.expr("PLATE_T"))
    return lk


def out_dir():
    try:
        return os.path.dirname(os.path.abspath(__file__))
    except NameError:
        return os.path.expanduser("~/git-projects/yard-lighting/freecad")


def main():
    path = os.path.join(out_dir(), DOC_NAME + ".FCStd")
    if os.path.exists(path) and os.environ.get("YARD_OVERWRITE") != "1":
        raise RuntimeError("%s exists - edit it in FreeCAD, or set YARD_OVERWRITE=1 to regenerate" % path)
    if DOC_NAME in App.listDocuments():
        App.closeDocument(DOC_NAME)
    doc = App.newDocument(DOC_NAME)
    b = Builder(doc)

    plate = build_plate(b)
    module = build_module(b)
    mod_comps = build_components(b)
    doc.recompute()

    # Assembly view: the module (and its placeholders) linked into every slot.
    asm = doc.addObject("App::DocumentObjectGroup", "Assembly")
    comps = doc.addObject("App::DocumentObjectGroup", "Components")
    finals = {plate, module}
    for s in range(NUM_SLOTS):
        lk = link(doc, b, "Slot%d_module" % (s + 1), module, s)
        asm.addObject(lk)
        finals.add(lk)
        for c in mod_comps:
            cl = link(doc, b, "Slot%d_%s" % (s + 1, c.Name), c, s)
            comps.addObject(cl)
            finals.add(cl)
    doc.recompute()

    for o in doc.Objects:
        if hasattr(o, "Visibility") and o not in finals and o not in (asm, comps):
            o.Visibility = False
    module.Visibility = False   # shown through the slot links

    doc.saveAs(path)
    stl = os.path.join(out_dir(), "generated")
    os.makedirs(stl, exist_ok=True)
    plate.Shape.exportStl(os.path.join(stl, "pico_master_plate.stl"))
    module.Shape.exportStl(os.path.join(stl, "pico_module.stl"))
    App.Console.PrintMessage("pico modules written to %s\n" % path)
    return doc


# freecadcmd runs a script with __name__ set to its file name, not "__main__".
if __name__ in ("__main__", "pico_modules") or App.GuiUp:
    main()
