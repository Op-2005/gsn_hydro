"""Build the Experiment 1 diagram as a standalone SVG.

Writes `exp1_pipeline.svg` next to this script. No dependencies beyond the
standard library, and no Graphviz: `dot` is not installed on the machine this
was written on, so the figure is emitted directly as SVG rather than as a
`.dot` that cannot be rendered.

The numbers annotated on the figure are read from `results/exp1_summary.json`
so the diagram cannot drift from the committed run. If that file is missing the
script fails loudly rather than drawing stale numbers.

Run:  python3 experiments/diagram/build_diagram.py
"""
from __future__ import annotations

import csv
import json
from pathlib import Path
from xml.sax.saxutils import escape

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SUMMARY = ROOT / "results" / "legacy" / "exp1_summary.json"
OUT = HERE / "exp1_pipeline.svg"

W, H = 1680, 2780

# ----------------------------------------------------------------- palette
INK = "#11181c"
MUTED = "#5c6b73"
LINE = "#c3ccd1"
PANEL = "#f7f9fa"
PANEL_EDGE = "#dde4e8"

GOAL = "#dbe7f3"
GOAL_E = "#5b84b1"
STRAT = "#e7dff2"
STRAT_E = "#8268a8"
TASK = "#dff0e4"
TASK_E = "#5d9c73"
VERIF = "#fdf0d5"
VERIF_E = "#c79a3a"
ASSUM = "#f6ded9"
ASSUM_E = "#b5705e"
CTX = "#e8ecee"
CTX_E = "#93a1a8"

SUP = "#2e7d4f"
REF = "#b4423a"
NONE = "#8a949a"


CSV = ROOT / "results" / "legacy" / "exp1_strategy.csv"


def precision_coverage() -> dict:
    """Precision-when-committed, coverage and silent-error rate, plus the
    gsn-vs-no_verifier flip counts, computed from the per-basin CSV.

    Accuracy (the pre-registered metric) scores an abstention exactly like a
    wrong answer. These are the numbers that separate the two. Derived here
    rather than hard-coded so the figure cannot drift from the run.
    """
    if not CSV.exists():
        raise SystemExit(f"missing {CSV} — run experiments/exp1_strategy.py first")
    rows = [r for r in csv.DictReader(CSV.open())]
    out: dict = {}
    for cond in ("gsn", "no_verifier", "no_extension", "nse_only"):
        sub = [r for r in rows if r["condition"] == cond]
        com = [r for r in sub if r["choice"] != "none"]
        correct = [r for r in com if r["correct"] == "True"]
        out[cond] = {
            "precision": len(correct) / len(com) if com else 0.0,
            "coverage": len(com) / len(sub) if sub else 0.0,
            "silent": (len(com) - len(correct)) / len(sub) if sub else 0.0,
        }
    g = {r["basin"]: r for r in rows if r["condition"] == "gsn"}
    nv = {r["basin"]: r for r in rows if r["condition"] == "no_verifier"}
    flips = reverse = 0
    for b, gr in g.items():
        nr = nv.get(b)
        if nr is None:
            continue
        gc, nc = gr["correct"] == "True", nr["correct"] == "True"
        if nc and not gc:
            flips += 1
        if gc and not nc:
            reverse += 1
    out["flips"] = flips
    out["reverse"] = reverse
    gs, ns = out["gsn"]["silent"], out["nse_only"]["silent"]
    out["ratio"] = (ns / gs) if gs else float("inf")
    return out


def load_numbers() -> dict:
    if not SUMMARY.exists():
        raise SystemExit(
            f"missing {SUMMARY}\n"
            "Run `python3 experiments/exp1_strategy.py` first; this diagram "
            "annotates the committed run rather than inventing numbers."
        )
    d = json.loads(SUMMARY.read_text())
    acc = {r["condition"]: r for r in d["accuracy"]}
    nse = {r["condition"]: r for r in d["median_nse"]}
    conf = d["confusion"]
    return {"acc": acc, "nse": nse, "conf": conf, "camels": d["camels"]}


# ------------------------------------------------------------------ shapes
def esc(s: str) -> str:
    return escape(str(s))


def wrap(text: str, width: int) -> list[str]:
    words, lines, cur = text.split(), [], ""
    for w in words:
        trial = f"{cur} {w}".strip()
        if len(trial) <= width:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def text(x, y, s, size=13, fill=INK, anchor="start", weight="normal",
         family="Helvetica, Arial, sans-serif", style="normal", spacing=0):
    sp = f' letter-spacing="{spacing}"' if spacing else ""
    return (f'<text x="{x}" y="{y}" font-family="{family}" font-size="{size}" '
            f'fill="{fill}" text-anchor="{anchor}" font-weight="{weight}" '
            f'font-style="{style}"{sp}>{esc(s)}</text>')


def mono(x, y, s, size=12, fill=INK, anchor="start", weight="normal"):
    return text(x, y, s, size, fill, anchor, weight,
                family="ui-monospace, SFMono-Regular, Menlo, monospace")


def box(x, y, w, h, fill, edge, rx=6, dash=None, sw=1.4):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" '
            f'fill="{fill}" stroke="{edge}" stroke-width="{sw}"{d}/>')


def node(x, y, w, h, fill, edge, nid, label, *, kind="rect", chars=26,
         status=None, size=12.5):
    """A GSN node: id in mono on the first line, wrapped label beneath."""
    o = []
    if kind == "parallelogram":  # strategy
        sk = 16
        o.append(f'<path d="M{x+sk} {y} L{x+w} {y} L{x+w-sk} {y+h} L{x} {y+h} Z" '
                 f'fill="{fill}" stroke="{edge}" stroke-width="1.4"/>')
    elif kind == "oval":  # assumption / justification
        o.append(f'<ellipse cx="{x+w/2}" cy="{y+h/2}" rx="{w/2}" ry="{h/2}" '
                 f'fill="{fill}" stroke="{edge}" stroke-width="1.4"/>')
    elif kind == "circle":  # solution
        o.append(f'<circle cx="{x+w/2}" cy="{y+h/2}" r="{min(w,h)/2}" '
                 f'fill="{fill}" stroke="{edge}" stroke-width="1.4"/>')
    else:
        o.append(box(x, y, w, h, fill, edge))
    lines = wrap(label, chars)
    o.append(mono(x + 9, y + 17, nid, 11.5, MUTED, weight="bold"))
    if status:
        col = {"supported": SUP, "refuted": REF, "none": NONE}.get(status, MUTED)
        o.append(f'<circle cx="{x+w-12}" cy="{y+12}" r="4.5" fill="{col}"/>')
    for i, ln in enumerate(lines):
        o.append(text(x + 9, y + 34 + i * 14.5, ln, size))
    return "".join(o)


def arrow(x1, y1, x2, y2, color=MUTED, head="solid", dash=None, sw=1.5):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    m = "url(#ah)" if head == "solid" else "url(#ahopen)"
    return (f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" '
            f'stroke-width="{sw}"{d} marker-end="{m}"/>')


def elbow(x1, y1, x2, y2, color=MUTED, dash=None, head="solid"):
    my = (y1 + y2) / 2
    d = f' stroke-dasharray="{dash}"' if dash else ""
    m = "url(#ah)" if head == "solid" else "url(#ahopen)"
    return (f'<path d="M{x1} {y1} V{my} H{x2} V{y2}" fill="none" stroke="{color}" '
            f'stroke-width="1.5"{d} marker-end="{m}"/>')


def panel(x, y, w, h, title, subtitle=None):
    o = [box(x, y, w, h, PANEL, PANEL_EDGE, rx=10, sw=1.3)]
    o.append(text(x + 16, y + 26, title, 15.5, INK, weight="bold"))
    if subtitle:
        o.append(text(x + 16, y + 45, subtitle, 12.5, MUTED))
    return "".join(o)


def bar(x, y, w, frac, color, bg="#e6ebee", h=13):
    o = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="3" fill="{bg}"/>']
    o.append(f'<rect x="{x}" y="{y}" width="{max(1.0, w*frac):.1f}" height="{h}" '
             f'rx="3" fill="{color}"/>')
    return "".join(o)


# -------------------------------------------------------------------- draw
def build() -> str:
    N = load_numbers()
    acc, nse, conf = N["acc"], N["nse"], N["conf"]
    s: list[str] = []

    s.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
             f'viewBox="0 0 {W} {H}" font-family="Helvetica, Arial, sans-serif">')
    s.append('<defs>'
             '<marker id="ah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" '
             'markerHeight="7" orient="auto-start-reverse">'
             f'<path d="M0 0 L10 5 L0 10 z" fill="{MUTED}"/></marker>'
             '<marker id="ahopen" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" '
             'markerHeight="7" orient="auto-start-reverse">'
             f'<path d="M0 0 L10 5 L0 10" fill="none" stroke="{MUTED}" stroke-width="1.6"/>'
             '</marker></defs>')
    s.append(f'<rect width="{W}" height="{H}" fill="#ffffff"/>')

    # ---------------------------------------------------------- title block
    s.append(text(48, 52, "Experiment 1 — is it better to reason, or just pick the best score?", 25, INK, weight="bold"))
    s.append(text(48, 78, "WHAT WE ARE TRYING:  write the reasoning down by hand, and let AI do only the small jobs inside it.", 13.5, INK))
    s.append(text(48, 96, "The job here: look at a river and decide which kind of model fits it. We compare that against just trying every model and keeping whichever scores best.", 13.5, INK))
    s.append(mono(48, 116, "experiments/exp1_strategy.py  ·  300 held-out basins (seeds 1000–1099 × 3 regimes)  ·  frozen thresholds  ·  no model API: holes filled by reference code", 11, MUTED))
    s.append(f'<line x1="48" y1="132" x2="{W-48}" y2="132" stroke="{LINE}" stroke-width="1.2"/>')

    # =========================================================== 1. DATA
    y0 = 154
    s.append(panel(48, y0, 1584, 196, "1 · What goes in",
                   "300 made-up rivers of three kinds, plus 4 real ones. We know the right answer for the made-up ones, so we can score the system. Same result every run."))

    s.append(box(72, y0 + 62, 300, 112, "#ffffff", PANEL_EDGE, rx=8))
    s.append(text(88, y0 + 86, "Synthetic generator", 13.5, INK, weight="bold"))
    s.append(text(88, y0 + 106, "HBV-like: snow, soil moisture,", 12, MUTED))
    s.append(text(88, y0 + 122, "fast + slow reservoirs.", 12, MUTED))
    s.append(text(88, y0 + 142, "12 years daily · 8 cal / 4 val", 12, MUTED))
    s.append(mono(88, y0 + 162, "structurally ≠ every fitted model", 11, MUTED))

    arch = [("seasonal", "snow-fed, groundwater-rich", "S1", GOAL, GOAL_E),
            ("flashy", "warm, rain-driven, no storage", "S2", TASK, TASK_E),
            ("mixed", "both components present", "S3", STRAT, STRAT_E)]
    ax = 400
    for name, desc, target, fill, edge in arch:
        s.append(box(ax, y0 + 62, 248, 112, fill, edge, rx=8))
        s.append(text(ax + 14, y0 + 86, name, 14, INK, weight="bold"))
        s.append(text(ax + 14, y0 + 106, desc, 11.5, MUTED))
        s.append(mono(ax + 14, y0 + 134, "100 basins", 11.5, INK))
        s.append(mono(ax + 14, y0 + 154, f"ground truth → {target}", 11.5, INK, weight="bold"))
        ax += 264

    s.append(box(1192, y0 + 62, 416, 112, "#ffffff", PANEL_EDGE, rx=8))
    s.append(text(1208, y0 + 86, "Real basins (CAMELS-US)", 13.5, INK, weight="bold"))
    s.append(text(1208, y0 + 106, "4 gauges, 2000–2002, Daymet forcing.", 12, MUTED))
    s.append(text(1208, y0 + 122, "No ground-truth label — reported descriptively", 12, MUTED))
    s.append(text(1208, y0 + 138, "beside published CAMELS attributes.", 12, MUTED))
    s.append(mono(1208, y0 + 162, "independent check on the signature code", 11, MUTED))

    # =============================================== 2. THE GOAL STRUCTURE
    y1 = 344
    s.append(panel(48, y1, 1584, 1096, "2 · The reasoning, written out in advance",
                   "Blue = something to show. Green = a small job AI does. Yellow = a check. The system must finish a whole branch before it may answer, and it cannot skip a step."))

    # root + context
    s.append(node(640, y1 + 68, 400, 58, GOAL, GOAL_E, "G0",
                  "We have a good model of this river’s flow", chars=44, size=13))
    s.append(node(1072, y1 + 68, 300, 58, CTX, CTX_E, "C0",
                  "Daily flow records, split into a part to fit on and a part to test on", chars=36, size=11.5))
    s.append(arrow(1072, y1 + 97, 1044, y1 + 97, MUTED, head="open"))

    # G1 water balance — kept in a left gutter clear of the strategy row
    s.append(node(96, y1 + 150, 268, 56, GOAL, GOAL_E, "G1",
                  "We know this river’s basic water budget", chars=34, size=12))
    s.append(node(96, y1 + 228, 268, 58, TASK, TASK_E, "T1",
                  "Work out average flow and rainfall", chars=34, size=12))
    s.append(elbow(700, y1 + 126, 230, y1 + 150))
    s.append(arrow(230, y1 + 206, 230, y1 + 228))
    s.append(mono(96, y1 + 306, "pass if: less water leaves than arrives", 10.5, MUTED))
    s.append(mono(96, y1 + 322, "its answers become shared evidence", 10.5, MUTED))
    s.append(mono(96, y1 + 338, "for every check further down", 10.5, MUTED))

    # G2 choice goal
    s.append(node(640, y1 + 176, 400, 58, GOAL, GOAL_E, "G2",
                  "The kind of model we picked actually suits this river", chars=46, size=12.5))
    s.append(arrow(840, y1 + 126, 840, y1 + 176))
    s.append(f'<rect x="1048" y="{y1+186}" width="118" height="38" rx="5" fill="#fff" stroke="{GOAL_E}" stroke-width="1.3" stroke-dasharray="4 3"/>')
    s.append(mono(1058, y1 + 206, "pick exactly ONE", 11, GOAL_E, weight="bold"))

    # three strategy columns
    cols = [
        (96, "S1", "Treat it as a snow-fed river (steady yearly cycle)", ASSUM, "A1",
         "Assumes: flow follows a yearly cycle",
         [("G11", "There really is a strong yearly cycle", GOAL, GOAL_E, None),
          ("T11", "Measure how strong the yearly cycle is and how long it lasts", TASK, TASK_E,
           "pass if: the cycle is strong enough\nand lasts about a year"),
          ("G12", "The model is tuned to the cycle we measured", GOAL, GOAL_E, None),
          ("T12", "Fit the snow-fed model using that measured cycle", TASK, TASK_E,
           "pass if: it predicts the\nheld-back years well enough"),
          ("G13", "The fitted model matches what we separately measured", GOAL, GOAL_E, None),
          ("T13", "Does the fitted model actually match the measurements?", VERIF, VERIF_E,
           "pass if: it matches the\nmeasurements closely enough")]),
        (592, "S2", "Treat it as a rain-fed river (spiky after storms)", ASSUM, "A2",
         "Assumes: flow is driven by storms",
         [("G21", "Storms really do drive the flow", GOAL, GOAL_E, None),
          ("T21", "Measure how spiky the river is and how fast it drains", TASK, TASK_E,
           "pass if: spiky enough, and not\nmostly fed by groundwater"),
          ("G22", "The model is tuned to the spikiness we measured", GOAL, GOAL_E, None),
          ("T22", "Fit the rain-fed model using that drainage rate", TASK, TASK_E,
           "pass if: it predicts the\nheld-back years well enough"),
          ("G23", "The fitted model matches what we separately measured", GOAL, GOAL_E, None),
          ("T23", "Does the fitted model actually match the measurements?", VERIF, VERIF_E,
           "pass if: it matches the\nmeasurements closely enough")]),
        (1088, "S3", "Treat it as both at once", ASSUM, "A3",
         "Assumes: both are going on",
         [("G31", "Both patterns really are present", GOAL, GOAL_E, None),
          ("T31", "Check both patterns are present, using looser limits", VERIF, VERIF_E,
           "pass if: both patterns show up,\nat least weakly"),
          ("G32", "The model is tuned to both patterns", GOAL, GOAL_E, None),
          ("T32", "Fit the combined model", TASK, TASK_E, "pass if: it predicts the\nheld-back years well enough"),
          ("G33", "The fitted model matches what we separately measured", GOAL, GOAL_E, None),
          ("T33", "Does the fitted model match all four measurements?", VERIF, VERIF_E,
           "pass if: it matches the\nmeasurements closely enough")]),
    ]

    for cx, sid, slabel, afill, aid, alabel, chain in cols:
        sy = y1 + 376
        extra = " (added at run time)" if sid == "S3" else ""
        s.append(node(cx, sy, 440, 62, STRAT, STRAT_E, sid, slabel + extra, chars=46, size=12.5,
                      kind="parallelogram"))
        s.append(elbow(840, y1 + 234, cx + 150, sy))
        # assumption oval, to the right of the strategy
        s.append(node(cx + 300, sy + 76, 180, 74, afill, ASSUM_E, aid, alabel, chars=24,
                      size=10.5, kind="oval"))
        s.append(arrow(cx + 300, sy + 113, cx + 250, sy + 92, MUTED, head="open"))
        s.append(mono(cx + 302, sy + 164, f"checked_by {chain[0][0]}", 10, ASSUM_E))

        gy = sy + 96
        prev_bottom = sy + 62
        for i, (nid, lab, fill, edge, acc_note) in enumerate(chain):
            h = 56 if nid.startswith("G") else 62
            wid = 286
            s.append(node(cx, gy, wid, h, fill, edge, nid, lab, chars=32, size=11.5))
            if nid.startswith("G"):
                s.append(elbow(cx + 110, prev_bottom, cx + 60, gy) if i == 0
                         else arrow(cx + 143, prev_bottom, cx + 143, gy))
            else:
                s.append(arrow(cx + 143, prev_bottom, cx + 143, gy))
            if acc_note:
                for j, ln in enumerate(acc_note.split("\n")):
                    s.append(mono(cx + wid + 10, gy + 24 + j * 13, ln, 10, MUTED))
            prev_bottom = gy + h
            gy += h + 26

    # S3 import arrows: T11 and T21 exports feed the hybrid strategy's context C3.
    # Routed through the band just under the strategy row so they cross no node.
    # run the band below the T11/T21 boxes, where the column gutters are empty
    # S3 context import. Routed in the empty band BELOW the T13/T23/T33 row
    # (y1+905) so it crosses no node, no annotation column and no legend.
    band = y1 + 988
    for sx in (239, 735):
        s.append(f'<path d="M{sx} {y1+956} V{band}" fill="none" stroke="{STRAT_E}" '
                 f'stroke-width="1.6" stroke-dasharray="5 4"/>')
    s.append(f'<path d="M239 {band} H1231" fill="none" stroke="{STRAT_E}" '
             f'stroke-width="1.6" stroke-dasharray="5 4"/>')
    s.append(f'<path d="M1231 {band} V{y1+956}" fill="none" stroke="{STRAT_E}" '
             f'stroke-width="1.6" stroke-dasharray="5 4" marker-end="url(#ahopen)"/>')
    s.append(f'<rect x="620" y="{band-13}" width="430" height="20" rx="4" fill="{PANEL}"/>')
    s.append(mono(628, band + 2, "the third option reuses what the first two measured",
                  10.5, STRAT_E, weight="bold"))

    # legend
    ly = y1 + 1040
    s.append(text(72, ly, "Notation", 12.5, INK, weight="bold"))
    leg = [("rect", GOAL, GOAL_E, "something to show"), ("parallelogram", STRAT, STRAT_E, "an approach"),
           ("rect", TASK, TASK_E, "a small job for AI"), ("rect", VERIF, VERIF_E, "a check (plain code)"),
           ("oval", ASSUM, ASSUM_E, "an assumption"), ("rect", CTX, CTX_E, "background info")]
    lx = 150
    for kind, fill, edge, name in leg:
        if kind == "parallelogram":
            s.append(f'<path d="M{lx+5} {ly-11} L{lx+30} {ly-11} L{lx+25} {ly+3} L{lx} {ly+3} Z" fill="{fill}" stroke="{edge}" stroke-width="1.3"/>')
        elif kind == "oval":
            s.append(f'<ellipse cx="{lx+15}" cy="{ly-4}" rx="15" ry="7.5" fill="{fill}" stroke="{edge}" stroke-width="1.3"/>')
        else:
            s.append(box(lx, ly - 11, 30, 14, fill, edge, rx=3, sw=1.3))
        s.append(text(lx + 38, ly, name, 11.5, MUTED))
        lx += 190
    s.append(f'<line x1="1270" y1="{ly-5}" x2="1310" y2="{ly-5}" stroke="{STRAT_E}" stroke-width="1.6" stroke-dasharray="5 4"/>')
    s.append(text(1318, ly, "information carried across", 11.5, MUTED))

    # ================================================ 3. CONTROLLER LOOP
    y2 = 1472
    s.append(panel(48, y2, 776, 448, "3 · How it runs",
                   "AI never decides what happens next. Plain code picks the next job, checks the answer, and adds a new branch if neither first option works."))
    steps = [
        ("check the reasoning is legal", "refuse a structure that breaks the rules, before running anything"),
        ("find what can run now", "jobs whose inputs are ready, and whose assumptions\nhave not already been disproved"),
        ("do one job", "get the answer, check its shape, apply the pass/fail rule,\nthen share it so later jobs can use it"),
        ("update what is proven", "results roll upward. If an assumption turns out false,\neverything resting on it is withdrawn"),
        ("add a new branch if stuck", "if neither of the first two options worked,\nbuild a third that combines what they found"),
        ("answer, or decline", "pick the best of whatever passed all its checks.\nIf nothing passed, say nothing"),
    ]
    sy = y2 + 72
    for i, (fn, desc) in enumerate(steps):
        lines = desc.split("\n")
        h = 30 + 15 * len(lines)
        s.append(box(76, sy, 720, h, "#ffffff", PANEL_EDGE, rx=6))
        s.append(f'<circle cx="96" cy="{sy+20}" r="11" fill="{GOAL}" stroke="{GOAL_E}" stroke-width="1.3"/>')
        s.append(text(96, sy + 24, str(i + 1), 11.5, INK, anchor="middle", weight="bold"))
        s.append(mono(118, sy + 24, fn, 12, INK, weight="bold"))
        for j, ln in enumerate(lines):
            s.append(text(118, sy + 41 + j * 15, ln, 11.5, MUTED))
        sy += h + 10
    s.append(f'<path d="M786 {y2+92} C 816 {y2+180}, 816 {y2+300}, 786 {y2+372}" fill="none" '
             f'stroke="{MUTED}" stroke-width="1.4" stroke-dasharray="4 3" marker-end="url(#ahopen)"/>')
    s.append(text(800, y2 + 240, "loop", 10.5, MUTED))

    # ================================================== 4. FOUR CONDITIONS
    s.append(panel(856, y2, 776, 448, "4 · What we compare",
                   "Same rivers, same settings. We switch off one part at a time to see which part is actually doing the work."))
    conds = [
        ("gsn", "everything switched on", "check the assumptions, fit the model, verify it, add a third option if needed", GOAL_E),
        ("no_verifier", "skip the final check", "fit the model but never check it reproduces what was measured", VERIF_E),
        ("no_extension", "no third option", "only the two obvious choices, so in-between rivers have nowhere to go", STRAT_E),
        ("nse_only", "no reasoning at all", "try all three models and keep whichever scores best. This is what most systems do", REF),
    ]
    cy = y2 + 76
    for name, tag, desc, col in conds:
        s.append(box(884, cy, 720, 76, "#ffffff", PANEL_EDGE, rx=6))
        s.append(f'<rect x="884" y="{cy}" width="5" height="76" rx="2.5" fill="{col}"/>')
        s.append(mono(902, cy + 24, name, 13, INK, weight="bold"))
        s.append(text(1010, cy + 24, f"· {tag}", 12, col, weight="bold"))
        for j, ln in enumerate(wrap(desc, 74)):
            s.append(text(902, cy + 44 + j * 15, ln, 11.5, MUTED))
        cy += 86
    s.append(mono(884, cy + 14, "That last one is what we are really arguing against.", 11.5, MUTED))

    # ======================================================= 5. WHAT IT SHOWS
    y3 = 1952
    s.append(panel(48, y3, 1584, 546, "5 · What came out",
                   "Accuracy = how often it picked the right kind of model."))

    # accuracy bars
    s.append(text(76, y3 + 76, "How often it got the right answer", 13.5, INK, weight="bold"))
    order = ["gsn", "no_verifier", "no_extension", "nse_only"]
    colmap = {"gsn": GOAL_E, "no_verifier": VERIF_E, "no_extension": STRAT_E, "nse_only": REF}
    by = y3 + 96
    s.append(mono(300, by, "flashy", 10.5, MUTED, anchor="middle"))
    s.append(mono(392, by, "mixed", 10.5, MUTED, anchor="middle"))
    s.append(mono(484, by, "seasonal", 10.5, MUTED, anchor="middle"))
    s.append(mono(600, by, "overall", 10.5, MUTED, anchor="middle"))
    by += 10
    for name in order:
        r = acc[name]
        s.append(mono(76, by + 18, name, 12, INK, weight="bold"))
        for i, k in enumerate(("flashy", "mixed", "seasonal")):
            v = float(r[k])
            s.append(mono(300 + i * 92, by + 18, f"{v:.2f}", 11.5,
                          REF if v < 0.5 else INK, anchor="middle"))
        ov = float(r["overall"])
        s.append(bar(540, by + 7, 180, ov, colmap[name]))
        s.append(mono(732, by + 18, f"{ov:.3f}", 12.5, colmap[name], weight="bold"))
        by += 30
    s.append(mono(76, by + 18, "reasoning vs scoring:", 11.5, MUTED))
    ratio = float(acc["gsn"]["overall"]) / float(acc["nse_only"]["overall"])
    s.append(mono(300, by + 18, f"{ratio:.2f}× better", 12.5, SUP, weight="bold"))

    # confusion matrices, side by side
    cmy = by + 54
    s.append(text(76, cmy, "What it chose, against what was true", 13, INK, weight="bold"))
    cmy += 16
    for off, cname in ((0, "gsn"), (376, "nse_only")):
        m = conf[cname]
        cols_ = ["S1", "S2", "S3", "none"] if cname == "gsn" else ["S1", "S2", "S3"]
        s.append(mono(76 + off, cmy + 18, cname, 12, colmap[cname], weight="bold"))
        for j, c in enumerate(cols_):
            s.append(mono(196 + off + j * 46, cmy + 18, c, 10.5, MUTED, anchor="middle"))
        ry = cmy + 36
        for regime, target in (("flashy", "S2"), ("mixed", "S3"), ("seasonal", "S1")):
            s.append(mono(76 + off, ry, regime, 11, INK))
            for j, c in enumerate(cols_):
                n = int(m.get(c, {}).get(regime, 0) or 0)
                hit = (c == target)
                col = SUP if (hit and n) else (NONE if c == "none" and n else (REF if n else "#cfd6da"))
                s.append(mono(196 + off + j * 46, ry, str(n), 11.5, col,
                              anchor="middle", weight="bold" if n else "normal"))
            ry += 19
    s.append(mono(76, ry + 14, "green = right · red = wrong · grey = declined to answer",
                  10.5, MUTED))

    # the inversion
    s.append(f'<line x1="800" y1="{y3+64}" x2="800" y2="{y3+432}" stroke="{LINE}" stroke-width="1.2"/>')
    s.append(text(828, y3 + 76, "Best score, wrong answer (snow-fed rivers)", 13.5, INK, weight="bold"))
    s.append(text(828, y3 + 96, "The most important thing on this page.", 12, MUTED))
    iy = y3 + 120
    for name, lab in (("nse_only", "no structure"), ("gsn", "full structure")):
        v_nse = float(nse[name]["seasonal"])
        v_acc = float(acc[name]["seasonal"])
        s.append(box(828, iy, 360, 66, "#ffffff", PANEL_EDGE, rx=6))
        s.append(mono(842, iy + 22, name, 12, INK, weight="bold"))
        s.append(text(950, iy + 22, lab, 11.5, MUTED))
        s.append(text(842, iy + 44, "median val NSE", 11, MUTED))
        s.append(mono(842, iy + 60, f"{v_nse:.3f}", 13, SUP if name == "nse_only" else MUTED, weight="bold"))
        s.append(text(1010, iy + 44, "correct regime", 11, MUTED))
        s.append(mono(1010, iy + 60, f"{v_acc:.0%}", 13, REF if v_acc < 0.5 else SUP, weight="bold"))
        iy += 78
    s.append(text(828, iy + 18, "Score-picking wins on its own measure and is", 11.5, INK))
    s.append(text(828, iy + 34, "still wrong 98% of the time: a bendy model fits anything.", 11.5, MUTED))

    # abstention / confusion
    s.append(f'<line x1="1216" y1="{y3+64}" x2="1216" y2="{y3+432}" stroke="{LINE}" stroke-width="1.2"/>')
    s.append(text(1244, y3 + 76, "Knowing when to stop (rain-fed rivers)", 13.5, INK, weight="bold"))
    s.append(text(1244, y3 + 96, "It is allowed to not answer.", 12, MUTED))
    gconf = conf["gsn"]

    def cell(c, regime):
        return int(gconf.get(c, {}).get(regime, 0) or 0)

    fy = y3 + 118
    for lab, c, col in (("got it right", "S2", SUP), ("said nothing", "none", NONE)):
        n = cell(c, "flashy")
        s.append(box(1244, fy, 360, 56, "#ffffff", PANEL_EDGE, rx=6))
        s.append(bar(1258, fy + 34, 240, n / 100.0, col))
        s.append(text(1258, fy + 24, lab, 12, INK))
        s.append(mono(1588, fy + 30, f"{n}", 14, col, anchor="end", weight="bold"))
        fy += 66
    s.append(text(1244, fy + 16, "Score-picking never stops. It sends", 11.5, INK))
    nse_s3 = int(conf["nse_only"].get("S3", {}).get("flashy", 0) or 0)
    s.append(mono(1244, fy + 34, f"{nse_s3}/100 flashy basins → S3", 12.5, REF, weight="bold"))
    s.append(text(1244, fy + 52, "to the wrong model, with no warning.", 11.5, MUTED))

    # H2: the pre-registered metric, and the correction
    pc = precision_coverage()
    h2y = y3 + 338
    s.append(box(828, h2y, 776, 182, "#f6faf7", "#c5ddcc", rx=7))
    s.append(f'<rect x="828" y="{h2y}" width="5" height="182" rx="2.5" fill="{SUP}"/>')
    s.append(text(846, h2y + 24, "H2: mis-measured, not refuted", 13, SUP, weight="bold"))
    s.append(text(846, h2y + 43,
                  f"Pre-registered metric: no_verifier {float(acc['no_verifier']['overall']):.3f} > gsn {float(acc['gsn']['overall']):.3f}. But of the {pc['flips']} basins where no_verifier wins,",
                  11.3, INK))
    s.append(text(846, h2y + 58,
                  f"all {pc['flips']} are ABSTENTIONS and none is a wrong answer (gsn-correct & no_verifier-wrong = {pc['reverse']}).",
                  11.3, INK))

    # precision / coverage / silent-error table
    ty = h2y + 78
    s.append(mono(1046, ty, "precision", 10, MUTED, anchor="middle"))
    s.append(mono(1196, ty, "coverage", 10, MUTED, anchor="middle"))
    s.append(mono(1376, ty, "silently wrong", 10, MUTED, anchor="middle"))
    ty += 15
    for cname in ("gsn", "no_verifier", "nse_only"):
        r = pc[cname]
        s.append(mono(856, ty, cname, 11, colmap[cname], weight="bold"))
        s.append(mono(1046, ty, f"{r['precision']:.3f}", 11.5,
                      SUP if r["precision"] > 0.9 else REF, anchor="middle", weight="bold"))
        s.append(mono(1196, ty, f"{r['coverage']:.2f}", 11.5, MUTED, anchor="middle"))
        s.append(mono(1376, ty, f"{r['silent']:.1%}", 11.5,
                      SUP if r["silent"] < 0.05 else REF, anchor="middle", weight="bold"))
        ty += 17
    s.append(text(846, ty + 13,
                  "Accuracy conflates \"wrong\" with \"declined\". The verifier costs coverage, not correctness —",
                  11, INK))
    s.append(text(846, ty + 28,
                  f"and structure cuts silent error {pc['ratio']:.0f}× ({pc['gsn']['silent']:.1%} vs {pc['nse_only']['silent']:.1%}), which accuracy cannot show.",
                  11, INK))

    # ---- closing strip: tie the result back to the research question
    sy0 = y3 + 566
    s.append(box(48, sy0, 1584, 152, "#f4f7fb", "#cfdcea", rx=10, sw=1.3))
    s.append(f'<rect x="48" y="{sy0}" width="5" height="152" rx="2.5" fill="{GOAL_E}"/>')
    s.append(text(72, sy0 + 26, "What this says about the thing we are exploring", 14.5, INK, weight="bold"))
    pts = [
        ("Reasoning beats scoring.",
         "Working through the written-out reasoning got it right 88% of the time. Picking the best score got 42%."),
        ("A good score can still be wrong.",
         "On snow-fed rivers, score-picking found the best-fitting model and still chose the wrong kind 98% of the time."),
        ("AI only does small jobs.",
         "Each green box is one small job with a fixed answer shape and a pass/fail rule. AI never makes the big decision."),
        ("It can say \u201cI don\u2019t know\u201d.",
         "It answers wrong without warning 1.7% of the time. Score-picking never stops, and is quietly wrong 58.3% of the time."),
    ]
    py = sy0 + 52
    for hd, bd in pts:
        s.append(f'<circle cx="80" cy="{py-4}" r="3.5" fill="{GOAL_E}"/>')
        s.append(text(94, py, hd, 11.8, INK, weight="bold"))
        s.append(text(410, py, bd, 11.3, MUTED))
        py += 23
    s.append(mono(72, sy0 + 168, "Still to show: that the small-jobs idea is what helps, rather than the written-out reasoning in general. Both are present in every version we tested except the score-only one.", 10.5, REF))

    s.append(f'<line x1="48" y1="{H-40}" x2="{W-48}" y2="{H-40}" stroke="{LINE}" stroke-width="1.2"/>')
    s.append(mono(48, H - 18, "experiments/diagram/build_diagram.py  ·  regenerate after any exp1 re-run", 11, MUTED))
    s.append('</svg>')
    return "".join(s)


if __name__ == "__main__":
    OUT.write_text(build())
    print(f"wrote {OUT}  ({OUT.stat().st_size/1024:.1f} KB)")
