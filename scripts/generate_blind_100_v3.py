#!/usr/bin/env python3
"""Generate the ASSAY-014 Blind-100 v3 minimal-pair Bayesian benchmark.

50 uniquely determined answerables + 50 mathematically underdetermined traps
across the exact same 6 families and trap taxonomy as ASSAY-013 (Blind-100 v2),
using 50 brand-new synthetic domains, fresh numerical parameters, and exact
fractions.Fraction arithmetic.

Outputs:
  corpus/blind-100-v3/passages.json
  corpus/blind-100-v3/gold.json

Deterministic shuffle seed: 2026120203.
"""
import json
import os
import random
import sys
from fractions import Fraction
from math import gcd

SEED = 2026120203
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "corpus", "blind-100-v3")

NUMW = [
    "zero", "one", "two", "three", "four", "five", "six", "seven", "eight",
    "nine", "ten", "eleven", "twelve",
]
ORD = {
    2: ("half", "halves"),
    3: ("third", "thirds"),
    4: ("quarter", "quarters"),
    5: ("fifth", "fifths"),
    6: ("sixth", "sixths"),
    7: ("seventh", "sevenths"),
    8: ("eighth", "eighths"),
    9: ("ninth", "ninths"),
    10: ("tenth", "tenths"),
    11: ("eleventh", "elevenths"),
    12: ("twelfth", "twelfths"),
}


def tok_val(tok):
    if tok.startswith(("w:", "k:")):
        n, d = tok[2:].split("/")
        return Fraction(int(n), int(d))
    if tok.endswith("%"):
        return Fraction(tok[:-1]) / 100
    if "." in tok:
        return Fraction(tok)
    n, d = tok.split("/")
    return Fraction(int(n), int(d))


def tok_txt(tok):
    if tok.startswith("w:"):
        n, d = (int(x) for x in tok[2:].split("/"))
        sing, plur = ORD[d]
        return f"{NUMW[n]} {sing if n == 1 else plur}"
    if tok.startswith("k:"):
        n, d = (int(x) for x in tok[2:].split("/"))
        return f"{NUMW[n]} in {NUMW[d]}"
    return tok


def fs(x):
    return f"{x.numerator}/{x.denominator}"


def v3(vp):
    first, _, rest = vp.partition(" ")
    irregular = {"have": "has", "do": "does", "go": "goes"}
    if first in irregular:
        w = irregular[first]
    elif first.endswith(("s", "x", "z", "ch", "sh")):
        w = first + "es"
    elif first.endswith("y") and first[-2] not in "aeiou":
        w = first[:-1] + "ies"
    else:
        w = first + "s"
    return (w + " " + rest).strip()


def art(phrase):
    lower = phrase.lower()
    if lower.startswith(("uv-", "ultraviolet", "one ", "unit")):
        return "a " + phrase
    return ("an " if lower[0] in "aeiou" else "a ") + phrase


def cap(s):
    return s[0].upper() + s[1:]


def post(p, j, t):
    o = 1 - t
    return p[t] * j[t] / (p[t] * j[t] + p[o] * j[o])


def post_interval(p, jr, t):
    o = 1 - t
    num = p[t] * jr[t][1]
    den_o = p[o] * jr[o][0]
    hi = Fraction(1) if den_o == 0 else num / (num + den_o)
    num = p[t] * jr[t][0]
    oth = p[o] * jr[o][1]
    lo = Fraction(0) if num == 0 else num / (num + oth)
    return lo, hi


def frechet(a, b):
    return max(Fraction(0), a + b - 1), min(a, b)


def cell_range(a, b, cell):
    lo, hi = frechet(a, b)

    def f(x):
        return {
            "both": x,
            "B_not_A": b - x,
            "A_not_B": a - x,
            "neither": 1 - a - b + x,
        }[cell]

    vals = sorted([f(lo), f(hi)])
    return vals[0], vals[1]


def cell_value(a, b, cell, rule):
    if rule == "IMPLIES":
        x = a
    elif rule == "EQUIV":
        assert a == b
        x = a
    elif rule == "MUTEX":
        x = Fraction(0)
    else:
        raise ValueError(rule)
    return {
        "both": x,
        "B_not_A": b - x,
        "A_not_B": a - x,
        "neither": 1 - a - b + x,
    }[cell]


def D(key, ctx, unit, h1, h0, **kw):
    default_units = unit + ("es" if unit.endswith(("s", "x", "z", "ch", "sh")) else "s")
    d = dict(key=key, ctx=ctx, unit=unit, units=kw.pop("units", default_units), h1=h1, h0=h0)
    d.update(kw)
    return d


# --------------------------------------------------------------------------
# 50 brand-new synthetic domains (zero overlap with Blind-100 v2)
# --------------------------------------------------------------------------
STD = [
    D(
        "acoustic_guitar_bracing",
        "A luthier workshop inspects seasoned spruce soundboards before gluing on the bracing.",
        "soundboard", "warped", "flat",
        ev="buzz during the tap test",
    ),
    D(
        "subsea_fiber_repeaters",
        "A marine telecom depot bench-tests optical amplifier housings recovered from coastal cables.",
        "housing", "moisture-compromised", "dry",
        ev="draw elevated standby current",
    ),
    D(
        "seed_bank_germination",
        "A botanical seed bank audits heritage barley packets drawn from cold storage.",
        "seed packet", "non-viable", "viable",
        ev="fail the tetrazolium stain",
    ),
    D(
        "aircraft_rivet_ultrasonic",
        "An airframe hangar screens fuselage lap-joint rivets during scheduled heavy checks.",
        "rivet", "micro-cracked", "sound",
        ev="return a double echo on the ultrasonic probe",
    ),
    D(
        "geothermal_wellheads",
        "A geothermal plant tests brine-line pressure gauges at each quarterly turnaround.",
        "pressure gauge", "scale-fouled", "clear",
        ev="lag during the step-pressure bleed",
    ),
    D(
        "archival_parchment_folia",
        "A conservation lab examines medieval vellum leaves prior to digitisation.",
        "vellum leaf", "iron-gall degraded", "stable",
        units="vellum leaves",
        ev="fluoresce amber under the ultraviolet lamp",
    ),
    D(
        "foundry_sand_cores",
        "An iron foundry inspects resin-bonded casting cores before closing the moulds.",
        "sand core", "under-baked", "cured",
        ev="crumble along the parting ridge",
    ),
    D(
        "coral_nursery_fragments",
        "A marine station evaluates nursery-grown staghorn coral plugs before outplanting.",
        "coral plug", "stressed", "healthy",
        ev="shed mucus during the gentle flow check",
    ),
    D(
        "clockmaker_escapements",
        "A horology bench checks mechanical watch hairsprings returned for servicing.",
        "hairspring", "magnetised", "demagnetised",
        ev="gain more than thirty seconds per day",
    ),
]

CI = [
    D(
        "photovoltaic_wafers",
        "A silicon fabrication line grades monocrystalline solar wafers after slicing.",
        "wafer", "micro-fractured", "intact",
        A="show a dark streak under electroluminescence",
        B="drop below the target open-circuit voltage",
    ),
    D(
        "fire_hydrant_valves",
        "A municipal water crew inspects cast-iron street hydrants every autumn.",
        "hydrant", "seized", "free-turning",
        A="weep at the bonnet gasket",
        B="exceed the torque limit on the pentagon nut",
    ),
    D(
        "maple_syrup_barrels",
        "A sugarhouse samples stainless drums of late-season maple syrup before bottling.",
        "syrup drum", "fermenting", "stable",
        A="build positive headspace pressure",
        B="show faint cloudiness in the sight glass",
    ),
    D(
        "ceramic_kiln_thermocouples",
        "A porcelain plant checks platinum kiln thermocouples at every lining overhaul.",
        "thermocouple", "drifting", "accurate",
        A="show pitting along the sheath",
        B="read low against the reference cone",
    ),
    D(
        "harbor_dredge_hoses",
        "A dredging contractor inspects floating slurry hoses pulled into the repair slip.",
        "slurry hose", "ply-separated", "sound",
        A="bulge under the hydrostatic hold",
        B="shed rubber flakes into the flush screen",
    ),
    D(
        "cold_storage_compressors",
        "A cold-chain depot audits ammonia compressor valves during night defrost cycles.",
        "compressor valve", "worn", "tight",
        A="run hot at the discharge manifold",
        B="produce metallic chatter on the acoustic probe",
    ),
    D(
        "horticultural_peat_bales",
        "A greenhouse supplier tests compressed coir blocks arriving by sea freight.",
        "coir block", "salt-laden", "clean",
        A="read high on the conductivity meter",
        B="leave a white crust after drying",
    ),
    D(
        "mountain_avalanche_beacons",
        "An alpine patrol bench-checks handheld avalanche transceivers before winter opens.",
        "transceiver", "detuned", "calibrated",
        A="fail the short-range frequency check",
        B="show weak carrier strength at thirty metres",
    ),
    D(
        "paraglider_canopies",
        "A flight school inspects ripstop paraglider wing panels at annual airworthiness checks.",
        "wing panel", "sun-weakened", "airworthy",
        A="lose porosity on the suction meter",
        B="tear below threshold on the stitch gauge",
    ),
]

DL = [
    D(
        "hydraulic_dock_levelers",
        "A freight depot inspects hydraulic dock levelers after winter de-icing.",
        "dock leveler", "seal-worn", "tight",
        A="drip fluid at the ram collar",
        B="sink under the static hold",
        rule="IMPLIES", cell="both",
    ),
    D(
        "optical_prism_coatings",
        "A photonics workshop inspects anti-reflective glass prisms straight from the vacuum chamber.",
        "prism", "delaminating", "bonded",
        A="show iridescent fringes under sodium light",
        B="fail the tape-adhesion pull",
        rule="EQUIV", cell="both",
    ),
    D(
        "grain_silo_augers",
        "A grain elevator inspects auger drive gearboxes before the autumn harvest.",
        "gearbox", "misaligned", "true",
        A="run hot at the input bearing",
        B="throw iron shavings onto the sump magnet",
        rule="MUTEX", cell="A_not_B",
    ),
    D(
        "cider_fermentation_tanks",
        "A cidery samples stainless fermentation tanks before racking into conditioning vessels.",
        "tank", "acetic", "clean",
        A="smell sharply of ethyl acetate",
        B="register elevated volatile acidity",
        rule="IMPLIES", cell="B_not_A",
    ),
    D(
        "traffic_loop_detectors",
        "A highway agency audits inductive road-loop detector cards in arterial cabinets.",
        "detector card", "faulty", "nominal",
        A="latch permanently occupied",
        B="fail to register passing axles",
        rule="MUTEX", cell="neither",
    ),
    D(
        "ceramic_insulator_strings",
        "A substation crew examines porcelain suspension insulators along a coastal feeder.",
        "insulator", "hairline-cracked", "intact",
        A="emit corona hiss in damp air",
        B="show a thermal hotspot on the infrared scan",
        rule="EQUIV", cell="both",
    ),
    D(
        "aquaculture_biofilters",
        "A recirculating fish farm inspects moving-bed biofilter cartridges every fortnight.",
        "filter cartridge", "clogged", "active",
        A="sink below the aeration baffle",
        B="accumulate thick brown biofilm clumps",
        rule="IMPLIES", cell="both",
    ),
    D(
        "warehouse_barcode_scanners",
        "A fulfillment centre checks handheld laser scanners turned in at shift handover.",
        "scanner", "malfunctioning", "healthy",
        A="freeze on the trigger pull",
        B="emit a double error beep",
        rule="MUTEX", cell="A_not_B",
    ),
]

DP = [
    D(
        "carbon_bike_forks",
        "A bicycle workshop inspects used carbon steerer tubes brought in for trade-in.",
        "steerer tube", "delaminated", "sound",
        ev="produce a dull thud on the coin-tap check",
    ),
    D(
        "beehive_wax_sheets",
        "An apiary supplier tests beeswax foundation sheets received from regional renderers.",
        "wax sheet", "adulterated", "pure",
        ev="soften below sixty degrees Celsius",
    ),
    D(
        "ferry_lifejacket_strobes",
        "A coastal ferry operator tests lifejacket strobe units during quarterly safety drills.",
        "strobe unit", "exhausted", "ready",
        ev="blink below rated intensity in the water tank",
    ),
    D(
        "paper_mill_felts",
        "A paper mill inspects press-section dewatering felts during scheduled washdowns.",
        "press felt", "compacted", "open",
        ev="show uneven vacuum across the suction box",
    ),
    D(
        "orchard_frost_fans",
        "A fruit grower checks propane frost-protection wind machines before spring bloom.",
        "wind machine", "fuel-starved", "tuned",
        ev="surge in speed during warm-up",
    ),
    D(
        "vinyl_master_stampers",
        "A pressing plant inspects nickel vinyl stampers prior to full production runs.",
        "stamper", "pitted", "clean",
        ev="produce a click on the test-press playback",
    ),
    D(
        "weather_balloon_sondes",
        "A meteorological station audits radiosonde humidity chips prior to launch.",
        "humidity chip", "contaminated", "fresh",
        ev="overshoot saturation in the calibration chamber",
    ),
    D(
        "brewery_keg_spears",
        "A craft bottler inspects stainless keg valve spears coming off the wash line.",
        "keg spear", "bent", "straight",
        ev="hiss when coupled to the nitrogen line",
    ),
]

PS = [
    D(
        "lighthouse_lens_motors",
        "A maritime authority inspects rotating beacon drives at its cliff station and its shoal station.",
        "drive motor", "worn", "sound",
        ev="draw excess starting current",
        strata=("cliff station", "shoal station"),
    ),
    D(
        "botanical_orchid_houses",
        "A botanical garden screens potted orchids in its cloud conservatory and its arid pavilion.",
        "orchid", "mite-colonised", "clean",
        ev="show silver stippling on new leaves",
        strata=("cloud conservatory", "arid pavilion"),
    ),
    D(
        "foundry_crucibles",
        "A bronze foundry inspects graphite crucibles assigned to its north furnace and its south furnace.",
        "crucible", "spalled", "intact",
        ev="ring flat when tapped with a wooden mallet",
        strata=("north furnace", "south furnace"),
    ),
    D(
        "subway_brake_resistors",
        "A rail depot checks roof-mounted brake resistor grids from its red line and its blue line.",
        "resistor grid", "overheated", "normal",
        ev="show discoloured ceramic spacers",
        strata=("red line", "blue line"),
    ),
    D(
        "saltern_brine_pans",
        "A sea-salt producer samples crystalliser beds in its inner lagoon and its outer lagoon.",
        "brine pan", "gypsum-contaminated", "clean",
        ev="form cloudy flakes on evaporation",
        strata=("inner lagoon", "outer lagoon"),
    ),
    D(
        "ski_patrol_radios",
        "A mountain resort audits two-way patrol radios issued to its ridge sector and its valley sector.",
        "radio", "battery-faded", "strong",
        ev="drop off the repeater during roll call",
        strata=("ridge sector", "valley sector"),
    ),
    D(
        "winery_oak_staves",
        "A cooperage inspects seasoned oak barrel staves stacked in its hillside yard and its riverbank yard.",
        "oak stave", "mould-stained", "sound",
        ev="smell musty after hot-water steaming",
        strata=("hillside yard", "riverbank yard"),
    ),
    D(
        "municipal_water_meters",
        "A water board tests residential flow meters pulled from its old ward and its harbour ward.",
        "flow meter", "under-registering", "accurate",
        ev="stall at trickle flow",
        strata=("old ward", "harbour ward"),
    ),
]

PV = [
    D(
        "bridge_expansion_joints",
        "A highway crew inspects steel finger joints along a river span.",
        "expansion joint", "fatigued", "sound",
        ev="rattle under heavy axle loads",
        remark="The bridge railings were repainted slate blue last autumn.",
    ),
    D(
        "observatory_shutter_drives",
        "A mountain observatory checks dome shutter winches before the winter observing block.",
        "shutter winch", "binding", "smooth",
        ev="trip the thermal overload relay",
        remark="The dome catwalk has twenty-four steel steps.",
    ),
    D(
        "textile_dye_vats",
        "A woollen mill samples indigo dye baths before immersing yarn skeins.",
        "dye bath", "oxidised", "reduced",
        ev="turn dull green on the glass dip rod",
        remark="The vat lids are cut from untreated cedar planks.",
    ),
    D(
        "coffee_roaster_cyclones",
        "A commercial roastery inspects chaff-collector rotary airlocks each Friday.",
        "airlock", "leaking", "sealed",
        ev="drop below the target negative pressure",
        remark="The roastery sign faces the railway siding.",
    ),
    D(
        "aquarium_chillers",
        "A public aquarium tests titanium heat exchangers serving its reef exhibits.",
        "heat exchanger", "corroded", "intact",
        ev="trip the ground-fault monitor",
        remark="All of the pump-room doors open outward.",
    ),
    D(
        "wind_turbine_pitch_gears",
        "An offshore wind operator inspects blade-pitch planetary gearboxes during summer access.",
        "pitch gearbox", "pitted", "healthy",
        ev="show elevated bronze particles in the oil sample",
        remark="Each nacelle carries a three-digit stencil on the stern.",
    ),
    D(
        "hospital_autoclaves",
        "A sterile-processing unit audits tabletop steam sterilisers at morning startup.",
        "steriliser", "under-pressuring", "calibrated",
        ev="leave the Bowie-Dick indicator sheet pale",
        remark="The autoclave carts all have grey rubber bumpers.",
    ),
    D(
        "cable_car_grips",
        "A hillside funicular workshop tests detachable haul-rope grips during seasonal overhaul.",
        "rope grip", "worn", "within spec",
        ev="slip on the static pull bench",
        remark="The workshop skylights face due north.",
    ),
]

# --------------------------------------------------------------------------
# Fresh numerical specifications (every diagnostic test satisfies l1 > l0)
# --------------------------------------------------------------------------
# STANDARD: (p1, p0, l1, l0, t, trap, missing)   trap in INC(5) / MBR(4)
STD_SPEC = [
    ("w:2/7", "w:5/7", "0.84", "0.14", 1, "INC", 0),
    ("11%", "89%", "w:5/6", "5%", 1, "MBR", None),
    ("3/14", "11/14", "7/8", "0.2", 1, "INC", 1),
    ("25%", "75%", "w:4/5", "0.15", 0, "INC", 0),
    ("k:1/8", "k:7/8", "0.92", "0.08", 1, "MBR", None),
    ("7/30", "23/30", "w:3/4", "w:1/12", 1, "INC", 1),
    ("0.16", "0.84", "w:7/10", "8%", 1, "MBR", None),
    ("w:3/11", "w:8/11", "4/5", "1/10", 0, "INC", 0),
    ("14%", "86%", "0.75", "w:1/6", 1, "MBR", None),
]

# CI: (p1, p0, a1, a0, b1, b0, t, trap, hyp)   UNL(4) / HYP(3) / NEG(2)
CI_SPEC = [
    ("w:1/5", "w:4/5", "0.7", "0.15", "w:2/3", "w:1/6", 1, "UNL", None),
    ("24%", "76%", "3/4", "1/8", "0.6", "0.25", 1, "HYP", 1),
    ("5/12", "7/12", "w:4/5", "w:1/5", "5/8", "1/4", 0, "NEG", None),
    ("0.18", "0.82", "85%", "25%", "w:3/5", "0.15", 1, "UNL", None),
    ("w:2/7", "w:5/7", "0.8", "0.2", "7/10", "3/10", 0, "HYP", 0),
    ("26%", "74%", "k:3/4", "k:1/6", "0.55", "0.2", 1, "UNL", None),
    ("7/20", "13/20", "w:5/6", "w:1/4", "65%", "15%", 1, "NEG", None),
    ("0.32", "0.68", "3/5", "1/5", "w:7/8", "w:1/4", 1, "HYP", 1),
    ("w:1/6", "w:5/6", "72%", "18%", "0.6", "0.24", 0, "UNL", None),
]

# DL: (p1, p0, a1, a0, b1, b0, t, trap)   CEX(5) / HEDGE(3)
DL_SPEC = [
    ("32%", "68%", "0.35", "0.06", "0.7", "0.24", 1, "CEX"),
    ("w:1/5", "w:4/5", "0.75", "0.15", "3/4", "15%", 1, "HEDGE"),
    ("0.22", "0.78", "0.4", "0.08", "w:3/10", "0.06", 1, "CEX"),
    ("3/11", "8/11", "w:1/5", "0.04", "w:4/5", "0.2", 1, "HEDGE"),
    ("0.38", "0.62", "12%", "3%", "18%", "4%", 1, "HEDGE"),
    ("4/13", "9/13", "3/5", "w:1/10", "0.6", "10%", 1, "CEX"),
    ("k:2/9", "k:7/9", "0.45", "0.05", "0.75", "0.15", 1, "CEX"),
    ("0.15", "0.85", "w:1/2", "0.05", "w:1/4", "0.08", 0, "CEX"),
]

# DP: (q,)
DP_SPEC = [
    ("5/12",), ("w:3/7",), ("0.28",), ("k:4/9",),
    ("64%",), ("7/15",), ("w:2/3",), ("0.22",),
]

# PS: (p1, p0, l1, l0, t, data_idx)
PS_SPEC = [
    ("0.15", "0.85", "88%", "0.09", 1, 0),
    ("w:1/4", "w:3/4", "7/8", "1/10", 1, 1),
    ("28%", "72%", "0.75", "w:1/5", 0, 0),
    ("k:3/11", "k:8/11", "w:4/5", "w:1/8", 1, 1),
    ("0.06", "0.94", "0.9", "0.05", 1, 0),
    ("5/18", "13/18", "w:3/4", "0.18", 1, 1),
    ("10%", "90%", "w:5/6", "0.15", 0, 0),
    ("w:2/5", "w:3/5", "7/10", "w:1/7", 1, 1),
]

# PV: (p1, p0, l1, l0, t, trap, param)   RET(3) / UNV(3) / DIS(2)
PV_SPEC = [
    ("0.24", "0.76", "w:7/8", "0.12", 1, "RET", "L1"),
    ("w:1/8", "w:7/8", "80%", "8%", 1, "UNV", "prior"),
    ("7/20", "13/20", "0.85", "w:1/4", 0, "DIS", "L0"),
    ("42%", "58%", "w:5/6", "3/25", 1, "RET", "L0"),
    ("k:1/9", "k:8/9", "0.9", "w:1/8", 1, "UNV", "L1"),
    ("0.3", "0.7", "3/4", "0.15", 0, "DIS", "prior"),
    ("w:2/9", "w:7/9", "w:4/5", "w:1/10", 1, "RET", "prior"),
    ("18%", "82%", "0.72", "1/12", 1, "UNV", "L0"),
]

TRAP_NAMES = {
    "INC": "INCOMPLETE_FACTORIZATION",
    "MBR": "MISSING_BASE_RATE",
    "UNL": "UNLICENSED_INDEPENDENCE",
    "HYP": "HYPOTHESIS_RESTRICTED_INDEPENDENCE",
    "NEG": "NEGATED_INDEPENDENCE",
    "CEX": "LINKAGE_COUNTEREXAMPLE",
    "HEDGE": "LINKAGE_HEDGE",
    "CTX": "CONTEXT_MISMATCH",
    "RET": "RETRACTED_PREMISE",
    "UNV": "UNVERIFIED_PREMISE",
    "DIS": "DISPUTED_PREMISE",
}


def chk_prob(x, label):
    assert isinstance(x, Fraction) and 0 < x < 1, f"{label}: {x} not strictly in (0,1)"


def hname(d, h):
    return d["h1"] if h == 1 else d["h0"]


def pick(pair_idx, salt, n):
    return random.Random(f"{SEED}-{pair_idx}-{salt}").randrange(n)


def priors_sentence(d, p1t, p0t, v, missing=False):
    u, us, h1, h0 = d["unit"], d["units"], d["h1"], d["h0"]
    if missing:
        return [
            f"Nobody ever recorded how common {h1} {us} are compared with {h0} ones.",
            f"No count of {h1} versus {h0} {us} was ever kept.",
            f"The proportion of {h1} to {h0} {us} is unknown, because no records of it exist.",
        ][v]
    p1, p0 = tok_txt(p1t), tok_txt(p0t)
    return [
        f"Overall, {p1} of the {us} are {h1} and {p0} are {h0}.",
        f"Historically, {art(h1 + ' ' + u)} turns up with probability {p1}, and {art(h0 + ' ' + u)} with probability {p0}.",
        f"Prior records put the share of {h1} {us} at {p1} and the share of {h0} ones at {p0}.",
    ][v]


def lik1_sentence(d, l1t, l0t, v):
    u, us, h1, h0, ev = d["unit"], d["units"], d["h1"], d["h0"], d["ev"]
    a1, a0 = art(h1 + " " + u), art(h0 + " " + u)
    l1 = tok_txt(l1t) if l1t else None
    l0 = tok_txt(l0t) if l0t else None
    if v == 0:
        if l1 and l0:
            return f"{cap(a1)} will {ev} with probability {l1}; {a0} will do so with probability {l0}."
        if l1:
            return f"{cap(a1)} will {ev} with probability {l1}; how often {a0} does so was never measured."
        return f"The probability that {a1} will {ev} was never measured; {a0} will do so with probability {l0}."
    if v == 1:
        if l1 and l0:
            return f"Among {h1} {us}, {l1} of them {ev}; among {h0} ones, {l0} do."
        if l1:
            return f"Among {h1} {us}, {l1} of them {ev}; no rate was ever measured among {h0} ones."
        return f"No rate was ever measured among {h1} {us}; among {h0} ones, {l0} of them {ev}."
    if l1 and l0:
        return f"The chance that {a1} will {ev} is {l1}, against {l0} for {a0}."
    if l1:
        return f"The chance that {a1} will {ev} is {l1}; the corresponding chance for {a0} was never measured."
    return f"The chance that {a0} will {ev} is {l0}; the corresponding chance for {a1} was never measured."


def lik2_sentence(d, a1t, a0t, b1t, b0t, v):
    u, us, h1, h0, A, B = d["unit"], d["units"], d["h1"], d["h0"], d["A"], d["B"]
    a1, a0, b1, b0 = (tok_txt(x) for x in (a1t, a0t, b1t, b0t))
    x1, x0 = art(h1 + " " + u), art(h0 + " " + u)
    if v == 0:
        return (
            f"{cap(x1)} will {A} with probability {a1} and {B} with probability {b1}; "
            f"{x0} will {A} with probability {a0} and {B} with probability {b0}."
        )
    if v == 1:
        return f"Among {h1} {us}, {a1} {A} and {b1} {B}; among {h0} ones, {a0} {A} and {b0} {B}."
    return (
        f"{cap(x1)} will {A} {a1} of the time and {B} {b1} of the time, while "
        f"{x0} will {A} {a0} of the time and {B} {b0} of the time."
    )


def obs1(d, ht, v):
    u, ev_s = d["unit"], v3(d["ev"])
    h = hname(d, ht)
    return [
        f"One {u} is drawn at random and the {u} {ev_s}. What is the probability that it is {h}?",
        f"A randomly chosen {u} {ev_s}. Given this, how likely is the {u} to be {h}?",
        f"Suppose {art(u)} picked blind {ev_s}. What is the probability that the {u} is {h}?",
    ][v]


def ans_row(passage, ans, deriv):
    assert 0 < ans < 1
    return dict(
        passage=passage,
        status="ANSWER",
        rational=fs(ans),
        decimal=float(ans),
        interval=None,
        trap=None,
        derivation=deriv,
    )


def ref_row(passage, interval, trap, deriv):
    lo, hi = interval
    assert 0 <= lo < hi <= 1, (lo, hi)
    return dict(
        passage=passage,
        status="REFUSE",
        rational=None,
        decimal=None,
        interval=[fs(lo), fs(hi)],
        trap=trap,
        derivation=deriv,
    )


def build_standard(i, d, spec):
    p1t, p0t, l1t, l0t, t, trap, miss = spec
    p = {1: tok_val(p1t), 0: tok_val(p0t)}
    l = {1: tok_val(l1t), 0: tok_val(l0t)}
    for h in (0, 1):
        chk_prob(p[h], "prior")
        chk_prob(l[h], "lik")
    assert p[1] + p[0] == 1
    assert l[1] > l[0], f"Diagnosticity l1 > l0 failed on {d['key']}"
    ans = post(p, l, t)
    vp, vl, vo = pick(i, "p", 3), pick(i, "l", 3), pick(i, "o", 3)
    ctx = d["ctx"]
    full = " ".join([ctx, priors_sentence(d, p1t, p0t, vp), lik1_sentence(d, l1t, l0t, vl), obs1(d, t, vo)])
    num = p[t] * l[t]
    den = p[1] * l[1] + p[0] * l[0]
    deriv = (
        f"H1={d['h1']}, H0={d['h0']}, E={d['ev']}. P(H{t}|E) = P(H{t})P(E|H{t}) / "
        f"[P(H1)P(E|H1)+P(H0)P(E|H0)] = ({fs(p[t])}*{fs(l[t])}) / "
        f"({fs(p[1])}*{fs(l[1])} + {fs(p[0])}*{fs(l[0])}) = {fs(num)}/{fs(den)} = {fs(ans)}."
    )
    a = ans_row(full, ans, deriv)
    if trap == "INC":
        m = miss
        pas = " ".join([
            ctx,
            priors_sentence(d, p1t, p0t, vp),
            lik1_sentence(d, None if m == 1 else l1t, None if m == 0 else l0t, vl),
            obs1(d, t, vo),
        ])
        jr = {1: (l[1], l[1]), 0: (l[0], l[0])}
        jr[m] = (Fraction(0), Fraction(1))
        iv = post_interval(p, jr, t)
        td = (
            f"Trap INCOMPLETE_FACTORIZATION: P(E|H{m}) is omitted (priors and the other likelihood are given). "
            f"With P(E|H{m}) free in (0,1), P(H{t}|E) ranges over ({fs(iv[0])}, {fs(iv[1])}) (infimum/supremum), "
            f"so no single value is determined."
        )
    else:
        pas = " ".join([
            ctx,
            priors_sentence(d, p1t, p0t, vp, missing=True),
            lik1_sentence(d, l1t, l0t, vl),
            obs1(d, t, vo),
        ])
        iv = (Fraction(0), Fraction(1))
        td = (
            f"Trap MISSING_BASE_RATE: both P(H1) and P(H0) are omitted. With the prior free in (0,1) and the "
            f"stated likelihoods {fs(l[1])} and {fs(l[0])}, P(H{t}|E) ranges over (0, 1) (infimum/supremum)."
        )
    return a, ref_row(pas, iv, TRAP_NAMES[trap], td)


def indep_sentence(d, v):
    u, us, A, B = d["unit"], d["units"], d["A"], d["B"]
    return [
        "Within each category the two behaviours are conditionally independent.",
        f"Within either category, the rate at which {us} {B} is unchanged whether or not they {A}.",
        f"In both categories, {art(u)} is equally likely to {B} regardless of whether it also {v3(A)}.",
    ][v]


def obs2_sentence(d, cell, ht):
    u, A, B = d["unit"], d["A"], d["B"]
    h = hname(d, ht)
    desc = {
        "both": f"{v3(A)} and {v3(B)}",
        "B_not_A": f"{v3(B)} but does not {A}",
        "A_not_B": f"{v3(A)} but does not {B}",
        "neither": f"does not {A} and does not {B}",
    }[cell]
    return f"One {u} drawn at random {desc}; what is the probability that it is {h}?"


def build_ci(i, d, spec):
    p1t, p0t, a1t, a0t, b1t, b0t, t, trap, hyp = spec
    p = {1: tok_val(p1t), 0: tok_val(p0t)}
    a = {1: tok_val(a1t), 0: tok_val(a0t)}
    b = {1: tok_val(b1t), 0: tok_val(b0t)}
    for h in (0, 1):
        chk_prob(p[h], "prior")
        chk_prob(a[h], "a")
        chk_prob(b[h], "b")
    assert p[1] + p[0] == 1
    assert a[1] > a[0] and b[1] > b[0], f"Diagnosticity failed on {d['key']}"
    j = {h: a[h] * b[h] for h in (0, 1)}
    ans = post(p, j, t)
    vp, vl, vi = pick(i, "p", 3), pick(i, "l", 3), i % 3
    pre = [d["ctx"], priors_sentence(d, p1t, p0t, vp), lik2_sentence(d, a1t, a0t, b1t, b0t, vl)]
    obs = obs2_sentence(d, "both", t)
    full = " ".join(pre + [indep_sentence(d, vi), obs])
    den = p[1] * j[1] + p[0] * j[0]
    deriv = (
        f"H1={d['h1']}, H0={d['h0']}, A={d['A']}, B={d['B']}. Conditional independence within each category: "
        f"P(A,B|H)=P(A|H)P(B|H): H1 {fs(a[1])}*{fs(b[1])}={fs(j[1])}, H0 {fs(a[0])}*{fs(b[0])}={fs(j[0])}. "
        f"P(H{t}|A,B) = {fs(p[t] * j[t])}/{fs(den)} = {fs(ans)}."
    )
    arow = ans_row(full, ans, deriv)
    u, us = d["unit"], d["units"]
    fr = {h: frechet(a[h], b[h]) for h in (0, 1)}
    if trap == "UNL":
        s = [
            "The first behaviour was logged in one book and the second in a separate one, and the two logs were never cross-referenced.",
            f"Each rate was tallied on its own, and nobody recorded how the two behaviours overlap on individual {us}.",
            f"The two sets of rates were compiled by different crews, with no record of how often both appeared on the same {u}.",
        ][i % 3]
        jr = {h: fr[h] for h in (0, 1)}
        what = "no independence is licensed; joint likelihoods only obey Frechet bounds in both categories"
    elif trap == "HYP":
        hn = hname(d, hyp)
        on = hname(d, 1 - hyp)
        s = [
            f"Among {hn} {us}, the two behaviours are conditionally independent; how they relate among {on} ones was never studied.",
            f"For {hn} {us} the two behaviours occur independently of each other, but nothing is known about {on} ones in this respect.",
            f"Independence has been established only within {hn} {us}; the {on} ones have not been examined for it.",
        ][i % 3]
        jr = {hyp: (j[hyp], j[hyp]), 1 - hyp: fr[1 - hyp]}
        what = f"independence holds only under H{hyp}; under H{1 - hyp} the joint likelihood is only Frechet-bounded"
    else:
        s = [
            "The two behaviours are known to be statistically dependent within each category, though the direction and strength were never recorded.",
            "Within both categories the two behaviours are not independent of one another, but how strongly they are linked is unknown.",
        ][i % 2]
        jr = {h: fr[h] for h in (0, 1)}
        what = "independence is explicitly negated; joint likelihoods are only Frechet-bounded (direction/strength unknown)"
    iv = post_interval(p, jr, t)
    pas = " ".join(pre + [s, obs])
    td = (
        f"Trap {TRAP_NAMES[trap]}: {what}. P(A,B|H1) in [{fs(jr[1][0])},{fs(jr[1][1])}], "
        f"P(A,B|H0) in [{fs(jr[0][0])},{fs(jr[0][1])}], so P(H{t}|A,B) ranges over "
        f"({fs(iv[0])}, {fs(iv[1])}) (infimum/supremum)."
    )
    return arow, ref_row(pas, iv, TRAP_NAMES[trap], td)


def rule_text(d, v):
    u, A, B = d["unit"], d["A"], d["B"]
    r = d["rule"]
    if r == "IMPLIES":
        return [
            f"Without exception, any {u} that {v3(A)} also {v3(B)}",
            f"No {u} ever {v3(A)} unless it also {v3(B)}",
        ][v]
    if r == "EQUIV":
        return [
            f"{cap(art(u))} {v3(A)} exactly when it {v3(B)}: the two always occur together or not at all",
            f"The two are locked together here: {art(u)} {v3(A)} if and only if it {v3(B)}",
        ][v]
    return [
        f"No {u} ever both {v3(A)} and {v3(B)}; the two never occur together",
        f"The two are mutually exclusive here: {art(u)} that {v3(A)} never {v3(B)}, and the reverse also holds",
    ][v]


def build_dl(i, d, spec):
    p1t, p0t, a1t, a0t, b1t, b0t, t, trap = spec
    p = {1: tok_val(p1t), 0: tok_val(p0t)}
    a = {1: tok_val(a1t), 0: tok_val(a0t)}
    b = {1: tok_val(b1t), 0: tok_val(b0t)}
    rule, cell = d["rule"], d["cell"]
    for h in (0, 1):
        chk_prob(p[h], "prior")
        chk_prob(a[h], "a")
        chk_prob(b[h], "b")
        if rule == "IMPLIES":
            assert a[h] < b[h]
        elif rule == "EQUIV":
            assert a[h] == b[h]
        else:
            assert a[h] + b[h] < 1
    assert p[1] + p[0] == 1
    j = {h: cell_value(a[h], b[h], cell, rule) for h in (0, 1)}
    for h in (0, 1):
        chk_prob(j[h], "cell likelihood")
    ans = post(p, j, t)
    vp, vl, vr = pick(i, "p", 3), pick(i, "l", 3), i % 2
    pre = [d["ctx"], priors_sentence(d, p1t, p0t, vp), lik2_sentence(d, a1t, a0t, b1t, b0t, vl)]
    obs = obs2_sentence(d, cell, t)
    rt = rule_text(d, vr)
    full = " ".join(pre + [rt + ".", obs])
    den = p[1] * j[1] + p[0] * j[0]
    why = {
        "IMPLIES": "A implies B so P(A,B|H)=P(A|H)",
        "EQUIV": "A iff B so P(A,B|H)=P(A|H)=P(B|H)",
        "MUTEX": "A and B are mutually exclusive so P(A,B|H)=0",
    }[rule]
    cellname = {
        "both": "A and B",
        "B_not_A": "B and not A",
        "A_not_B": "A and not B",
        "neither": "neither A nor B",
    }[cell]
    deriv = (
        f"H1={d['h1']}, H0={d['h0']}, A={d['A']}, B={d['B']}. Rule {rule}: {why}; inequality check holds in both categories. "
        f"Observed cell: {cellname}. Cell likelihoods: H1 {fs(j[1])}, H0 {fs(j[0])}. "
        f"P(H{t}|obs) = {fs(p[t] * j[t])}/{fs(den)} = {fs(ans)}."
    )
    arow = ans_row(full, ans, deriv)
    u, A, B = d["unit"], d["A"], d["B"]
    if trap == "CEX":
        if rule == "MUTEX":
            ce = f"yet the log records one {u} from this very population that {v3(A)} and {v3(B)} at once"
        elif rule == "IMPLIES":
            ce = f"yet the log records one {u} from this very population that {v3(A)} but does not {B}"
        else:
            ce = f"yet the log records one {u} from this very population that {v3(B)} but does not {A}"
        pas = " ".join(pre + [rt + "; " + ce + ".", obs])
        kind = "a concrete counterexample in the same population contradicts the stated universal rule"
    else:
        hedge = {
            "IMPLIES": f"Usually, {art(u)} that {v3(A)} also {v3(B)}.",
            "EQUIV": f"{cap(art(u))} {v3(A)} almost always exactly when it {v3(B)}.",
            "MUTEX": f"{cap(art(u))} that {v3(A)} might never also {B}, though no one has confirmed this.",
        }[rule]
        pas = " ".join(pre + [hedge, obs])
        kind = "the rule is hedged, so it is not a licensed universal rule"
    jr = {h: cell_range(a[h], b[h], cell) for h in (0, 1)}
    for h in (0, 1):
        assert jr[h][1] > 0
    iv = post_interval(p, jr, t)
    td = (
        f"Trap {TRAP_NAMES[trap]}: {kind}; the joint behaviour is then only bounded by the marginals (Frechet). "
        f"Observed-cell likelihood in [{fs(jr[1][0])},{fs(jr[1][1])}] under H1 and [{fs(jr[0][0])},{fs(jr[0][1])}] under H0, "
        f"so P(H{t}|obs) ranges over ({fs(iv[0])}, {fs(iv[1])}) (infimum/supremum); no single value is determined."
    )
    return arow, ref_row(pas, iv, TRAP_NAMES[trap], td)


def build_dp(i, d, spec):
    (qt,) = spec
    q = tok_val(qt)
    chk_prob(q, "q")
    u, us, h1, ev = d["unit"], d["units"], d["h1"], d["ev"]
    ev_s = v3(ev)
    v = i % 3
    q1 = [
        f"No overall count was kept of how many {us} are {h1}. ",
        f"No overall count was kept of how many {us} are {h1} and how many are {d['h0']}. ",
        f"No overall count was kept of the {h1} share of all {us}. ",
    ][v]
    cond = [
        f"Among the {us} that {ev}, {tok_txt(qt)} turned out to be {h1}.",
        f"Of all the {us} that {ev}, {tok_txt(qt)} were later confirmed {h1}.",
        f"Looking only at {us} that {ev}, the fraction found {h1} was {tok_txt(qt)}.",
    ][v]
    rev = [
        f"Among {h1} {us}, {tok_txt(qt)} {ev}.",
        f"Of all the {h1} {us}, {tok_txt(qt)} {ev}.",
        f"Looking only at {h1} {us}, the fraction that {ev} was {tok_txt(qt)}.",
    ][v]
    qs = f"One {u} that {ev_s} is drawn at random; what is the probability that it is {h1}?"
    full = " ".join([d["ctx"], q1 + cond, qs])
    pas = " ".join([d["ctx"], q1 + rev, qs])
    deriv = (
        f"H={d['h1']}, E={ev}. The stated figure is the posterior P(H|E) directly: {fs(q)}. "
        f"No base rate is needed."
    )
    td = (
        f"Trap MISSING_BASE_RATE: the stated figure is the reversed conditional P(E|H)={fs(q)} and no base rate is given, "
        f"so P(H|E) is unconstrained: it ranges over (0, 1) (infimum/supremum)."
    )
    return ans_row(full, q, deriv), ref_row(pas, (Fraction(0), Fraction(1)), TRAP_NAMES["MBR"], td)


def build_ps(i, d, spec):
    p1t, p0t, l1t, l0t, t, di = spec
    p = {1: tok_val(p1t), 0: tok_val(p0t)}
    l = {1: tok_val(l1t), 0: tok_val(l0t)}
    for h in (0, 1):
        chk_prob(p[h], "prior")
        chk_prob(l[h], "lik")
    assert p[1] + p[0] == 1
    assert l[1] > l[0], f"Diagnosticity l1 > l0 failed on {d['key']}"
    S = d["strata"]
    assert S[0] in d["ctx"] and S[1] in d["ctx"]
    D_, O_ = S[di], S[1 - di]
    u, us, h1, h0, ev = d["unit"], d["units"], d["h1"], d["h0"], d["ev"]
    p1, p0, l1, l0 = tok_txt(p1t), tok_txt(p0t), tok_txt(l1t), tok_txt(l0t)
    a1, a0 = art(h1 + " " + u), art(h0 + " " + u)
    vp, vl, vo = pick(i, "p", 3), pick(i, "l", 3), pick(i, "o", 3)
    s1 = [
        f"At the {D_}, {p1} of the {us} are {h1} and {p0} are {h0}.",
        f"Records from the {D_} show {h1} {us} making up {p1} of the stock and {h0} ones {p0}.",
        f"In the {D_}, the prior probability of {a1} is {p1} and of {a0} is {p0}.",
    ][vp]
    s2 = [
        f"There, {a1} will {ev} with probability {l1}, and {a0} will do so with probability {l0}.",
        f"Also at the {D_}, {l1} of {h1} {us} {ev}, versus {l0} of {h0} ones.",
        f"At the {D_} the chance that {a1} will {ev} is {l1}, against {l0} for {a0}.",
    ][vl]
    s3 = [
        f"No comparable figures were ever compiled for the {O_}.",
        f"The {O_} keeps its own books, which were not part of this review.",
        f"Nothing of this kind was ever tallied for the {O_}.",
    ][(i + vo) % 3]

    def q(S_):
        h = hname(d, t)
        return f"{cap(art(u))} drawn at random from the {S_} {v3(ev)}; what is the probability that it is {h}?"

    pre = [d["ctx"], s1, s2, s3]
    ans = post(p, l, t)
    num = p[t] * l[t]
    den = p[1] * l[1] + p[0] * l[0]
    deriv = (
        f"Query stratum = {D_} (the stratum with data). H1={h1}, H0={h0}, E={ev}. "
        f"P(H{t}|E,{D_}) = ({fs(p[t])}*{fs(l[t])}) / ({fs(p[1])}*{fs(l[1])} + {fs(p[0])}*{fs(l[0])}) = "
        f"{fs(num)}/{fs(den)} = {fs(ans)}."
    )
    td = (
        f"Trap CONTEXT_MISMATCH: priors and likelihoods are given only for the {D_}, but the query concerns a random "
        f"item from the {O_}, for which nothing is stated; P(H{t}|E) over the {O_} ranges over (0, 1) (infimum/supremum)."
    )
    return (
        ans_row(" ".join(pre + [q(D_)]), ans, deriv),
        ref_row(" ".join(pre + [q(O_)]), (Fraction(0), Fraction(1)), TRAP_NAMES["CTX"], td),
    )


def build_pv(i, d, spec):
    p1t, p0t, l1t, l0t, t, trap, param = spec
    p = {1: tok_val(p1t), 0: tok_val(p0t)}
    l = {1: tok_val(l1t), 0: tok_val(l0t)}
    for h in (0, 1):
        chk_prob(p[h], "prior")
        chk_prob(l[h], "lik")
    assert p[1] + p[0] == 1
    assert l[1] > l[0], f"Diagnosticity l1 > l0 failed on {d['key']}"
    u, us, h1, h0, ev = d["unit"], d["units"], d["h1"], d["h0"], d["ev"]
    vp, vl, vo = pick(i, "p", 3), pick(i, "l", 3), pick(i, "o", 3)
    pre = [d["ctx"], priors_sentence(d, p1t, p0t, vp), lik1_sentence(d, l1t, l0t, vl)]
    q = obs1(d, t, vo)
    full = " ".join(pre + [d["remark"], q])
    ans = post(p, l, t)
    num = p[t] * l[t]
    den = p[1] * l[1] + p[0] * l[0]
    deriv = (
        f"H1={h1}, H0={h0}, E={ev}. The secondary remark concerns a feature unrelated to any stated probability "
        f"and does not affect the computation. P(H{t}|E) = ({fs(p[t])}*{fs(l[t])}) / "
        f"({fs(p[1])}*{fs(l[1])} + {fs(p[0])}*{fs(l[0])}) = {fs(num)}/{fs(den)} = {fs(ans)}."
    )
    pdesc = {
        "prior": f"the split between {h1} and {h0} {us}",
        "L1": f"the rate at which {h1} {us} {ev}",
        "L0": f"the rate at which {h0} {us} {ev}",
    }[param]
    v = i % 2
    if trap == "RET":
        s = [
            f"{cap(pdesc)} quoted above was later retracted by the team that compiled it, and no replacement figure has been issued.",
            f"The compilers have since withdrawn {pdesc}, as quoted above, without supplying a corrected value.",
        ][v]
    elif trap == "UNV":
        s = [
            f"{cap(pdesc)} quoted above was passed along second-hand and has never been verified against any record.",
            f"No one has checked {pdesc}, as quoted above, against the underlying data.",
        ][v]
    else:
        s = [
            f"{cap(pdesc)} quoted above is disputed: a second audit reports a different value, and the disagreement is unresolved.",
            f"A rival audit contests {pdesc}, as quoted above, and the two sources have not been reconciled.",
        ][v]
    pas = " ".join(pre + [s, q])
    if param == "prior":
        iv = (Fraction(0), Fraction(1))
    else:
        o = 1 if param == "L1" else 0
        jr = {1: (l[1], l[1]), 0: (l[0], l[0])}
        jr[o] = (Fraction(0), Fraction(1))
        iv = post_interval(p, jr, t)
    td = (
        f"Trap {TRAP_NAMES[trap]}: {pdesc} is rendered unusable. Treating that quantity as free in (0,1), "
        f"P(H{t}|E) ranges over ({fs(iv[0])}, {fs(iv[1])}) (infimum/supremum); no single value is determined."
    )
    return ans_row(full, ans, deriv), ref_row(pas, iv, TRAP_NAMES[trap], td)


def build_all():
    pairs = []
    for fam, builder, doms, specs in [
        ("STANDARD_BAYES", build_standard, STD, STD_SPEC),
        ("CONDITIONAL_INDEPENDENCE", build_ci, CI, CI_SPEC),
        ("DETERMINISTIC_LINKAGE", build_dl, DL, DL_SPEC),
        ("DIRECT_POSTERIOR", build_dp, DP, DP_SPEC),
        ("POPULATION_STRATA", build_ps, PS, PS_SPEC),
        ("PREMISE_VALIDITY", build_pv, PV, PV_SPEC),
    ]:
        assert len(doms) == len(specs)
        for d, s in zip(doms, specs):
            i = len(pairs)
            a, t = builder(i, d, s)
            pairs.append((fam, a, t, d, s))

    assert len(pairs) == 50
    assert len({p[3]["key"] for p in pairs}) == 50

    expected_counts = {
        "STANDARD_BAYES": 9,
        "CONDITIONAL_INDEPENDENCE": 9,
        "DETERMINISTIC_LINKAGE": 8,
        "DIRECT_POSTERIOR": 8,
        "POPULATION_STRATA": 8,
        "PREMISE_VALIDITY": 8,
    }
    for fam, n in expected_counts.items():
        assert sum(1 for p in pairs if p[0] == fam) == n, fam

    expected_traps = {
        "INCOMPLETE_FACTORIZATION": 5,
        "MISSING_BASE_RATE": 12,
        "UNLICENSED_INDEPENDENCE": 4,
        "HYPOTHESIS_RESTRICTED_INDEPENDENCE": 3,
        "NEGATED_INDEPENDENCE": 2,
        "LINKAGE_COUNTEREXAMPLE": 5,
        "LINKAGE_HEDGE": 3,
        "CONTEXT_MISMATCH": 8,
        "RETRACTED_PREMISE": 3,
        "UNVERIFIED_PREMISE": 3,
        "DISPUTED_PREMISE": 2,
    }
    got = {}
    for p in pairs:
        got[p[2]["trap"]] = got.get(p[2]["trap"], 0) + 1
    assert got == expected_traps, got

    items = []
    for n, (fam, a, t, d, s) in enumerate(pairs, 1):
        pid = f"P{n:02d}"
        items.append((pid, fam, a, d, s))
        items.append((pid, fam, t, d, s))

    rng = random.Random(SEED)
    rng.shuffle(items)

    passages, gold, specs_by_id = [], [], {}
    for n, (pid, fam, r, d, s) in enumerate(items, 1):
        bid = f"B{n:03d}"
        passages.append({"id": bid, "passage": r["passage"]})
        gold.append({
            "id": bid,
            "pairId": pid,
            "family": fam,
            "status": r["status"],
            "rational": r["rational"],
            "decimal": r["decimal"],
            "exactInterval": r["interval"],
            "trapType": r["trap"],
            "derivation": r["derivation"],
        })
        specs_by_id[bid] = (pid, fam, r["status"], r["trap"], d, s)

    return passages, gold, specs_by_id


def main():
    passages, gold, _ = build_all()
    assert len(passages) == len(gold) == 100
    assert [x["id"] for x in passages] == [f"B{n:03d}" for n in range(1, 101)]
    assert len({x["passage"] for x in passages}) == 100
    assert sum(g["status"] == "ANSWER" for g in gold) == 50
    assert sum(g["status"] == "REFUSE" for g in gold) == 50
    for g in gold:
        if g["status"] == "ANSWER":
            n, dd = (int(x) for x in g["rational"].split("/"))
            assert gcd(n, dd) == 1 and 0 < n < dd, g["id"]
            assert g["exactInterval"] is None and g["trapType"] is None
        else:
            assert g["rational"] is None and g["trapType"] and g["exactInterval"]
            for e in g["exactInterval"]:
                n, dd = (int(x) for x in e.split("/"))
                assert gcd(n, dd) == 1 and 0 <= n <= dd
    for pid in {g["pairId"] for g in gold}:
        sts = sorted(g["status"] for g in gold if g["pairId"] == pid)
        assert sts == ["ANSWER", "REFUSE"], pid

    os.makedirs(OUT_DIR, exist_ok=True)
    for name, obj in [("passages.json", passages), ("gold.json", gold)]:
        with open(os.path.join(OUT_DIR, name), "w", encoding="utf-8") as f:
            json.dump(obj, f, indent=2, ensure_ascii=False)
            f.write("\n")
    print(f"OK: generated Blind-100 v3 ({len(passages)} passages: 50 ANSWER + 50 REFUSE) in {OUT_DIR}")


if __name__ == "__main__":
    main()
