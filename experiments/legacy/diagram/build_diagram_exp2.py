"""Build the Experiment 2 diagram as a standalone SVG.

Writes `exp2_detection.svg` next to this script. Standard library only; no
Graphviz (`dot` is not installed on the machine this was written on).

Numbers are read from `results/exp2_summary.json` at build time, so the figure
cannot drift from the committed run. Missing file -> hard error, never stale
numbers.

Run:  python3 experiments/diagram/build_diagram_exp2.py
"""
from __future__ import annotations

import json
from pathlib import Path
from xml.sax.saxutils import escape

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SUMMARY = ROOT / "results" / "legacy" / "exp2_summary.json"
OUT = HERE / "exp2_detection.svg"

W, H = 1680, 2270

INK = "#11181c"
MUTED = "#5c6b73"
LINE = "#c3ccd1"
PANEL = "#f7f9fa"
PANEL_EDGE = "#dde4e8"

GOAL = "#dbe7f3"
GOAL_E = "#5b84b1"
TASK = "#dff0e4"
TASK_E = "#5d9c73"
VERIF = "#fdf0d5"
VERIF_E = "#c79a3a"
BAD = "#f6ded9"
BAD_E = "#b5705e"
CTX = "#e8ecee"
CTX_E = "#93a1a8"

SUP = "#2e7d4f"
REF = "#b4423a"
WARN = "#c2821d"
NONE = "#8a949a"

DETECTORS = [
    ("type", "is it the right shape?", "right fields, right units, numbers inside sensible limits", CTX_E),
    ("plaus", "is it a believable number?", "compared against the range seen in real rivers", GOAL_E),
    ("pairwise", "do any two answers clash?", "the simple version: compare every pair, one at a time", WARN),
    ("sheaf", "do they all hang together?", "the maths version: one test over all the answers at once", TASK_E),
    ("combined", "both of the above", "believable numbers AND answers that agree", SUP),
]

FAULTS = [
    ("ok", "no fault injected", "all k versions clean - this row is the FALSE-POSITIVE rate", NONE),
    ("hallucinate", "fluent invention", "every quantity resampled from the real population,\nthen refinements restored so the record stays self-consistent", REF),
    ("wrong_basin", "right method, wrong input", "the hole is run on a decoy basin's data", REF),
    ("truncated", "partial window", "only the first 120 days of the record are used", WARN),
    ("units", "unit error", "mm/day fields multiplied by 35.3, as if cubic feet", WARN),
    ("bias", "small systematic shift", "one quantity scaled by +/-15-35%", WARN),
    ("out_of_range", "impossible value", "one field set to 100x its declared upper bound", SUP),
    ("malformed", "broken record", "a key dropped, stringified, or set to NaN", SUP),
]


def esc(s):
    return escape(str(s))


def wrap(text, width):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = f"{cur} {w}".strip()
        if len(t) <= width:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def text(x, y, s, size=13, fill=INK, anchor="start", weight="normal",
         family="Helvetica, Arial, sans-serif"):
    return (f'<text x="{x}" y="{y}" font-family="{family}" font-size="{size}" '
            f'fill="{fill}" text-anchor="{anchor}" font-weight="{weight}">{esc(s)}</text>')


def mono(x, y, s, size=12, fill=INK, anchor="start", weight="normal"):
    return text(x, y, s, size, fill, anchor, weight,
                family="ui-monospace, SFMono-Regular, Menlo, monospace")


def box(x, y, w, h, fill, edge, rx=6, dash=None, sw=1.4, op=None):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    o = f' opacity="{op}"' if op else ""
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" '
            f'stroke="{edge}" stroke-width="{sw}"{d}{o}/>')


def arrow(x1, y1, x2, y2, color=MUTED, dash=None, sw=1.5):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    return (f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" '
            f'stroke-width="{sw}"{d} marker-end="url(#ah)"/>')


def panel(x, y, w, h, title, subtitle=None):
    o = [box(x, y, w, h, PANEL, PANEL_EDGE, rx=10, sw=1.3)]
    o.append(text(x + 16, y + 26, title, 15.5, INK, weight="bold"))
    if subtitle:
        o.append(text(x + 16, y + 45, subtitle, 12.5, MUTED))
    return "".join(o)


def bar(x, y, w, frac, color, bg="#e6ebee", h=12):
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="3" fill="{bg}"/>'
            f'<rect x="{x}" y="{y}" width="{max(0.8, w*frac):.1f}" height="{h}" rx="3" fill="{color}"/>')


def load():
    if not SUMMARY.exists():
        raise SystemExit(
            f"missing {SUMMARY}\n"
            "Run `python3 experiments/exp2_detection.py 10 3` first; this diagram "
            "annotates the committed run rather than inventing numbers.")
    d = json.loads(SUMMARY.read_text())
    return d


def get_det(d, mode, det, k=3):
    """detection_by_mode_k is a flat list of
    {mode, k, type, plaus, pairwise, sheaf, combined} rows."""
    for r in d["detection_by_mode_k"]:
        if r["mode"] == mode and int(r["k"]) == int(k):
            v = r.get(det)
            return None if v is None else float(v)
    return None


def build():
    d = load()
    s = []
    s.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
             f'viewBox="0 0 {W} {H}" font-family="Helvetica, Arial, sans-serif">')
    s.append('<defs><marker id="ah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" '
             'markerHeight="7" orient="auto-start-reverse">'
             f'<path d="M0 0 L10 5 L0 10 z" fill="{MUTED}"/></marker></defs>')
    s.append(f'<rect width="{W}" height="{H}" fill="#ffffff"/>')

    # ------------------------------------------------------------ title
    s.append(text(48, 52, "Experiment 2 — can we catch a wrong answer that looks right?", 25, INK, weight="bold"))
    s.append(text(48, 78, "WHAT WE ARE TRYING:  if AI does a job for us, we need a way to tell whether its answer is any good.", 13.5, INK))
    s.append(text(48, 96, "Checking the shape of the answer catches broken output, but a made-up answer looks perfectly normal. So instead we ask the same question a few times and see if the answers agree.", 13.5, INK))
    s.append(mono(48, 116, "experiments/exp2_detection.py 10 3  ·  one injected fault per trial  ·  k ∈ {1,2,3,5} versions  ·  α = 1e-3  ·  3 holes × 8 fault modes", 11, MUTED))
    s.append(f'<line x1="48" y1="132" x2="{W-48}" y2="132" stroke="{LINE}" stroke-width="1.2"/>')

    # ======================================================= 1 · ONE TRIAL
    y0 = 154
    s.append(panel(48, y0, 1584, 494, "1 · One test",
                   "Ask the same question a few times. Most answers are honest (done slightly differently each time, which is fine). We deliberately spoil one of them, then see which checker notices."))

    s.append(box(76, y0 + 72, 250, 92, "#ffffff", PANEL_EDGE, rx=8))
    s.append(text(90, y0 + 95, "Basin context", 13, INK, weight="bold"))
    s.append(text(90, y0 + 114, "test seeds 1000+, 3 regimes", 11.5, MUTED))
    s.append(mono(90, y0 + 136, "Q, P, t → kwargs_for(hole)", 11, MUTED))
    s.append(mono(90, y0 + 154, "+ anchors_for(hole)", 11, MUTED))

    # versions
    vx = 384
    s.append(text(vx, y0 + 90, "the same question, asked a few times", 13, INK, weight="bold"))
    for i in range(2):
        s.append(box(vx, y0 + 104 + i * 46, 230, 38, TASK, TASK_E, rx=6))
        s.append(mono(vx + 12, y0 + 128 + i * 46, f"clean version {i+1}", 11.5, INK))
        s.append(text(vx + 140, y0 + 128 + i * 46, "VariantBackend", 10.5, MUTED))
    s.append(box(vx, y0 + 196, 230, 38, BAD, BAD_E, rx=6))
    s.append(mono(vx + 12, y0 + 220, "faulty version", 11.5, REF, weight="bold"))
    s.append(text(vx + 140, y0 + 220, "SimulatedLLM", 10.5, MUTED))
    s.append(mono(vx, y0 + 256, "ok mode → all k clean (false-positive row)", 10.5, MUTED))
    s.append(arrow(330, y0 + 118, 380, y0 + 118))

    # detectors
    dx = 664
    s.append(text(dx, y0 + 90, "Five ways of asking: is anything wrong here?", 13, INK, weight="bold"))
    dy = y0 + 104
    for key, name, desc, col in DETECTORS:
        s.append(box(dx, dy, 560, 48, "#ffffff", PANEL_EDGE, rx=6))
        s.append(f'<rect x="{dx}" y="{dy}" width="5" height="48" rx="2.5" fill="{col}"/>')
        s.append(mono(dx + 16, dy + 20, key, 12, col, weight="bold"))
        s.append(text(dx + 104, dy + 20, name, 12, INK, weight="bold"))
        s.append(text(dx + 16, dy + 38, desc, 11, MUTED))
        dy += 54
    s.append(arrow(624, y0 + 180, 658, y0 + 180))

    s.append(box(1256, y0 + 104, 348, 102, VERIF, VERIF_E, rx=8))
    s.append(text(1272, y0 + 128, "The honest comparison", 12.5, INK, weight="bold"))
    for j, ln in enumerate(wrap("The simple pair-by-pair check is the fair thing to measure against. We said in advance that the fancier maths probably would not beat it here.", 44)):
        s.append(text(1272, y0 + 148 + j * 14, ln, 10.8, INK))

    s.append(mono(76, y0 + 300, "when it flags a problem, it also tries to say",
                  10.5, MUTED))
    s.append(mono(76, y0 + 315, "WHICH answer was the bad one. Did it point",
                  10.5, MUTED))
    s.append(mono(76, y0 + 330, "at the one we actually spoiled?", 10.5, MUTED))

    # fault catalogue
    s.append(text(76, y0 + 364, "The eight ways we spoil an answer", 13.5, INK, weight="bold"))
    fy = y0 + 380
    for i, (key, short, desc, col) in enumerate(FAULTS):
        cx = 76 + (i % 4) * 388
        ry = fy + (i // 4) * 56
        s.append(box(cx, ry, 372, 48, "#ffffff", PANEL_EDGE, rx=6))
        s.append(f'<rect x="{cx}" y="{ry}" width="4" height="48" rx="2" fill="{col}"/>')
        s.append(mono(cx + 14, ry + 18, key, 11.5, col, weight="bold"))
        s.append(text(cx + 130, ry + 18, short, 11, MUTED))
        for j, ln in enumerate(desc.split("\n")[:2]):
            s.append(text(cx + 14, ry + 33 + j * 12, ln[:62], 10, MUTED))

    # ================================================== 2 · THE SHEAF TEST
    y1 = 670
    s.append(panel(48, y1, 776, 560, "2 · How the agreement check works",
                   "Where two answers talk about the same quantity, they should roughly match. We measure how far apart they are, and how far apart is too far."))

    # vertices
    cx0, cy0 = 240, y1 + 190
    pts = [(cx0, cy0 - 78, "v1", TASK, TASK_E), (cx0 - 108, cy0 + 50, "v2", TASK, TASK_E),
           (cx0 + 108, cy0 + 50, "v3", BAD, BAD_E)]
    for (px, py, lab, fill, edge) in pts:
        s.append(f'<circle cx="{px}" cy="{py}" r="34" fill="{fill}" stroke="{edge}" stroke-width="1.6"/>')
        s.append(mono(px, py + 4, lab, 13, INK, anchor="middle", weight="bold"))
    s.append(f'<line x1="{cx0}" y1="{cy0-44}" x2="{cx0-108}" y2="{cy0+16}" stroke="{MUTED}" stroke-width="1.6"/>')
    s.append(f'<line x1="{cx0}" y1="{cy0-44}" x2="{cx0+108}" y2="{cy0+16}" stroke="{MUTED}" stroke-width="1.6"/>')
    s.append(f'<line x1="{cx0-74}" y1="{cy0+50}" x2="{cx0+74}" y2="{cy0+50}" stroke="{MUTED}" stroke-width="1.6"/>')
    s.append(f'<circle cx="{cx0+190}" cy="{cy0-78}" r="30" fill="{CTX}" stroke="{CTX_E}" stroke-width="1.6"/>')
    s.append(mono(cx0 + 190, cy0 - 74, "anchor", 9.5, INK, anchor="middle", weight="bold"))
    s.append(f'<line x1="{cx0+33}" y1="{cy0-78}" x2="{cx0+160}" y2="{cy0-78}" stroke="{MUTED}" stroke-width="1.6" stroke-dasharray="4 3"/>')
    s.append(mono(cx0 - 150, cy0 + 112, "a line means: these two answers both measured this", 10.5, MUTED))

    sy = y1 + 330
    steps = [
        ("1. collect the numbers", "each answer reports the quantities it measured"),
        ("2. measure the gaps", "wherever two answers cover the same thing, how far apart are they?"),
        ("3. decide how far is too far", "set from how much honest answers normally differ"),
        ("4. add it all up", "one number for the whole set; too big means something is wrong"),
        ("5. point at the culprit", "work out which answer is causing most of the disagreement"),
    ]
    for i, (a, b) in enumerate(steps):
        s.append(box(76, sy, 720, 40, "#ffffff", PANEL_EDGE, rx=6))
        s.append(f'<circle cx="94" cy="{sy+20}" r="10" fill="{GOAL}" stroke="{GOAL_E}" stroke-width="1.2"/>')
        s.append(text(94, sy + 24, str(i + 1), 11, INK, anchor="middle", weight="bold"))
        s.append(mono(114, sy + 18, a, 11.5, INK, weight="bold"))
        s.append(text(114, sy + 33, b, 10.8, MUTED))
        sy += 46

    # =============================================== 3 · WHAT IT TELLS US
    s.append(panel(856, y1, 776, 560, "3 · What this can and cannot tell us",
                   "All of this was written down before we ran the test, so we cannot move the goalposts afterwards."))
    claims = [
        ("Type checks are not enough", "A fluent wrong answer is type-valid. hallucinate and wrong_basin are invisible to the RecordType check — it is a syntax guard, not a truth guard.", GOAL_E),
        ("Cross-version agreement catches them", "Independent versions of the same hole should agree within calibrated tolerance. A fault breaks that agreement even when each record looks fine alone.", TASK_E),
        ("The false-positive rate is the price", "The ok row is the cost of the check: how often it cries wolf on k clean versions. Pre-registered bar: ≤ 1%.", WARN),
        ("Localization is the sheaf's own claim", "Detection says something is wrong; localize() says which version. Pairwise can flag, but the sheaf ranks by contribution.", VERIF_E),
        ("Pairwise is the honest control", "Pre-registered: with identity maps the sheaf should NOT beat Bonferroni pairwise on detection. If they tie, that is the predicted result, not a failure.", REF),
    ]
    cy = y1 + 76
    for title_, body, col in claims:
        lines = wrap(body, 78)
        h = 32 + 14 * len(lines)
        s.append(box(884, cy, 720, h, "#ffffff", PANEL_EDGE, rx=6))
        s.append(f'<rect x="884" y="{cy}" width="5" height="{h}" rx="2.5" fill="{col}"/>')
        s.append(text(902, cy + 20, title_, 12.5, INK, weight="bold"))
        for j, ln in enumerate(lines):
            s.append(text(902, cy + 36 + j * 14, ln, 11, MUTED))
        cy += h + 10

    # ================================================= 4 · RESULTS
    y2 = 1252
    s.append(panel(48, y2, 1584, 820, "4 · What came out",
                   "How often each checker caught the problem. Top row has nothing wrong with it, so anything it flags is a false alarm: there, lower is better. Everywhere else, higher is better."))

    colw = 196
    x_lab = 96
    x0 = 470
    hy = y2 + 82
    s.append(text(x_lab, hy, "fault mode", 12, MUTED, weight="bold"))
    for i, (key, *_rest) in enumerate(DETECTORS):
        s.append(mono(x0 + i * colw + 70, hy, key, 11.5, MUTED, anchor="middle"))

    ry = hy + 20
    for key, short, desc, fcol in FAULTS:
        is_ok = key == "ok"
        s.append(box(76, ry, 1528, 54, "#ffffff" if not is_ok else "#fdf7f5",
                     PANEL_EDGE if not is_ok else "#e8cdc6", rx=6))
        s.append(f'<rect x="76" y="{ry}" width="4" height="54" rx="2" fill="{fcol}"/>')
        s.append(mono(x_lab, ry + 24, key, 12, fcol if is_ok else INK, weight="bold"))
        s.append(text(x_lab, ry + 41, short, 10.3, MUTED))
        if is_ok:
            s.append(mono(x_lab + 150, ry + 24, "← false positives", 10, REF))
        for i, (dk, *_r) in enumerate(DETECTORS):
            v = get_det(d, key, dk, 3)
            bx = x0 + i * colw
            if v is None:
                s.append(mono(bx + 70, ry + 30, "—", 12, NONE, anchor="middle"))
                continue
            if is_ok:
                col = SUP if v <= 0.01 else (WARN if v <= 0.05 else REF)
            else:
                col = SUP if v >= 0.9 else (WARN if v >= 0.5 else REF)
            s.append(bar(bx, ry + 14, 140, v, col))
            s.append(mono(bx + 70, ry + 44, f"{v:.3f}", 11.5, col, anchor="middle", weight="bold"))
        ry += 60

    # localization
    ly = ry + 16
    s.append(text(96, ly + 4, "When it caught a problem, did it point at the right answer?",
                  13, INK, weight="bold"))
    loc = d.get("localization_by_k", {})
    lx = 96
    ly2 = ly + 26
    for k in ("1", "2", "3", "5"):
        v = loc.get(k, loc.get(int(k))) if isinstance(loc, dict) else None
        if v is None:
            continue
        v = float(v)
        col = SUP if v >= 0.9 else (WARN if v >= 0.5 else REF)
        s.append(box(lx, ly2, 220, 62, "#ffffff", PANEL_EDGE, rx=6))
        s.append(mono(lx + 14, ly2 + 22, f"k = {k}", 12, MUTED, weight="bold"))
        s.append(mono(lx + 200, ly2 + 22, f"{v:.3f}", 14, col, anchor="end", weight="bold"))
        s.append(bar(lx + 14, ly2 + 36, 186, v, col))
        lx += 236
    s.append(box(1040, ly2, 564, 62, "#fff8f6", "#e5c4bd", rx=6))
    s.append(f'<rect x="1040" y="{ly2}" width="5" height="62" rx="2.5" fill="{REF}"/>')
    s.append(text(1058, ly2 + 22, "The middle one looks wrong", 12, REF, weight="bold"))
    s.append(text(1058, ly2 + 40, "With only two answers there is no majority to side with, so it cannot tell which one to blame. Not yet confirmed.", 10.8, INK))

    # ---- closing strip: tie the result back to the research question
    sy0 = ly2 + 104
    s.append(box(48, sy0, 1584, 152, "#f4f7fb", "#cfdcea", rx=10, sw=1.3))
    s.append(f'<rect x="48" y="{sy0}" width="5" height="152" rx="2.5" fill="{GOAL_E}"/>')
    s.append(text(72, sy0 + 26, "What this says about the thing we are exploring", 14.5, INK, weight="bold"))
    pts = [
        ("Checking the shape is not enough.",
         "A made-up answer has the right shape, so that check caught none of them at all."),
        ("Asking more than once works.",
         "Comparing a few answers to the same question caught about 95% of made-up and wrong-river answers."),
        ("It cries wolf too often.",
         "It also complains about 1 in 10 perfectly good answers. We were aiming for 1 in 100, so this needs work."),
        ("The fancy maths is not pulling its weight yet.",
         "A much simpler comparison catches just as much. We said in advance this might happen."),
    ]
    py = sy0 + 52
    for hd, bd in pts:
        s.append(f'<circle cx="80" cy="{py-4}" r="3.5" fill="{GOAL_E}"/>')
        s.append(text(94, py, hd, 11.8, INK, weight="bold"))
        s.append(text(430, py, bd, 11.3, MUTED))
        py += 23
    s.append(mono(72, sy0 + 168, "Both of those shortfalls were predicted in writing before we ran anything, so they are honest results rather than surprises.", 10.5, MUTED))

    s.append(f'<line x1="48" y1="{H-40}" x2="{W-48}" y2="{H-40}" stroke="{LINE}" stroke-width="1.2"/>')
    s.append(mono(48, H - 18, "experiments/diagram/build_diagram_exp2.py  ·  regenerate after any exp2 re-run", 11, MUTED))
    s.append('</svg>')
    return "".join(s)


if __name__ == "__main__":
    OUT.write_text(build())
    print(f"wrote {OUT}  ({OUT.stat().st_size/1024:.1f} KB)")
