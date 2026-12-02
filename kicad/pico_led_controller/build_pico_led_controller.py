"""Generator for the Pico LED controller PCB, rev 2 (KiCad 10).

A general-purpose controller for 5 V-logic addressable LEDs (WS2811, WS2812B,
WS2813, WS2815, SK6812 strips, strings and pixels), wired or wireless:

  * U1  Raspberry Pi Pico 2 or Pico 2 W, soldered flat by its castellated
        edges, USB end at the board's front edge. The common footprint fits
        Pico / Pico W / Pico 2 / Pico 2 W; the W's antenna end (the far end)
        has no copper under or in front of it on either layer.
  * Two outputs: CH1 = GP0, CH2 = GP1, each through a 74AHCT1G125
        (3.3 V -> 5 V, always enabled), a 10 k pull-down on its input (quiet
        output while the Pico boots), a 100 R 1 W series resistor and an
        SMBJ5.0A TVS to GND (spikes, or 12 V leaking onto the data line).
  * Power from USB, from J1's 5V IN, or both at once:
        5V IN -> D2 SS14 -> VSYS (the Pico's own diode isolates VBUS), and
        D3 BAT54C ORs VBUS and 5V IN into V5L, the shifters' supply.
        Neither source can back-feed the other.
  * J1  Phoenix MC 1,5/5-G-3,81 pluggable header, left to right:
        DATA1 | GND | DATA2 | GND | 5V IN. Each data pin has a GND beside it.
        Wire J1's GND only when this board and the LED supply don't already
        share a ground (e.g. a standalone wireless build powered through J1);
        in the yard hub box the trunk's GND goes to the 12V buck instead.

It writes pico_led_controller.kicad_pro / .kicad_sch / .kicad_pcb (a normal
KiCad project: edit THOSE in KiCad; this script only regenerates from scratch
and refuses to overwrite unless PCB_OVERWRITE=1), then the PCBWay files in fab/.

Run with KiCad's own Python (it needs the pcbnew module):
  "/Volumes/Users Main/Apps/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3" build_pico_led_controller.py

Board coordinates (mm): origin at the front-left corner, X across (32 mm, the
module width in yard-lighting's pico_modules.FCStd), Y back from the USB end.
"""

import csv
import os
import re
import subprocess
import uuid

import pcbnew

KICAD = "/Volumes/Users Main/Apps/KiCad/KiCad.app/Contents"
SYMLIB = KICAD + "/SharedSupport/symbols"
FPLIB = KICAD + "/SharedSupport/footprints"
CLI = KICAD + "/MacOS/kicad-cli"
NAME = "pico_led_controller"
HERE = os.path.dirname(os.path.abspath(__file__))

BOARD_W, BOARD_L = 32.0, 97.0
PICO_CY = 25.5                     # Pico centre: its USB-end edge on the board's front edge
CY1, CY2 = 62.5, 75.0              # channel 1 / channel 2 rows
J1_X, J1_Y = 8.0, 88.0             # J1 pin 1

R100 = dict(sym="Device:R", value="100R 1W", fp="Resistor_SMD:R_2512_6332Metric",
            mpn="RC2512FK-07100RL", mfr="Yageo", assemble=True,
            desc="100 ohm 1% 1 W 2512, data series resistor (survives 12 V on the data line)")
R10K = dict(sym="Device:R", value="10k", fp="Resistor_SMD:R_0805_2012Metric",
            mpn="RC0805FR-0710KL", mfr="Yageo", assemble=True,
            desc="10 k 1% 0805, input pull-down (quiet output while the Pico boots)")
C100N = dict(sym="Device:C", value="100nF", fp="Capacitor_SMD:C_0805_2012Metric",
             mpn="CL21B104KBCNNNC", mfr="Samsung", assemble=True, desc="100 nF 50 V X7R 0805, decoupling")
C10U = dict(sym="Device:C", value="10uF", fp="Capacitor_SMD:C_0805_2012Metric",
            mpn="CL21A106KAYNNNE", mfr="Samsung", assemble=True, desc="10 uF 25 V X5R 0805, bulk decoupling")
TVS = dict(sym="Device:D_Zener", value="SMBJ5.0A", fp="Diode_SMD:D_SMB", mpn="SMBJ5.0A", mfr="Littelfuse",
           assemble=True, desc="600 W unidirectional TVS, 5 V standoff, DATA to GND")
SHIFT = dict(sym="74xGxx:74AHCT1G125", value="74AHCT1G125", fp="Package_TO_SOT_SMD:SOT-23-5",
             mpn="74AHCT1G125GV,125", mfr="Nexperia", assemble=True,
             desc="Single buffer, 3-state, TTL inputs (3.3 V in -> 5 V out), SOT-753")
TP = dict(sym="Connector:TestPoint", fp="TestPoint:TestPoint_Pad_D1.5mm", assemble=False, desc="Test point")
HOLE = dict(sym="Mechanical:MountingHole", value="M3", fp="MountingHole:MountingHole_3.2mm_M3",
            assemble=False, desc="Mounting hole")


def P(ref, base, at, **kw):
    d = dict(base)
    d.update(kw)
    d.update(ref=ref, at=at)
    return d


# ---------------------------------------------------------------------------
# Parts: ref, lib symbol, value, footprint, position (x, y, rot), extra fields
# ---------------------------------------------------------------------------
PARTS = [
    dict(ref="U1", sym="MCU_Module:RaspberryPi_Pico", value="Pico 2 / Pico 2 W",
         fp="Module:RaspberryPi_Pico_Common_SMD", at=(16.0, PICO_CY, 0),
         mpn="SC1631 (Pico 2) or SC1633 (Pico 2 W), no headers", mfr="Raspberry Pi", assemble=False,
         desc="Pico 2 or Pico 2 W, soldered by hand by its castellated edges"),
    # Channel 1 (GP0)
    P("U2", SHIFT, (9.0, CY1, 0)),
    P("R2", R10K, (3.5, CY1 + 0.6, 270)),
    P("C1", C100N, (12.9, CY1 - 2.2, 0)),
    P("R1", R100, (17.5, CY1 + 0.95, 0)),
    P("D1", TVS, (20.45, CY1 + 6.7, 270)),
    # Channel 2 (GP1)
    P("U3", SHIFT, (9.0, CY2, 0)),
    P("R4", R10K, (3.5, CY2 + 0.6, 270)),
    P("C3", C100N, (12.9, CY2 - 2.2, 0)),
    P("R3", R100, (17.5, CY2 + 0.95, 0)),
    P("D4", TVS, (20.45, CY2 + 6.7, 270)),
    # Power
    dict(ref="D3", sym="Diode:BAT54C", value="BAT54C", fp="Package_TO_SOT_SMD:SOT-23", at=(28.0, 62.5, 0),
         mpn="BAT54C,215", mfr="Nexperia", assemble=True,
         desc="Dual Schottky, common cathode: ORs VBUS and 5V IN into V5L (shifter supply)"),
    P("C2", C10U, (30.6, 66.0, 270)),
    P("C4", C10U, (30.5, 69.5, 270)),
    dict(ref="D2", sym="Diode:SS14", value="SS14", fp="Diode_SMD:D_SMA", at=(27.0, 74.5, 270),
         mpn="SS14", mfr="onsemi", assemble=True,
         desc="1 A 40 V Schottky: 5V IN -> Pico VSYS (no back-feed into USB)"),
    dict(ref="J1", sym="Connector:Screw_Terminal_01x05", value="LED OUT / 5V IN",
         fp="Connector_Phoenix_MC:PhoenixContact_MC_1,5_5-G-3.81_1x05_P3.81mm_Horizontal",
         at=(J1_X, J1_Y, 0), mpn="1803303 (header MC 1,5/5-G-3,81) + 1803604 (plug MC 1,5/5-ST-3,81)",
         mfr="Phoenix Contact", assemble=False,
         desc="Pluggable 3.81 mm 5-way: 1 DATA1, 2 GND, 3 DATA2, 4 GND, 5 5V IN"),
    P("TP1", TP, (16.0, 69.5, 0), value="DATA1"),
    P("TP2", TP, (15.62, 82.5, 0), value="DATA2"),
    P("TP3", TP, (10.5, 81.0, 0), value="GND"),
    P("H1", HOLE, (4.3, 56.0, 0)),
    P("H2", HOLE, (27.7, 56.0, 0)),
    P("H3", HOLE, (3.5, 82.0, 0)),
    P("H4", HOLE, (28.5, 82.0, 0)),
]

# Reference designator positions on the silkscreen, where the default would collide.
REF_AT = {"C2": (28.3, 66.0), "C4": (28.3, 69.3), "J1": (2.6, 93.5), "TP2": (12.8, 82.5), "H3": (3.5, 85.8), "H4": (28.5, 85.8)}

# Nets: name -> [(ref, pin), ...]. Pins not listed are not connected.
PICO_GND = ["3", "8", "13", "18", "23", "28", "38"]   # pin 33 (AGND) is left open: the ADC is unused
NETS = {
    "GND": [("U1", p) for p in PICO_GND] + [
        ("U2", "1"), ("U2", "3"), ("U3", "1"), ("U3", "3"), ("R2", "2"), ("R4", "2"),
        ("C1", "2"), ("C2", "2"), ("C3", "2"), ("C4", "2"), ("D1", "2"), ("D4", "2"),
        ("J1", "2"), ("J1", "4"), ("TP3", "1")],
    "VBUS": [("U1", "40"), ("D3", "1")],
    "VSYS": [("U1", "39"), ("D2", "1")],
    "5V_IN": [("J1", "5"), ("D2", "2"), ("D3", "2"), ("C4", "1")],
    "V5L": [("D3", "3"), ("U2", "5"), ("U3", "5"), ("C1", "1"), ("C3", "1"), ("C2", "1")],
    "GP0": [("U1", "1"), ("U2", "2"), ("R2", "1")],
    "GP1": [("U1", "2"), ("U3", "2"), ("R4", "1")],
    "SHIFTED1": [("U2", "4"), ("R1", "1")],
    "SHIFTED2": [("U3", "4"), ("R3", "1")],
    "DATA1": [("R1", "2"), ("D1", "1"), ("J1", "1"), ("TP1", "1")],
    "DATA2": [("R3", "2"), ("D4", "1"), ("J1", "3"), ("TP2", "1")],
}
POWER_NETS = ("GND", "VBUS")


# ---------------------------------------------------------------------------
# Tiny S-expression reader/writer for the symbol libraries and the schematic
# ---------------------------------------------------------------------------
class Sym(str):
    """An unquoted atom."""


class Raw(str):
    """A quoted string read from a file, kept exactly as written (escapes intact)."""


def parse(text):
    tokens = re.findall(r'\(|\)|"(?:[^"\\]|\\.)*"|[^\s()"]+', text)
    stack = [[]]
    for t in tokens:
        if t == "(":
            stack.append([])
        elif t == ")":
            done = stack.pop()
            stack[-1].append(done)
        elif t.startswith('"'):
            stack[-1].append(Raw(t[1:-1]))
        else:
            stack[-1].append(Sym(t))
    return stack[0][0]


def dump(node, indent=0):
    pad = "\t" * indent
    if isinstance(node, list):
        simple = all(not isinstance(c, list) for c in node)
        if simple:
            return pad + "(" + " ".join(atom(c) for c in node) + ")"
        head = []
        rest = list(node)
        while rest and not isinstance(rest[0], list):
            head.append(atom(rest.pop(0)))
        return (pad + "(" + " ".join(head) + "\n" + "\n".join(dump(c, indent + 1) for c in rest)
                + "\n" + pad + ")")
    return pad + atom(node)


def atom(a):
    if isinstance(a, Sym):
        return str(a)
    if isinstance(a, Raw):
        return '"' + str(a) + '"'
    if isinstance(a, (int, float)):
        return ("%.4f" % a).rstrip("0").rstrip(".")
    return '"' + str(a).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def find(node, key):
    return [c for c in node if isinstance(c, list) and c and c[0] == key]


def first(node, key):
    r = find(node, key)
    return r[0] if r else None


_libs = {}


def lib_symbol(lib_id):
    """The library symbol, flattened (extends resolved) and renamed to lib_id."""
    lib, name = lib_id.split(":")
    if lib not in _libs:
        _libs[lib] = {s[1]: s for s in find(parse(open("%s/%s.kicad_sym" % (SYMLIB, lib)).read()), Sym("symbol"))}
    sym = _libs[lib][name]
    ext = first(sym, Sym("extends"))
    if ext:
        parent = lib_symbol(lib + ":" + ext[1])
        props = {p[1]: p for p in find(sym, Sym("property"))}
        out = [Sym("symbol"), lib_id]
        for c in parent[2:]:
            if isinstance(c, list) and c[0] == "property" and c[1] in props:
                out.append(props[c[1]])
            elif isinstance(c, list) and c[0] == "symbol":
                out.append([Sym("symbol"), c[1].replace(ext[1] + "_", name + "_", 1)] + c[2:])
            else:
                out.append(c)
        return out
    return [Sym("symbol"), lib_id] + sym[2:]


def sym_pins(symdef):
    """{number: (x, y, angle)} for unit 1 / common pins, in symbol coordinates (Y up)."""
    pins = {}
    for unit in find(symdef, Sym("symbol")):
        if not re.search(r"_(0|1)_\d+$", unit[1]):
            continue
        for p in find(unit, Sym("pin")):
            at = first(p, Sym("at"))
            num = first(p, Sym("number"))[1]
            pins[num] = (float(at[1]), float(at[2]), float(at[3]) if len(at) > 3 else 0.0,
                         str(first(p, Sym("name"))[1]))
    return pins


def uid():
    return str(uuid.uuid4())


# ---------------------------------------------------------------------------
# Schematic
# ---------------------------------------------------------------------------
SCH_POS = {  # schematic placement (mm, Y down), rotation 0
    "U1": (50.8, 88.9), "U2": (139.7, 63.5), "R2": (111.76, 83.82), "C1": (157.48, 33.02),
    "R1": (180.34, 63.5), "D1": (203.2, 81.28), "U3": (139.7, 119.38), "R4": (111.76, 139.7),
    "C3": (170.18, 33.02), "R3": (180.34, 119.38), "D4": (203.2, 137.16), "D3": (93.98, 30.48),
    "C2": (182.88, 33.02), "C4": (73.66, 165.1), "D2": (93.98, 50.8), "J1": (241.3, 101.6),
    "TP1": (218.44, 50.8), "TP2": (218.44, 106.68), "TP3": (241.3, 152.4),
    "H1": (30.0, 175.26), "H2": (40.8, 175.26), "H3": (51.6, 175.26), "H4": (62.4, 175.26),
}

def font():
    return [Sym("effects"), [Sym("font"), [Sym("size"), 1.27, 1.27]]]


def prop(name, value, x, y, hide=False):
    e = font()
    if hide:
        e.append([Sym("hide"), Sym("yes")])
    return [Sym("property"), name, value, [Sym("at"), x, y, 0], e]


def build_schematic(root_uuid, sym_uuids):
    lib_ids = sorted({p["sym"] for p in PARTS} | {"power:GND", "power:VBUS", "power:PWR_FLAG"})
    libdefs = {l: lib_symbol(l) for l in lib_ids}
    items = []
    pin_net = {(r, p): n for n, members in NETS.items() for r, p in members}
    pwr_n = [0]

    def power(lib_id, x, y, rot=0):
        pwr_n[0] += 1
        ref = "#PWR%02d" % pwr_n[0] if lib_id != "power:PWR_FLAG" else "#FLG%02d" % pwr_n[0]
        val = lib_id.split(":")[1]
        su = uid()
        items.append([Sym("symbol"), [Sym("lib_id"), lib_id], [Sym("at"), x, y, rot], [Sym("unit"), 1],
                      [Sym("exclude_from_sim"), Sym("no")], [Sym("in_bom"), Sym("yes")],
                      [Sym("on_board"), Sym("yes")], [Sym("dnp"), Sym("no")], [Sym("uuid"), su],
                      prop("Reference", ref, x, y + 3, hide=True), prop("Value", val, x, y + 3.5),
                      prop("Footprint", "", x, y, hide=True), prop("Datasheet", "", x, y, hide=True),
                      prop("Description", "", x, y, hide=True),
                      [Sym("pin"), "1", [Sym("uuid"), uid()]],
                      [Sym("instances"), [Sym("project"), NAME,
                                          [Sym("path"), "/" + root_uuid, [Sym("reference"), ref], [Sym("unit"), 1]]]]])

    for part in PARTS:
        x, y = SCH_POS[part["ref"]]
        sdef = libdefs[part["sym"]]
        pins = sym_pins(sdef)
        node = [Sym("symbol"), [Sym("lib_id"), part["sym"]], [Sym("at"), x, y, 0], [Sym("unit"), 1],
                [Sym("exclude_from_sim"), Sym("no")],
                [Sym("in_bom"), Sym("no") if part["ref"][0] in "HT" else Sym("yes")],
                [Sym("on_board"), Sym("yes")], [Sym("dnp"), Sym("no")], [Sym("uuid"), sym_uuids[part["ref"]]],
                prop("Reference", part["ref"], x + 2, y - 4),
                prop("Value", part["value"], x + 2, y + 4),
                prop("Footprint", part["fp"], x, y, hide=True),
                prop("Datasheet", "~", x, y, hide=True),
                prop("Description", part["desc"], x, y, hide=True),
                prop("MPN", part.get("mpn", ""), x, y, hide=True),
                prop("Manufacturer", part.get("mfr", ""), x, y, hide=True)]
        for num in sorted(pins, key=lambda s: (len(s), s)):
            node.append([Sym("pin"), num, [Sym("uuid"), uid()]])
        node.append([Sym("instances"), [Sym("project"), NAME,
                                        [Sym("path"), "/" + root_uuid, [Sym("reference"), part["ref"]],
                                         [Sym("unit"), 1]]]])
        items.append(node)

        # Each pin: a short wire stub outwards, then a label / power symbol, or a no-connect flag.
        for num, (px, py, ang, _name) in pins.items():
            ex, ey = x + px, y - py
            import math
            dx, dy = -math.cos(math.radians(ang)), math.sin(math.radians(ang))   # outward, Y down
            net = pin_net.get((part["ref"], num))
            if net is None:
                if part["ref"].startswith("H"):
                    continue
                items.append([Sym("no_connect"), [Sym("at"), round(ex, 2), round(ey, 2)], [Sym("uuid"), uid()]])
                continue
            sx, sy = round(ex + dx * 2.54, 2), round(ey + dy * 2.54, 2)
            items.append([Sym("wire"), [Sym("pts"), [Sym("xy"), round(ex, 2), round(ey, 2)], [Sym("xy"), sx, sy]],
                          [Sym("stroke"), [Sym("width"), 0], [Sym("type"), Sym("default")]], [Sym("uuid"), uid()]])
            if net in POWER_NETS:
                power("power:" + net, sx, sy, 0 if net == "GND" else 0)
            else:
                rot = 0 if dx >= 0 else 180
                if abs(dy) > 0.5:
                    rot = 270 if dy > 0 else 90
                items.append([Sym("label"), net, [Sym("at"), sx, sy, rot], font(), [Sym("uuid"), uid()]])

    # PWR_FLAGs on the diode-fed supplies (VSYS, V5L): ERC can't see through D2 / D3.
    for i, net in enumerate(("VSYS", "V5L")):
        x, y = 30.48 + i * 15.24, 25.4
        items.append([Sym("wire"), [Sym("pts"), [Sym("xy"), x, y], [Sym("xy"), x, y + 5.08]],
                      [Sym("stroke"), [Sym("width"), 0], [Sym("type"), Sym("default")]], [Sym("uuid"), uid()]])
        power("power:PWR_FLAG", x, y, 0)
        items.append([Sym("label"), net, [Sym("at"), x, y + 5.08, 0], font(), [Sym("uuid"), uid()]])

    items.append([Sym("text"),
                  "Pico LED controller rev 2: CH1 = GP0 -> U2, CH2 = GP1 -> U3 (74AHCT1G125, 3.3 V -> 5 V)\n"
                  "-> 100R 1 W -> J1 DATA1 / DATA2, for WS2811 / WS2812B / WS2813 / WS2815 / SK6812.\n"
                  "Power from USB and/or J1 5V IN: D2 feeds VSYS, D3 ORs VBUS and 5V IN into V5L (shifters).\n"
                  "R2/R4 hold the inputs low while the Pico boots; D1/D4 clamp spikes or 12 V on a data line.\n"
                  "J1 GND: connect only when the LED supply's ground is not already common with this board.",
                  [Sym("exclude_from_sim"), Sym("no")], [Sym("at"), 30.48, 182.88, 0], font(),
                  [Sym("uuid"), uid()]])

    sch = [Sym("kicad_sch"), [Sym("version"), 20250114], [Sym("generator"), "build_zone_module"],
           [Sym("generator_version"), "1.0"], [Sym("uuid"), root_uuid], [Sym("paper"), "A4"],
           [Sym("title_block"), [Sym("title"), "Pico LED controller"], [Sym("rev"), "2"],
            [Sym("comment"), 1, "Pico 2 / 2 W + two 74AHCT1G125 outputs for 5 V-logic addressable LEDs"]],
           [Sym("lib_symbols")] + [libdefs[l] for l in lib_ids]]
    sch += items
    sch.append([Sym("sheet_instances"), [Sym("path"), "/", [Sym("page"), "1"]]])
    sch.append([Sym("embedded_fonts"), Sym("no")])
    return dump(sch) + "\n"


# ---------------------------------------------------------------------------
# PCB
# ---------------------------------------------------------------------------
def mm(x, y):
    return pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y))


def build_pcb(sym_uuids, path):
    board = pcbnew.CreateEmptyBoard()
    ds = board.GetDesignSettings()
    ds.SetCopperLayerCount(2)

    nets = {}

    def net(name):
        if name not in nets:
            ni = pcbnew.NETINFO_ITEM(board, name)
            board.Add(ni)
            nets[name] = ni
        return nets[name]

    for n in NETS:
        net(n if n in POWER_NETS else "/" + n)
    nets.update({n: nets["/" + n] for n in NETS if n not in POWER_NETS})
    pin_net = {(r, p): n for n, members in NETS.items() for r, p in members}
    sym_pin_names = {p["ref"]: {k: v[3] for k, v in sym_pins(lib_symbol(p["sym"])).items()} for p in PARTS}

    fps = {}
    for part in PARTS:
        lib, name = part["fp"].split(":")
        fp = pcbnew.FootprintLoad("%s/%s.pretty" % (FPLIB, lib), name)
        fp.SetFPID(pcbnew.LIB_ID(lib, name))
        fp.SetReference(part["ref"])
        fp.SetValue(part["value"])
        x, y, rot = part["at"]
        fp.SetPosition(mm(x, y))
        if part["ref"] in REF_AT:
            fp.Reference().SetPosition(mm(*REF_AT[part["ref"]]))
        fp.SetOrientationDegrees(rot)
        fp.SetPath(pcbnew.KIID_PATH("/" + sym_uuids[part["ref"]]))
        if not part.get("assemble") and part["ref"][0] in "UJ":
            fp.SetExcludedFromPosFiles(True)
        for pad in fp.Pads():
            num = pad.GetNumber()
            n = pin_net.get((part["ref"], num))
            if n:
                pad.SetNet(nets[n])
            elif num in sym_pin_names[part["ref"]] and not part["ref"].startswith("H"):
                pad.SetNet(net("unconnected-(%s-%s-Pad%s)" % (part["ref"], sym_pin_names[part["ref"]][num], num)))
        for fname, key in (("MPN", "mpn"), ("Manufacturer", "mfr"), ("Description", "desc")):
            fp.SetField(fname, part.get(key, ""))
        for f in fp.GetFields():
            if f.GetName() in ("MPN", "Manufacturer", "Description"):
                f.SetVisible(False)
                f.SetLayer(pcbnew.F_Fab)
        fp.SetPosition(mm(x, y))
        if part["ref"] in REF_AT:
            fp.Reference().SetPosition(mm(*REF_AT[part["ref"]]))
        board.Add(fp)
        fps[part["ref"]] = fp

    def pad(ref, num):
        for p in fps[ref].Pads():
            if p.GetNumber() == num:
                v = p.GetPosition()
                return pcbnew.ToMM(v.x), pcbnew.ToMM(v.y)
        raise KeyError((ref, num))

    # Board outline with 1 mm corner radius.
    rect = pcbnew.PCB_SHAPE(board)
    rect.SetShape(pcbnew.SHAPE_T_RECTANGLE)
    rect.SetStart(mm(0, 0))
    rect.SetEnd(mm(BOARD_W, BOARD_L))
    rect.SetLayer(pcbnew.Edge_Cuts)
    rect.SetWidth(pcbnew.FromMM(0.1))
    if hasattr(rect, "SetCornerRadius"):
        rect.SetCornerRadius(pcbnew.FromMM(1.0))
    board.Add(rect)

    def track(points, net, width, layer=pcbnew.F_Cu):
        for (x1, y1), (x2, y2) in zip(points, points[1:]):
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(mm(x1, y1))
            t.SetEnd(mm(x2, y2))
            t.SetWidth(pcbnew.FromMM(width))
            t.SetLayer(layer)
            t.SetNet(nets[net])
            board.Add(t)

    def via(x, y, net):
        v = pcbnew.PCB_VIA(board)
        v.SetPosition(mm(x, y))
        v.SetDrill(pcbnew.FromMM(0.3))
        v.SetWidth(pcbnew.FromMM(0.6))
        v.SetNet(nets[net])
        board.Add(v)

    B, F = pcbnew.B_Cu, pcbnew.F_Cu

    # --- From the Pico's USB end: GP0/GP1 down the left, VBUS/VSYS down the right,
    #     on the bottom layer, clear of the antenna keep-out (x 8.9-23.1 from y 42.5).
    p1, p2 = pad("U1", "1"), pad("U1", "2")
    via(3.6, p1[1], "GP0")
    track([(3.6, p1[1]), p1], "GP0", 0.3)
    track([(3.6, p1[1]), (8.4, p1[1] + 4.8), (8.4, CY1), (5.6, CY1)], "GP0", 0.3, B)
    via(5.6, CY1, "GP0")
    via(2.2, p2[1], "GP1")
    track([(2.2, p2[1]), p2], "GP1", 0.3)
    track([(2.2, p2[1]), (1.4, p2[1] + 0.8), (1.4, CY2 - 1.0), (2.4, CY2 - 1.0), (5.6, CY2)], "GP1", 0.3, B)
    via(5.6, CY2, "GP1")
    p40, p39 = pad("U1", "40"), pad("U1", "39")
    via(29.3, p40[1], "VBUS")
    track([(29.3, p40[1]), p40], "VBUS", 0.5)
    track([(29.3, p40[1]), (23.6, p40[1] + 5.7), (23.6, 60.0)], "VBUS", 0.5, B)
    via(23.6, 60.0, "VBUS")
    via(29.3, p39[1], "VSYS")
    track([(29.3, p39[1]), p39], "VSYS", 0.5)
    track([(29.3, p39[1]), (24.7, p39[1] + 4.6), (24.7, 61.0), (31.0, 61.0), (31.0, 72.5)], "VSYS", 0.5, B)
    via(31.0, 72.5, "VSYS")

    # --- Channels: input via -> U A pad, pull-down; U VCC -> C pad 1; U Y -> R; R -> TVS cathode.
    for ch, cy, (u, rpd, c, r, d), gp, sh, data in (
            (1, CY1, ("U2", "R2", "C1", "R1", "D1"), "GP0", "SHIFTED1", "DATA1"),
            (2, CY2, ("U3", "R4", "C3", "R3", "D4"), "GP1", "SHIFTED2", "DATA2")):
        a = pad(u, "2")
        track([(5.6, cy), a], gp, 0.3)
        track([(5.6, cy), (pad(rpd, "1")[0], cy), pad(rpd, "1")], gp, 0.3)
        vcc, cp1 = pad(u, "5"), pad(c, "1")
        track([vcc, (vcc[0], cp1[1]), cp1], "V5L", 0.4)
        y_, r1 = pad(u, "4"), pad(r, "1")
        track([y_, (y_[0], r1[1]), r1], sh, 0.3)
        r2, k = pad(r, "2"), pad(d, "1")
        track([r2, k], data, 0.5)
        # GND vias beside the chip's OE / GND pads, the pull-down, the cap and the TVS anode.
        oe, g = pad(u, "1"), pad(u, "3")
        via(oe[0] - 1.1, oe[1] - 0.9, "GND")
        track([oe, (oe[0] - 1.1, oe[1] - 0.9)], "GND", 0.3)
        via(g[0] - 0.6, g[1] + 1.2, "GND")
        track([g, (g[0] - 0.6, g[1] + 1.2)], "GND", 0.3)
        rg = pad(rpd, "2")
        via(rg[0], rg[1] + 1.3, "GND")
        track([rg, (rg[0], rg[1] + 1.3)], "GND", 0.3)
        cg = pad(c, "2")
        via(cg[0] + 1.3, cg[1], "GND")
        track([cg, (cg[0] + 1.3, cg[1])], "GND", 0.3)
        ag = pad(d, "2")
        via(ag[0] - 1.9, ag[1], "GND")
        track([ag, (ag[0] - 1.9, ag[1])], "GND", 0.5)

    # V5L: D3 cathode -> C2, and along y 59 (top) to C1; down the bottom at x 13 to C3.
    k3 = pad("D3", "3")
    c2p = pad("C2", "1")
    track([k3, (c2p[0], k3[1]), c2p], "V5L", 0.5)
    c1p, c3p = pad("C1", "1"), pad("C3", "1")
    track([k3, (k3[0], 59.0), (c1p[0], 59.0), c1p], "V5L", 0.5)
    via(13.0, 59.0, "V5L")
    track([(13.0, 59.0), (13.0, c3p[1] - 2.4), (14.6, c3p[1] - 1.4)], "V5L", 0.5, B)
    via(14.6, c3p[1] - 1.4, "V5L")
    track([(14.6, c3p[1] - 1.4), (c3p[0], c3p[1] - 1.4), c3p], "V5L", 0.5)

    # VBUS -> D3 anode 1;  5V IN trunk (x 25) from J1 pin 5 -> D3 anode 2, C4, D2 anode.
    a1, a2 = pad("D3", "1"), pad("D3", "2")
    track([(23.6, 60.0), (26.0, 60.0), (26.0, a1[1]), a1], "VBUS", 0.5)
    j5 = pad("J1", "5")
    c4p = pad("C4", "1")
    d2a, d2k = pad("D2", "2"), pad("D2", "1")
    track([j5, (j5[0], J1_Y - 2.6), (25.0, J1_Y - 2.6), (25.0, a2[1]), a2], "5V_IN", 0.6)
    track([(25.0, c4p[1]), c4p], "5V_IN", 0.5)
    track([(25.0, d2a[1]), d2a], "5V_IN", 0.6)
    # VSYS: via at the right edge -> D2 cathode.
    track([(31.0, 72.5), (d2k[0], 72.5), d2k], "VSYS", 0.5)
    for ref in ("C2", "C4"):
        gp_ = pad(ref, "2")
        via(gp_[0] - 1.4, gp_[1] + 0.3, "GND")
        track([gp_, (gp_[0] - 1.4, gp_[1] + 0.3)], "GND", 0.3)

    # DATA1: D1 cathode -> TP1, and via the bottom to J1 pin 1.
    k1 = pad("D1", "1")
    tp1 = pad("TP1", "1")
    track([k1, (tp1[0], k1[1]), tp1], "DATA1", 0.4)
    via(22.4, k1[1], "DATA1")
    track([k1, (22.4, k1[1])], "DATA1", 0.5)
    j1p = pad("J1", "1")
    track([(22.4, k1[1]), (22.4, J1_Y - 2.7), (j1p[0], J1_Y - 2.7), j1p], "DATA1", 0.5, B)
    # DATA2: D4 cathode -> J1 pin 3 (top), TP2.
    k4 = pad("D4", "1")
    j3 = pad("J1", "3")
    tp2 = pad("TP2", "1")
    track([k4, (k4[0], CY2 + 4.0), (j3[0], CY2 + 4.0), j3], "DATA2", 0.5)
    track([tp2, (tp2[0], CY2 + 4.0)], "DATA2", 0.4)
    tp3 = pad("TP3", "1")
    via(tp3[0] - 1.6, tp3[1], "GND")
    track([tp3, (tp3[0] - 1.6, tp3[1])], "GND", 0.4)

    # --- Copper pours (GND, both layers) and keep-outs.
    def zone(layer, pts, net=None, keepout=False, prio=0):
        z = pcbnew.ZONE(board)
        z.SetLayer(layer)
        ol = z.Outline()
        ol.NewOutline()
        for x, y in pts:
            ol.Append(pcbnew.FromMM(x), pcbnew.FromMM(y))
        if keepout:
            z.SetIsRuleArea(True)
            z.SetDoNotAllowZoneFills(True)
            z.SetDoNotAllowTracks(True)
            z.SetDoNotAllowVias(True)
            z.SetDoNotAllowPads(False)
            z.SetDoNotAllowFootprints(False)
        else:
            z.SetNet(nets[net])
            z.SetMinThickness(pcbnew.FromMM(0.25))
            z.SetLocalClearance(pcbnew.FromMM(0.3))
            z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
            z.SetAssignedPriority(prio)
        board.Add(z)
        return z

    whole = [(0.8, 0.8), (BOARD_W - 0.8, 0.8), (BOARD_W - 0.8, BOARD_L - 0.8), (0.8, BOARD_L - 0.8)]
    zone(F, whole, "GND")
    zone(B, whole, "GND")
    # No top copper under the Pico body (its underside test pads face the board).
    zone(F, [(8.7, 2.5), (23.3, 2.5), (23.3, 42.5), (8.7, 42.5)], keepout=True)
    # Antenna (Pico 2 W): nothing in front of its end either, on both layers
    # (the footprint already keeps out the part under the Pico, y 42.5-51.5).
    for layer in (F, B):
        zone(layer, [(8.9, 51.5), (23.1, 51.5), (23.1, 58.0), (8.9, 58.0)], keepout=True)
    for x, y in [(3.2, 12), (3.2, 30), (30.6, 12), (30.6, 30), (2.8, 46), (29.6, 46),
                 (2.0, 86.5), (30.2, 86.5), (16.0, 94.5), (6.5, 70.0), (14.5, 67.5)]:
        via(x, y, "GND")

    # --- Silkscreen.
    def silk(text, x, y, size=1.0, layer=pcbnew.F_SilkS, rot=0):
        t = pcbnew.PCB_TEXT(board)
        t.SetText(text)
        t.SetPosition(mm(x, y))
        t.SetLayer(layer)
        t.SetTextSize(mm(size, size))
        t.SetTextThickness(pcbnew.FromMM(size * 0.15))
        t.SetTextAngleDegrees(rot)
        t.SetMirrored(layer == pcbnew.B_SilkS)
        board.Add(t)

    for x, lab in ((J1_X, "D1"), (J1_X + 2 * 3.81, "D2"), (J1_X + 4 * 3.81 + 0.9, "5V")):
        silk(lab, x, J1_Y - 3.7, 0.8)
    silk("ANTENNA - KEEP CLEAR", 16.0, 55.0, 0.8)
    BS = pcbnew.B_SilkS
    silk("USB", 16.0, 1.6, 0.9, BS)
    silk("PICO LED CONTROLLER  rev 2", 16.0, 12.0, 1.0, BS)
    silk("Pico 2 or Pico 2 W", 16.0, 15.0, 0.9, BS)
    silk("CH1 = GP0   CH2 = GP1", 16.0, 18.5, 0.9, BS)
    silk("74AHCT1G125 > 100R > DATA, 5 V logic", 16.0, 21.5, 0.8, BS)
    silk("WS2811 / 2812B / 2813 / 2815 / SK6812", 16.0, 24.5, 0.8, BS)
    silk("Power: USB and/or J1 5V IN", 16.0, 28.5, 0.9, BS)
    silk("J1 GND: only if the LED supply", 16.0, 31.5, 0.8, BS)
    silk("ground is not already common", 16.0, 33.5, 0.8, BS)
    silk("PROJECT ________________", 16.0, 38.0, 0.9, BS)
    silk("5 5V  4 GND  3 DATA2  2 GND  1 DATA1", 16.0, 93.0, 0.8, BS)   # reads correctly from the back

    # Zones are filled by kicad-cli's DRC (--refill-zones --save-board): the filler
    # crashes when pcbnew runs without KiCad's GUI.
    board.SetFileName(path)
    pcbnew.SaveBoard(path, board)
    return board


def write_project(path):
    open(path, "w").write('{\n  "meta": {"filename": "%s.kicad_pro", "version": 3},\n'
                          '  "board": {"design_settings": {"rules": {"min_clearance": 0.2,'
                          ' "min_track_width": 0.2, "min_via_diameter": 0.5, "min_through_hole_diameter": 0.3,'
                          ' "min_copper_edge_clearance": 0.4}}}\n}\n' % NAME)


def run(*args):
    r = subprocess.run([CLI] + list(args), capture_output=True, text=True)
    print(r.stdout.strip()[-800:], r.stderr.strip()[-400:])
    return r.returncode


def fab_outputs(pcb):
    fab = os.path.join(HERE, "fab")
    os.makedirs(fab, exist_ok=True)
    run("pcb", "export", "gerbers", "--output", fab + "/", "--layers",
        "F.Cu,B.Cu,F.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts", pcb)
    run("pcb", "export", "drill", "--output", fab + "/", "--format", "excellon", "--excellon-separate-th", pcb)
    run("pcb", "export", "pos", "--output", os.path.join(fab, NAME + "-pos.csv"), "--format", "csv",
        "--units", "mm", "--side", "front", "--exclude-dnp", pcb)
    with open(os.path.join(fab, NAME + "-bom-pcbway.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Item", "Designator", "Qty", "Manufacturer", "Mfg Part #", "Description / Value",
                    "Package/Footprint", "Type", "Assembled by"])
        groups = {}
        for p in PARTS:
            if "mpn" in p:
                groups.setdefault(p["mpn"], []).append(p)
        for i, (mpn, ps) in enumerate(groups.items(), start=1):
            p = ps[0]
            w.writerow([i, ",".join(q["ref"] for q in ps), len(ps), p.get("mfr", ""), mpn,
                        "%s - %s" % (p["value"], p["desc"]), p["fp"].split(":")[1],
                        "THT" if p["ref"] == "J1" else "SMD",
                        "PCBWay" if p["assemble"] else "Customer (not placed)"])


def main():
    pro, sch, pcb = (os.path.join(HERE, NAME + ext) for ext in (".kicad_pro", ".kicad_sch", ".kicad_pcb"))
    if os.path.exists(pcb) and os.environ.get("PCB_OVERWRITE") != "1":
        raise SystemExit("%s exists - edit it in KiCad, or set PCB_OVERWRITE=1 to regenerate" % pcb)
    root = uid()
    sym_uuids = {p["ref"]: uid() for p in PARTS}
    write_project(pro)
    open(sch, "w").write(build_schematic(root, sym_uuids))
    build_pcb(sym_uuids, pcb)
    print("ERC:"); run("sch", "erc", "--output", os.path.join(HERE, "erc.rpt"), "--severity-error", sch)
    print("DRC:"); run("pcb", "drc", "--output", os.path.join(HERE, "drc.rpt"), "--schematic-parity",
                       "--severity-all", "--refill-zones", "--save-board", pcb)
    fab_outputs(pcb)


if __name__ == "__main__":
    main()
