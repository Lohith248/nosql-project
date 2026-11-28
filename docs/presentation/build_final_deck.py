"""Builds the Phase 2 video deck and its rehearsal script from one source.

    python docs/presentation/excalidraw/make_diagrams.py   # diagrams and charts (Excalidraw, 2x PNG)
    python docs/presentation/build_final_deck.py           # this deck + SPEAKER_SCRIPT.md

Writes docs/presentation/LogETL_Final_Deck.pptx (26 slides, speaker notes on every slide) and
docs/presentation/SPEAKER_SCRIPT.md (the same notes, slide by slide, with the recording checklist and the time per
person), so the script can never drift from the deck. Every number is copied from results/RESULTS.md
(report_numbers.tex). Engine logos are in docs/presentation/logos/ (Apache Pig and Hive project sites, Wikimedia
Commons). Script text: paragraphs are separated by blank lines; [square brackets] are actions, not spoken.
"""
from __future__ import annotations

import re
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DIA, LOGO, FIG = HERE / "excalidraw", HERE / "logos", ROOT / "docs/report/figures"
OUT = HERE / "LogETL_Final_Deck.pptx"
SCRIPT_OUT = HERE / "SPEAKER_SCRIPT.md"

BG, INK, MUTED, LINES = "FBFBF9", "1F2933", "5F6B76", "C9D1D9"
CODE_INK = "4A5560"
COL = {"pig": "B03A7A", "mr": "2B6CB0", "hive": "B4741A", "mongo": "2F7D4F", "pg": "6A4C93",
       "shared": "3D5A80", "bad": "B33A3A"}
TINT = {"pig": "F7EBF2", "mr": "EAF0F7", "hive": "F7F1E8", "mongo": "EAF2ED", "pg": "F0EDF4", "shared": "ECEFF3",
        "bad": "F7EBEB"}
CODE_BG = "F1F2EF"
SANS, SEMI, MONO = "Segoe UI", "Segoe UI Semibold", "Consolas"
REPO = "https://github.com/aithal007/Nosql_project"
LOGOS = {"pig": "pig.png", "mr": "hadoop.png", "hive": "hive.png", "mongo": "mongodb_leaf.png", "pg": "postgresql.png"}
NAME = {"pig": "Pig", "mr": "MapReduce", "hive": "Hive", "mongo": "MongoDB"}

OWNER = {"pig": "Parikshith Aithal K V", "mr": "Lakshya Jain", "hive": "Lohith Pasumarthi", "mongo": "Abbareddy Sahasra"}
SPEAKER = {"S1": ("pig", f"S1, Pig owner ({OWNER['pig']})"),
           "S2": ("mr", f"S2, MapReduce owner ({OWNER['mr']})"),
           "S3": ("hive", f"S3, Hive owner ({OWNER['hive']})"),
           "S4": ("mongo", f"S4, MongoDB owner ({OWNER['mongo']})"),
           "all": ("shared", "all four members"),
           "group": ("shared", "group: each pipeline owner speaks for their own engine")}
PERSON = {"S1": "Parikshith", "S2": "Lakshya", "S3": "Lohith", "S4": "Sahasra"}
PEOPLE = ["Parikshith", "Lakshya", "Lohith", "Sahasra"]
TEAM = [("BT2024249", "Parikshith Aithal K V", "pig"), ("BT2024044", "Lakshya Jain", "mr"),
        ("BT2024248", "Lohith Pasumarthi", "hive"), ("BT2024222", "Abbareddy Sahasra", "mongo")]
PSQL = 'psql "host=127.0.0.1 dbname=logetl user=logetl password=logetl" -c'

W, H = Inches(13.333), Inches(7.5)
LX, CW = 0.6, 12.13           # content left edge and width (inches)
TOP, BOTTOM = 1.45, 6.9       # content area
SAFE = 9.85                   # content width beside the camera corner (x >= 10.5 in, y >= 5.4 in stays empty)


def rgb(h):
    return RGBColor.from_string(h)


def strip_style(shape):
    st = shape._element.find(qn("p:style"))
    if st is not None:
        shape._element.remove(st)


def rect(slide, x, y, w, h, fill=None, line=None, rounded=False, lw=1.0, shape=None):
    shp = slide.shapes.add_shape(shape or (MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE),
                                 Inches(x), Inches(y), Inches(w), Inches(h))
    strip_style(shp)
    if rounded:
        shp.adjustments[0] = 0.08
    if fill:
        shp.fill.solid()
        shp.fill.fore_color.rgb = rgb(fill)
    else:
        shp.fill.background()
    if line:
        shp.line.color.rgb = rgb(line)
        shp.line.width = Pt(lw)
    else:
        shp.line.fill.background()
    return shp


def hline(slide, x, y, w, color=LINES, lw=1.0):
    ln = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x), Inches(y), Inches(x + w), Inches(y))
    strip_style(ln)
    ln.line.color.rgb = rgb(color)
    ln.line.width = Pt(lw)


def text(slide, x, y, w, h, paras, size=24, color=INK, font=SANS, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP,
         spacing=1.05, space_after=6):
    """paras: list of paragraphs; a paragraph is a string or a list of (text, {color, font, size, bold}) runs."""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    for m in ("margin_left", "margin_right", "margin_top", "margin_bottom"):
        setattr(tf, m, 0)
    for i, para in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = spacing
        p.space_after = Pt(space_after)
        runs = [(para, {})] if isinstance(para, str) else para
        for t, st in runs:
            r = p.add_run()
            r.text = t
            r.font.name = st.get("font", font)
            r.font.size = Pt(st.get("size", size))
            r.font.bold = st.get("bold", False)
            r.font.color.rgb = rgb(st.get("color", color))
    return tb


def code(slide, x, y, w, lines, accent, path=None, size=16):
    """Code panel: key tokens in [[...]] are bold in the engine colour, the rest muted. Returns the bottom edge."""
    lh = size / 72 * 1.2
    if path:
        text(slide, x, y, w, 0.32, [path], size=16, color=MUTED, font=MONO)
        y += 0.38
    h = len(lines) * lh + 0.32
    rect(slide, x, y, w, h, fill=CODE_BG, rounded=True)
    rect(slide, x, y + 0.12, 0.07, h - 0.24, fill=accent)
    paras = []
    for ln in lines:
        runs = []
        for part in re.split(r"(\[\[.*?\]\])", ln):
            if part.startswith("[["):
                runs.append((part[2:-2], {"color": accent, "bold": True}))
            elif part:
                runs.append((part, {"color": CODE_INK}))
        paras.append(runs or [(" ", {})])
    text(slide, x + 0.3, y + 0.16, w - 0.45, h - 0.3, paras, size=size, font=MONO, spacing=1.0, space_after=0)
    return y + h


def image(slide, path, x, y, w, h, align="center", valign="middle"):
    iw, ih = Image.open(path).size
    s = min(w / iw, h / ih)
    pw, ph = iw * s, ih * s
    px = {"center": x + (w - pw) / 2, "left": x, "right": x + w - pw}[align]
    py = {"middle": y + (h - ph) / 2, "top": y, "bottom": y + h - ph}[valign]
    slide.shapes.add_picture(str(path), Inches(px), Inches(py), Inches(pw), Inches(ph))
    return px, py, pw, ph


def logo(slide, key, x, y, w, h, align="center"):
    return image(slide, LOGO / LOGOS[key], x, y, w, h, align=align)


def takeaway(slide, runs, y=6.3, size=26):
    text(slide, LX, y, CW, 0.6, [runs] if isinstance(runs, list) else [[(runs, {})]], size=size)


def paragraphs(script):
    """Blank lines separate paragraphs; line breaks inside a paragraph are just wrapping."""
    return [" ".join(p.split()) for p in re.split(r"\n\s*\n", script.strip()) if p.strip()]


class Deck:
    def __init__(self):
        self.prs = Presentation()
        self.prs.slide_width, self.prs.slide_height = W, H
        self.n = 0
        self.seconds = 0
        self.log = []

    def slide(self, title, who, seconds, script, engine=None, number=True, parts=None, label=None):
        """parts: seconds per person for slides with more than one speaker (they must add up to seconds)."""
        self.n += 1
        s = self.prs.slides.add_slide(self.prs.slide_layouts[6])
        s.background.fill.solid()
        s.background.fill.fore_color.rgb = rgb(BG)
        key, default_label = SPEAKER[who]
        parts = parts or {PERSON[who]: seconds}
        assert sum(parts.values()) == seconds, (self.n, parts, seconds)
        label = label or (default_label if len(parts) == 1 else
                          ", ".join(f"{p} {t} s" for p, t in parts.items()))
        if title:
            rect(s, LX, 0.45, 0.42, 0.07, fill=COL[engine or key])
            text(s, LX, 0.6, CW - 2.2, 0.75, [title], size=36, font=SEMI, color=COL[engine] if engine else INK,
                 spacing=1.0)
        if engine:
            logo(s, engine, LX + CW - 2.4, 0.3, 2.4, 0.95, align="right")
        if number:
            text(s, LX, 7.0, 1, 0.3, [str(self.n)], size=14, color=MUTED)
        paras = paragraphs(script)
        s.notes_slide.notes_text_frame.text = "\n".join([f"Speaker: {label}", f"Target: {seconds} s", ""] + paras)
        self.seconds += seconds
        self.log.append({"n": self.n, "title": title or "LogETL (title slide)", "label": label,
                         "seconds": seconds, "parts": parts, "paras": paras})
        return s


def engine_slide(d, key, who, seconds, script, dia, path, lines, line_take):
    """Shared layout of slides 9, 12, 16, 17: logo in the title row, diagram large, up to 4 code lines, takeaway."""
    s = d.slide(NAME[key], who, seconds, script, engine=key)
    image(s, DIA / dia, LX, TOP, CW, 2.95)
    code(s, LX, 4.45, SAFE, lines, COL[key], path=path)
    takeaway(s, line_take, y=6.4)
    return s


def mmss(sec):
    return f"{sec // 60}:{sec % 60:02d}"


CHECKLIST = """\
## Before we hit record

- [ ] On Lohith's laptop, in Ubuntu, in the project folder: `bash setup/start_services.sh all`, then
      `source setup/env.sh`, then `./logetl.sh status`: all four engines READY.
- [ ] Web UI started (`bash ui/run_ui.sh`) and two browser tabs open on <http://localhost:8501>, zoomed to 125 %:
      tab A on the Run page, tab B for the Compare and Results pages.
- [ ] A terminal with font size 16 pt or more, with both psql commands for the demo typed in (run ID filled in once
      the live run starts), so only Enter is pressed on camera.
- [ ] Charger plugged in, other apps closed, notifications off.
- [ ] All four cameras on, each with the person's name visible, for the whole recording.
- [ ] Lohith shares the screen and does every click. When someone else speaks, they say what to show and Lohith
      clicks.
- [ ] The deck is in slide show mode with the webcam in the bottom-right corner (that corner is empty on every slide).
"""


def write_script(d):
    out = ["# LogETL Phase 2 video: speaker script", "",
           "Generated by `docs/presentation/build_final_deck.py` from the speaker notes in `LogETL_Final_Deck.pptx`. "
           "Do not edit by hand: change the notes in the builder and run it again.", "",
           f"Total: {d.n} slides, {mmss(d.seconds)} ({d.seconds} s). [Square brackets] are actions, not spoken.", "",
           CHECKLIST, "## Slide by slide", ""]
    for e in d.log:
        out += [f"### {e['n']} · {e['title']}", "", f"**Speaker:** {e['label']}  ·  **Target:** {e['seconds']} s", ""]
        for p in e["paras"]:
            if p.startswith("psql "):
                out += ["```bash", p, "```", ""]
            else:
                out += [p, ""]
    out += ["## Per person", "", "| person | slides | time |", "|---|---|---|"]
    for person in PEOPLE:
        slides = [str(e["n"]) for e in d.log if person in e["parts"]]
        total = sum(e["parts"].get(person, 0) for e in d.log)
        out.append(f"| {person} | {', '.join(slides)} | {mmss(total)} ({total} s) |")
    SCRIPT_OUT.write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")


def build():
    d = Deck()

    # 1 ------------------------------------------------------------------ title
    s = d.slide(None, "all", 20, """
[Recording: all four cameras on, each with a name visible, for the whole video. Lohith shares the screen.]

Parikshith: "Hi, we're Groups 4 and 29. I'm Parikshith, and I built the Pig pipeline."

Lakshya: "I'm Lakshya. I built MapReduce."

Lohith: "I'm Lohith. I built Hive."

Sahasra: "And I'm Sahasra. I built MongoDB."

Parikshith: "Our project is LogETL. One tool runs the same ETL and the same three queries on any of these four
engines."
""", number=False, parts={"Parikshith": 8, "Lakshya": 4, "Lohith": 4, "Sahasra": 4})
    rect(s, 0, 0, 0.28, 7.5, fill=COL["shared"])
    for i, k in enumerate(["pig", "mr", "hive", "mongo"]):
        rect(s, 0, i * 1.875, 0.28, 1.875, fill=COL[k])
    text(s, LX + 0.2, 0.75, 7.5, 1.3, ["LogETL"], size=80, font=SEMI, color=COL["shared"])
    text(s, LX + 0.2, 2.15, 8.2, 1.1, ["Multi-pipeline ETL and reporting", "for web server logs"], size=30,
         spacing=1.0, space_after=0)
    text(s, LX + 0.2, 3.4, 8.2, 0.5, ["DAS 839 NoSQL Systems  ·  Phase 2  ·  Groups 4 and 29"], size=22,
         color=MUTED)
    for i, (roll, name, k) in enumerate(TEAM):
        y = 4.35 + i * 0.68
        rect(s, LX + 0.2, y + 0.1, 0.09, 0.42, fill=COL[k])
        text(s, LX + 0.5, y, 4.2, 0.6, [name], size=24, font=SEMI)
        text(s, LX + 4.6, y + 0.03, 1.9, 0.6, [roll], size=22, color=MUTED)
        text(s, LX + 6.5, y, 1.8, 0.6, [NAME[k]], size=24, font=SEMI, color=COL[k])
    # engine logos, right
    rect(s, 9.15, 0.75, 3.6, 4.45, fill="FFFFFF", line=LINES, rounded=True)
    logo(s, "pig", 9.4, 0.95, 1.5, 1.45)
    logo(s, "hive", 11.0, 0.95, 1.5, 1.45)
    logo(s, "mr", 9.4, 2.6, 3.1, 0.7)
    logo(s, "mongo", 9.4, 3.45, 3.1, 0.95)
    text(s, 9.15, 4.5, 3.6, 0.5, ["+ PostgreSQL for results"], size=22, color=COL["pg"], align=PP_ALIGN.CENTER)

    # 2 ------------------------------------------------------------------ task
    s = d.slide("The task", "S1", 40, """
The project asks for one tool that can run on four different engines. [click] We read two raw log files from
NASA's web server. For each run, the user picks one engine and a batch size. The engine cleans every line and
answers three questions. How much traffic came in each day. Which 20 pages were requested most. And how many errors
happened in each hour. The answers and the details of the run go into PostgreSQL, and a report reads them back.

Everything else stays fixed between runs. Only the engine changes, and that's what makes the comparison fair.
""")
    cards = [("shared", "2", "log files", "July and August 1995"),
             ("pig", "1", "engine", "per run, any of the four"),
             ("hive", "3", "queries", "traffic, top 20, errors"),
             ("pg", "1", "database", "PostgreSQL, then the report")]
    cw4 = (CW - 3 * 0.35) / 4
    for i, (k, num, lab, sub) in enumerate(cards):
        x = LX + i * (cw4 + 0.35)
        rect(s, x, 1.75, cw4, 3.55, fill=TINT[k], line=COL[k], rounded=True, lw=2)
        text(s, x + 0.3, 1.95, cw4 - 0.5, 1.4, [num], size=88, font=SEMI, color=COL[k], spacing=0.9)
        text(s, x + 0.3, 3.35, cw4 - 0.5, 0.6, [lab], size=26, font=SEMI)
        text(s, x + 0.3, 4.05, cw4 - 0.5, 1.2, [sub], size=22, color=MUTED)
        if i < 3:
            text(s, x + cw4 + 0.02, 3.1, 0.35, 0.6, ["→"], size=30, color=MUTED, align=PP_ALIGN.CENTER)
    takeaway(s, [("Only the engine changes between runs.", {"font": SEMI})], y=5.85, size=28)

    # 3 ------------------------------------------------------------------ data
    s = d.slide("The data", "S1", 30, """
Our data is two months of requests to NASA's Kennedy Space Center web server, July and August 1995. That's
3,461,613 lines. We profiled every line before writing a parser. On the right are the odd ones, like a dash where
the byte count should be.

[point at the red box] Out of all those lines, exactly one breaks the format. It's the last line of July, alyssa.p,
cut off after eight characters. We count it and keep it.
""")
    text(s, LX, 1.65, 6.0, 1.2, ["3,461,613"], size=72, font=SEMI, color=COL["shared"])
    text(s, LX, 2.9, 6.0, 0.5, ["log lines, July and August 1995"], size=24, color=MUTED)
    for i, (f, n) in enumerate([("Jul95.gz", "1,891,715"), ("Aug95.gz", "1,569,898")]):
        y = 3.75 + i * 0.62
        text(s, LX, y, 2.6, 0.5, [f], size=22, font=MONO)
        text(s, LX + 2.6, y, 2.4, 0.5, [n], size=24, align=PP_ALIGN.RIGHT)
        hline(s, LX, y + 0.55, 5.0)
    text(s, 7.0, 1.75, 5.7, 0.5, ["irregular lines"], size=24, color=MUTED)
    cases = [("33,904", "bytes field is a dash"), ("1,235", "protocol glued to a header"),
             ("279", "protocol token HTTP/V1.0"), ("32", "a quote inside the request"),
             ("7", "a 0x01 byte in the line")]
    for i, (n, t) in enumerate(cases):
        y = 2.35 + i * 0.6
        text(s, 7.0, y, 1.35, 0.5, [n], size=24, font=SEMI, align=PP_ALIGN.RIGHT)
        text(s, 8.6, y, 4.2, 0.5, [t], size=24)
    rect(s, LX, 5.55, SAFE, 0.9, fill=TINT["bad"], line=COL["bad"], rounded=True, lw=1.5)
    text(s, LX + 0.35, 5.72, SAFE - 0.6, 0.7, [[("1 line cannot be parsed:  ", {"font": SEMI, "color": COL["bad"]}),
                                               ("alyssa.p", {"font": MONO, "color": COL["bad"]}),
                                               ("   kept, never dropped", {"color": INK})]], size=24)

    # 4 ------------------------------------------------------------------ architecture
    s = d.slide("Architecture", "S1", 65, """
This is the whole system. On the left, in the dashed box, is our Python tool. [click] The batcher reads the two log
files and cuts them into batches of N lines. It never looks inside a line.

The adapter in the middle hands each raw batch to the engine you picked, on the right. For Pig, MapReduce and Hive
that's a file in HDFS. For MongoDB it's an insert into a collection. All the parsing, grouping and counting happen
inside the engine. The project requires that, and we kept to it.

When the engine finishes, the result rows come back. The loader checks them and writes the results to PostgreSQL in
one transaction. The report only ever reads PostgreSQL.

Every adapter has the same four methods. So switching engines changes this one box and nothing else. That's why we
can compare the engines fairly.
""")
    image(s, DIA / "D01_architecture.png", LX, TOP, CW, BOTTOM - TOP)

    # 5 ------------------------------------------------------------------ one run
    s = d.slide("One run, start to finish", "S1", 35, """
The clock covers only the real work. Preparing the services happens before it starts. [click] The clock starts at
t0, when we read the first input line. Then each batch goes into the engine, gets parsed there, and its counts land
in etl_batch. After the last batch, the engine runs the three queries over all batches. We validate the rows and
commit once. That commit is t1. The runtime is t1 minus t0, the same rule for every engine.
""")
    image(s, DIA / "D02_one_run.png", LX, TOP, CW, 5.2, align="left")

    # 6 ------------------------------------------------------------------ start the live run
    s = d.slide("Starting a live run", "S1", 20, """
[Lohith: switch to browser tab A, the Run page. Move the pointer slowly over all four engine options.]

Parikshith: "We'll start a real run now, so it finishes while we talk. The tool offers four engines, and each run
uses one. Lohith, please pick Hive, batch size one million, and press Run."

[Lohith: pick Hive and 1,000,000, press Run. Note the run ID if the page shows it; the green
banner at the end shows it too. Do not touch or reload tab A again. Switch back to the slides.]

Parikshith: "It takes about seven to eight minutes. We'll come back to it on slide 24."

[Fallback, not spoken: if Hive is not READY, run MongoDB at 1,000,000 instead (about 4 minutes), say so, and let it
finish.]
""", label="S1 (Parikshith Aithal K V) speaks, Lohith clicks")
    steps = [("Run page", INK), ("Hive", COL["hive"]), ("1,000,000", INK), ("Run", COL["mongo"])]
    for i, (t, c) in enumerate(steps):
        y = 1.8 + i * 0.95
        rect(s, LX, y + 0.05, 0.6, 0.6, fill=COL["shared"], shape=MSO_SHAPE.OVAL)
        text(s, LX, y + 0.1, 0.6, 0.5, [str(i + 1)], size=22, font=SEMI, color="FFFFFF", align=PP_ALIGN.CENTER)
        text(s, LX + 0.85, y, 4.2, 0.7, [t], size=30, font=SEMI, color=c)
    text(s, LX, 5.75, 4.9, 1.0, ["about 7 to 8 min,", "back to it on slide 24"], size=24, color=MUTED,
         space_after=0)

    # 7 ------------------------------------------------------------------ four engines
    s = d.slide("Four engines, one interface", "group", 40, """
Parikshith: "Pig is a dataflow script. Pig compiles it to MapReduce jobs, and each parsed batch is a file in HDFS."

Lakshya: "MapReduce is Java we wrote ourselves. Map, combine and reduce, with one YARN job per step."

Lohith: "Hive is the same logic written in SQL. Each batch becomes a partition, parsed into ORC tables."

Sahasra: "MongoDB parses the raw lines with aggregation stages, inside a server that's already running. All four
plug into the tool through the same four methods."
""", parts={"Parikshith": 10, "Lakshya": 10, "Lohith": 10, "Sahasra": 10})
    bodies = {"pig": ["dataflow script", "compiled to MapReduce"], "mr": ["our own Java", "map, combine, reduce"],
              "hive": ["SQL", "compiled to MapReduce"], "mongo": ["aggregation stages", "in one server"]}
    cw4 = (CW - 3 * 0.3) / 4
    for i, k in enumerate(["pig", "mr", "hive", "mongo"]):
        x = LX + i * (cw4 + 0.3)
        rect(s, x, 1.65, cw4, 3.55, fill=TINT[k], line=COL[k], rounded=True, lw=2)
        logo(s, k, x + 0.25, 1.85, cw4 - 0.5, 1.15)
        text(s, x + 0.25, 3.15, cw4 - 0.4, 0.6, [NAME[k]], size=30, font=SEMI, color=COL[k])
        text(s, x + 0.25, 3.85, cw4 - 0.4, 1.5, bodies[k], size=22, space_after=2)
    text(s, LX, 5.45, SAFE, 0.45, ["the same 4 methods in every adapter"], size=22, color=MUTED)
    text(s, LX, 5.95, SAFE, 0.5, ["check_ready · prepare · process_batch · run_query"], size=24, font=MONO,
         color=COL["shared"])

    # 8 ------------------------------------------------------------------ Q2 in four languages
    s = d.slide("Q2 in four languages", "group", 40, """
Parikshith: "Query 2 is the top 20 pages with their distinct hosts. In Pig we group by path, count the hosts with a
nested DISTINCT, then order and limit."

Lakshya: "MapReduce needs two jobs. One counts distinct hosts with a secondary sort. The other keeps the top 20 in a
single reducer."

Lohith: "Hive does it in one query, with COUNT DISTINCT and LIMIT 20."

Sahasra: "MongoDB groups twice, first by path and host, then by path. All four return the same 20 rows."
""", parts={"Parikshith": 10, "Lakshya": 10, "Lohith": 10, "Sahasra": 10})
    cw2 = (CW - 0.35) / 2
    panels = [
        ("pig", [
            "by_path = [[GROUP]] with_path BY resource_path;",
            "per_path = FOREACH by_path {",
            "  hosts = [[DISTINCT]] with_path.host; ... };",
            "ranked = [[ORDER]] per_path BY",
            "  request_count DESC, resource_path ASC;",
            "top20 = [[LIMIT]] ranked 20;"]),
        ("mr", [
            "// Q2a: key = path TAB host",
            "[[setPartitionerClass]](GroupPartitioner.class);",
            "[[setGroupingComparatorClass]](",
            "    GroupComparator.class);",
            "// Q2b: one reducer keeps the top 20",
            "[[setNumReduceTasks(1)]];"]),
        ("hive", [
            "SELECT resource_path, COUNT(*), ...,",
            "       [[COUNT(DISTINCT host)]]",
            "FROM parsed_logs WHERE ...",
            "[[GROUP BY]] resource_path",
            "[[ORDER BY]] request_count DESC, ...",
            "[[LIMIT 20]];"]),
        ("mongo", [
            '{[[$group]]:{_id:{p:"$resource_path",',
            '        h:"$host"}, ...}},',
            '{[[$group]]:{_id:"$_id.p", ...,',
            '  distinct_host_count:{$sum:1}}},',
            '{[[$sort]]:{request_count:-1,_id:1}},',
            '{[[$limit]]:20}']),
    ]
    boxes = [(LX, 5.95), (LX + 6.15, 5.98), (LX, 4.95), (LX + 5.15, 4.7)]
    for i, (k, lines) in enumerate(panels):
        x, cw2 = boxes[i]
        y = 1.5 + (i // 2) * 2.72
        lx, ly, lw, lh = logo(s, k, x, y, 1.2, 0.45, align="left")
        text(s, lx + lw + 0.15, y, 3, 0.45, [NAME[k]], size=22, font=SEMI, color=COL[k])
        code(s, x, y + 0.52, cw2, lines, COL[k], size=16)

    # 9 ------------------------------------------------------------------ Pig
    engine_slide(d, "pig", "S1", 55, """
Pig treats each line as one string. [click] REGEX_EXTRACT_ALL runs our full grammar once. It returns every
captured field, or a NULL tuple when the line doesn't match. SPLIT sends the NULL ones to their own malformed
folder, so nothing disappears. That's where alyssa.p ends up. FLATTEN turns the fields into our nine columns, and
Pig compiles all of it into MapReduce jobs on YARN.

Pig needed the least code of the four, 74 lines. At one million lines per batch, a full run took 306.1 seconds on
average, and each extra batch adds 24.5.

Lakshya will show how one grammar keeps all four engines in agreement.
""", "D05_pig_etl.png", "pipelines/pig/etl_batch.pig (abridged)", [
        "matched = FOREACH raw GENERATE line, [[REGEX_EXTRACT_ALL]](line, '...') AS f;",
        "[[SPLIT]] matched INTO valid IF f IS NOT NULL, malformed IF f IS NULL;",
        "bad = FOREACH malformed GENERATE line;",
        r"[[STORE]] bad INTO '$OUTPUT/malformed' USING PigStorage('\t');"],
        [("Each extra batch adds ", {}), ("24.5 s", {"font": SEMI, "color": COL["pig"]}),
         (" on Pig", {})])

    # 10 ----------------------------------------------------------------- grammar
    s = d.slide("One grammar", "S2", 55, """
Thanks, Parikshith. Four engines have to agree on what a line means, so we wrote the grammar once. A line is valid
only if the whole line matches the first regex. The first line of July, at the top, splits into host, timestamp,
request, status and bytes. From those we derive our nine fields. [click] The red box is alyssa.p. It doesn't
match, so it's counted as malformed.

The second regex splits the request into method, path and protocol, when they're there. Both regexes live in
spec.py, and we paste them word for word into Pig, Java, HiveQL and MongoDB. If one character differs in any copy,
a test fails. The (?s) at the start and the backslash z at the end make Java and MongoDB treat line breaks the
same way.
""")
    image(s, DIA / "D03_parsing.png", LX, TOP, CW, 2.9)
    code(s, LX, 4.42, SAFE, [
        "LINE_REGEX = (",
        r" r'[[(?s)]]^(\S+) \S+ \S+ \[(\d{2})/'",
        r" r'(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)/'",
        r" r'(\d{4}):(\d{2}):(\d{2}:\d{2}) [+-]\d{4}\] " + '"(.*)"' + r" (\d{3})(?: (\d+|-))?[[\z]]')",
        "REQUEST_REGEX = (",
        r" r'[[(?s)]]^\s*(?:(\S+)(?:\s+(\S+))?(?:.*?\s(HTTP/\d+\.\d+))?)?.*[[\z]]')"],
        COL["shared"], path="logetl/spec.py, copied into all four engines and checked by a test")

    # 11 ----------------------------------------------------------------- batching
    s = d.slide("Batching", "S2", 50, """
Batching is part of the task, so we measured what it costs. The batcher reads July, then August, and starts a new
batch every N lines. At one million we get four batches. The last one has 461,613 lines, and it still counts. The
average comes out at 865,403.25.

[click] Look at the red line. Batch 2 starts in July and ends in August. The batcher only counts lines, so the IDs
just keep going.

Results are cumulative. Two top 20 lists can't be added, and neither can two counts of distinct hosts. So a result
with batch ID b covers batches 1 to b. Every engine receives exactly these batches.
""")
    image(s, DIA / "D04_batching.png", LX, TOP, CW, BOTTOM - TOP)

    # 12 ----------------------------------------------------------------- MapReduce
    engine_slide(d, "mr", "S2", 55, """
My pipeline is MapReduce, written by hand in Java. Parsing is a map-only job, one per batch, because sorting lines
into valid and malformed needs no shuffle. The hard part is counting distinct hosts without holding a set in
memory.

[click] Look at the dashed box. The map key is the path, a tab, then the host. Hadoop sorts by the whole key, but
we group by the path only. So one reduce call sees all of a path's records, with the hosts already in order. Each
time the host changes, that's one more distinct host. A second job keeps the top 20 in one reducer.

It took 597 lines of Java, the most of the four. It's also the fastest of the three Hadoop engines.
""", "D06_mapreduce_jobs.png", "TopResourcesJob.java (abridged)", [
        r'key.set(path + "\t" + c[1 + LogRecordParser.HOST]);',
        "job.[[setPartitionerClass]](CompositeKey.GroupPartitioner.class);",
        "job.[[setGroupingComparatorClass]](CompositeKey.GroupComparator.class);",
        "if (![[host.equals(prevHost)]]) { distinct++; prevHost = host; }"],
        [("597 lines of Java", {"font": SEMI, "color": COL["mr"]}), (", the most code of the four", {})])

    # 13 ----------------------------------------------------------------- cost per batch
    s = d.slide("Why small batches hurt Hadoop", "S2", 45, """
On Hadoop, every batch is a brand-new job. A JVM starts, YARN hands out containers, the work runs, and the output
goes to HDFS. [click] Then the next batch does all of that again.

MongoDB is already running, so a batch is one insert and one aggregation.

We measured the difference by fitting runtime against the number of batches. Each extra batch adds 19.5 seconds on
MapReduce, 24.5 on Pig and 38.6 on Hive. On MongoDB, 0.9. The drawing isn't to scale, but those numbers are.

Lohith will show where the results land, and how we know they're right.
""")
    image(s, DIA / "D11_cost_per_batch.png", LX, TOP - 0.05, CW, 4.2)
    for x, num, c, lab in [(LX, "19.5 to 38.6 s", INK, "per extra batch on Hadoop"),
                           (LX + 5.3, "0.9 s", COL["mongo"], "per extra batch on MongoDB")]:
        text(s, x, 5.7, 4.6, 0.7, [num], size=40, font=SEMI, color=c)
        text(s, x, 6.35, 4.6, 0.45, [lab], size=22, color=MUTED)

    # 14 ----------------------------------------------------------------- schema
    s = d.slide("Results in PostgreSQL", "S3", 55, """
Thanks, Lakshya. Every result ends up in PostgreSQL. In the middle is etl_run, one row per run, with the pipeline,
batch size, number of batches, average batch size and runtime. etl_batch has a row per batch, and query_execution
a row per query. The result tables on the right carry the pipeline, run ID, batch ID and time of execution on
every row, which is what the statement asks for.

[click] The red note is the part we like most. Two CHECK constraints guard the counts. If an engine
drops a line, valid plus malformed no longer equals the lines read, and the database refuses the insert. So a
lost line can't slip through quietly.
""")
    image(s, DIA / "D09_schema.png", LX, TOP, CW, 3.45)
    code(s, LX, 5.0, SAFE, [
        "[[CHECK]] (status <> 'SUCCESS' OR",
        "       (valid_records + malformed_records = total_records))",
        "[[CHECK]] (valid_records + malformed_records = batch_size)"],
        COL["pg"], path="sql/schema.sql: etl_run, then etl_batch")

    # 15 ----------------------------------------------------------------- correctness
    s = d.slide("Is it correct?", "S3", 60, """
Four engines that share no code. How do we know they agree? We built five layers.

The top three stop differences before they start. One batcher gives every engine the same batches. The grammar is
copied word for word and checked by a test. And the rules are the same everywhere, like ties broken by path and
errors meaning status 400 to 599.

[click] The two green layers catch differences after the fact. A selftest pushes 39 tricky lines through all four
engines and compares them with an oracle, a plain Python version of the rules that no engine ever imports. Then
verify compares every stored full-data run with the oracle, row by row. All 74 runs match. So when we compare speed
next, the answers are already the same.
""")
    image(s, DIA / "D10_correctness.png", LX, TOP, CW, BOTTOM - TOP)

    # 16 ----------------------------------------------------------------- Hive
    engine_slide(d, "hive", "S3", 60, """
My pipeline is Hive. Each raw batch file in HDFS becomes a new partition of an external table, raw_logs. Nothing is
copied. Hive's default format splits lines at the byte 0x01, and seven real log lines contain that byte. So
raw_logs has exactly one column, the whole line.

[click] The ETL is one HiveQL statement with three INSERTs. One scan writes the valid records, the malformed lines
and the batch counts into ORC tables.

Hive is the slowest of the four. Every step starts a new Hive session, with its own JVM, metastore and query
planning, before the YARN job runs. At one million lines per batch, that comes to 76.0 seconds of ETL per batch.

Sahasra will show MongoDB, and then our results.
""", "D07_hive_etl.png", "pipelines/hive/etl_batch.hql (abridged)", [
        "[[FROM]] (SELECT line, line RLIKE '...' AS ok, regexp_extract(...) ...) src",
        "[[INSERT OVERWRITE TABLE parsed_logs]]    ... SELECT host, ... WHERE ok",
        "[[INSERT OVERWRITE TABLE malformed_logs]] ... SELECT line WHERE NOT ok",
        "[[INSERT OVERWRITE TABLE batch_stats]]    ... SELECT COUNT(*), ..."],
        [("76.0 s", {"font": SEMI, "color": COL["hive"]}), (" of ETL per batch at N = 1,000,000", {})])

    # 17 ----------------------------------------------------------------- MongoDB
    engine_slide(d, "mongo", "S4", 50, """
Thanks, Lohith. My pipeline is MongoDB. An aggregation can only read from a collection, so we first insert the raw
lines of a batch, unchanged, into a staging collection.

[click] One aggregation then parses them inside the server. $regexFind applies the same line grammar. $cond turns a
line with no match into a malformed document, and a match into our nine fields. $merge writes it all into the
parsed collection, and we drop the staging one. On the right you can find alyssa.p again, stored with is_valid
false.

Nothing starts up per batch, because the server is already running. That's why an extra batch adds only 0.9
seconds.
""", "D08_mongodb_etl.png", "pipelines/mongodb/etl_parse_batch.json (abridged)", [
        '{"$project": {"m": {"[[$regexFind]]": {"input": "$raw", "regex": LINE_REGEX}}}},',
        '{"[[$replaceWith]]": {"[[$cond]]": [<no match>, <malformed doc>, <9 fields>]}},',
        '{"[[$merge]]": {"into": "__PARSED_COLL__", "on": "_id", ...}}'],
        [("An extra batch adds ", {}), ("0.9 s", {"font": SEMI, "color": COL["mongo"]}), (" on MongoDB", {})])

    # 18 ----------------------------------------------------------------- experiment set-up
    s = d.slide("Experiment setup", "S4", 25, """
We ran every engine at four batch sizes, three times each. That's 48 timed runs on the full data. Each run was on
AC power, with the page cache dropped and nothing else running. The engines took turns,
one run at a time. Memory peaked at 7,136 megabytes for the whole system, and swap stayed at zero.
""")
    text(s, LX, 1.6, 3.6, 2.0, ["48"], size=150, font=SEMI, color=COL["mongo"], spacing=0.9)
    text(s, LX, 3.75, 3.6, 0.6, ["timed runs"], size=30, font=SEMI)
    rows = [("4 × 4 × 3", "engines × batch sizes × runs"),
            ("N", "1,000,000 · 500,000 · 250,000 · 100,000"),
            ("fair", "AC power, cache dropped, one at a time"),
            ("memory", "peak 7,136 MB (whole system), swap 0 MB")]
    for i, (a, b) in enumerate(rows):
        y = 1.75 + i * 0.95
        text(s, 4.4, y, 1.9, 0.6, [a], size=26, font=SEMI, color=COL["mongo"])
        text(s, 6.3, y, 6.45, 0.9, [b], size=24)
        if i < 3:
            hline(s, 4.4, y + 0.8, 8.33)

    # 19 ----------------------------------------------------------------- runtime chart
    s = d.slide("Runtime vs batch size", "S4", 50, """
Lower is better. Each dot is the mean of three runs, and its bar spans the fastest and slowest run. [click] The
Hadoop engines climb as the batches get smaller. From 4 to 35 batches, MapReduce takes 3.9 times as long, Pig 3.5
times and Hive 3.6 times. Hive goes from 443.9 to 1,618.0 seconds.

MongoDB stays flat. Its mean is between 226.0 and 257.6 seconds at every batch size.

At 35 batches, MongoDB is clearly the fastest and Hive the slowest. At 4 and 7 batches, the MapReduce and MongoDB
bars overlap, so we don't rank those two there.
""")
    image(s, DIA / "C19_runtime_chart.png", LX, TOP - 0.05, CW, 4.55, align="left")
    text(s, LX, 6.0, SAFE, 0.9, [[("4 to 35 batches: Hadoop takes 3.5 to 3.9× as long", {"font": SEMI})],
                                 [("MongoDB 226.0 to 257.6 s", {"font": SEMI, "color": COL["mongo"]})]],
         size=24, space_after=0)

    # 20 ----------------------------------------------------------------- where the time goes
    s = d.slide("Where the time goes", "S4", 35, """
The left side is 4 batches, the right side 35. The solid part of each bar is the ETL, the hatched part the three
queries. On Hadoop the ETL part grows with every batch. At 35 batches it's 91 percent of Hive's run.

[click] Small queries pay the start-up cost too. Q1 returns only 295 rows. At one million lines per batch it still
takes 32.5 seconds in Hive, and 2.3 in MongoDB.
""")
    image(s, DIA / "C20_time_split_chart.png", LX, TOP, CW, 4.75, align="left")
    takeaway(s, [("Q1 at N = 1,000,000:  ", {"color": MUTED}), ("Hive 32.5 s", {"font": SEMI, "color": COL["hive"]}),
                 ("  ·  ", {}), ("MongoDB 2.3 s", {"font": SEMI, "color": COL["mongo"]})], y=6.35, size=26)

    # 21 ----------------------------------------------------------------- what the logs show
    s = d.slide("What the logs show", "S4", 30, """
All four engines give these same answers. The busiest day was Thursday, 13 July 1995, with 134,203 requests. The
gaps are days with no log data at all, 29 to 31 July and 2 August. The most requested file is a small NASA logo,
with 208,798 requests. And 0.61 percent of valid requests were errors.
""")
    image(s, DIA / "C21_traffic_chart.png", LX, TOP, CW, 3.9)
    for x, a, b, c in [(LX, "208,798 requests", "/images/NASA-logosmall.gif", COL["shared"]),
                       (LX + 5.4, "0.61 %", "of valid requests are errors", COL["bad"])]:
        text(s, x, 5.55, 4.5, 0.7, [a], size=36, font=SEMI, color=c)
        text(s, x, 6.25, 4.5, 0.5, [b], size=22, color=MUTED, font=SANS)

    # 22 ----------------------------------------------------------------- comparison
    s = d.slide("Comparison", "S4", 35, """
All four give the same answers, so the choice comes down to speed and code. For this workload MongoDB fits best. Its
runtime barely moves with batch size, and log records fit well as documents. MapReduce is the fastest of the Hadoop
engines, at the cost of the most code. Pig needs the least. Hive reads like plain SQL. On a real cluster with much
more data, Hadoop's start-up cost would matter less.

Lohith will now set up the live demo.
""")
    cols = ["pig", "mr", "hive", "mongo"]
    data = [("N = 1,000,000", ["306.1 s", "206.0 s", "443.9 s", "232.5 s"]),
            ("N = 100,000", ["1,064.9 s", "803.6 s", "1,618.0 s", "257.6 s"]),
            ("per extra batch", ["24.5 s", "19.5 s", "38.6 s", "0.9 s"]),
            ("lines of code", ["74", "597", "126", "96"])]
    x0, lw_ = LX, 2.3
    cwc = (SAFE - lw_) / 4
    for j, k in enumerate(cols):
        x = x0 + lw_ + j * cwc
        rect(s, x + 0.05, 1.5, cwc - 0.1, 1.1, fill=TINT[k], rounded=True)
        logo(s, k, x + 0.15, 1.57, cwc - 0.3, 0.5)
        text(s, x + 0.05, 2.12, cwc - 0.1, 0.45, [NAME[k]], size=22, font=SEMI, color=COL[k], align=PP_ALIGN.CENTER)
    for i, (lab, vals) in enumerate(data):
        y = 2.78 + i * 0.7
        text(s, x0, y, lw_, 0.6, [lab], size=22, color=MUTED)
        for j, v in enumerate(vals):
            best = (i in (0, 1, 2) and v in ("257.6 s", "0.9 s")) or (i == 3 and v == "74")
            text(s, x0 + lw_ + j * cwc + 0.15, y, cwc - 0.2, 0.6, [v], size=22 if i == 4 else 26,
                 font=SEMI if best else SANS, color=COL[cols[j]] if best else INK)
        hline(s, x0, y + 0.64, SAFE)
    text(s, 10.75, 2.75, 1.98, 2.6, ["Same rows from all four.", "MapReduce and MongoDB overlap at 4 and 7 "
                                       "batches."], size=22, color=MUTED, space_after=12)

    # 23 ----------------------------------------------------------------- demo setup
    s = d.slide("Demo setup", "S3", 25, """
Everything in the demo runs live, on my laptop. Before we hit record, I started the services and checked that all
four engines report READY. Then I opened the web UI on localhost, port 8501.

[click] On the right is what you'll see, in this order. The Hive run we started on slide 6 should be done by now.
""")
    text(s, LX, 1.6, 4.9, 0.5, ["Before we hit record"], size=24, font=SEMI)
    code(s, LX, 2.2, 4.75, [
        "# HDFS, YARN, MongoDB",
        "[[bash setup/start_services.sh all]]",
        "[[source setup/env.sh]]",
        "# all four engines READY",
        "[[./logetl.sh status]]",
        "# localhost:8501",
        "[[bash ui/run_ui.sh]]"], COL["hive"])
    text(s, LX, 4.7, 4.75, 0.9, ["Lohith shares the screen", "and does every click"], size=22, color=MUTED,
         space_after=0)
    text(s, 5.75, 1.6, 6.9, 0.5, ["What you will see"], size=24, font=SEMI)
    seen = [("hive", "Run page", "one engine, one batch size"),
            ("hive", "The run", "stages, batch IDs 1 to 4"),
            ("hive", "Report", "runtime and batch statistics"),
            ("pg", "psql", "this run's rows in PostgreSQL"),
            ("mr", "Compare", "four engines, identical rows")]
    for i, (k, lab, body) in enumerate(seen):
        y = 2.2 + i * 0.66
        rect(s, 5.75, y + 0.02, 0.5, 0.5, fill=COL[k], shape=MSO_SHAPE.OVAL)
        text(s, 5.75, y + 0.06, 0.5, 0.45, [str(i + 1)], size=22, font=SEMI, color="FFFFFF", align=PP_ALIGN.CENTER)
        text(s, 6.45, y, 1.6, 0.5, [lab], size=24, font=SEMI, color=COL[k])
        text(s, 8.1, y + 0.03, 4.6, 0.5, [body], size=22)

    # 24 ----------------------------------------------------------------- live demo
    s = d.slide("Live demo", "all", 160, f"""
[Lohith shares the screen and does every click. Use the same run ID everywhere. If no live run finishes, record the
demo again: the statement requires a live run.]

[Lohith: tab A, the Run page. Point at the green banner "Run N finished in ... s".]

Lohith: "The Hive run from slide 6 has finished. The banner gives its run ID and its runtime."

[Lohith: point at the stage bar, then the batch timings.]

Lohith: "These are the stages it went through, and here are batch IDs 1 to 4, each with its own time."

[Lohith: scroll to "Stored in PostgreSQL for this run".]

Lohith: "This box counts the rows the run wrote to each table."

[Lohith: scroll to the report.]

Lohith: "The report gives the runtime, the batch size, the number of batches and the average batch size."

[Lohith: click the Q1, Q2 and Q3 tabs in turn.]

Lohith: "Every query result carries its batch ID and time of execution."

[Lohith: switch to the terminal. Both commands are typed in advance with the run ID. Press Enter on the first.]

{PSQL} "SELECT run_id, pipeline, batch_size, num_batches, avg_batch_size, runtime_seconds FROM etl_run WHERE run_id = <ID>;"

Lohith: "Straight from PostgreSQL, that's the etl_run row of this run."

[Lohith: press Enter on the second command.]

{PSQL} "SELECT pipeline, run_id, batch_id, executed_at, rank, resource_path, request_count FROM v_final_q2 WHERE run_id = <ID> ORDER BY rank LIMIT 5;"

Lohith: "And here are its top five pages, with the pipeline, run ID, batch ID and time of execution on every row."

[Lohith: tab B, the Compare page, section 4 "Same answer from every engine".]

Lakshya: "Switching the engine doesn't change the answer. This section lines up the stored runs of all four engines,
and their rows are identical. Every stored full-data run also matches the oracle we built for testing. Lohith,
please scroll down to the check against the oracle."

[Lohith: tab B, the Results page, the same run ID.]

Sahasra: "This is the report of the same run. Each query has a one-line finding at the top. Q1 gives the busiest day,
Q2 the most requested file, Q3 the worst hour for errors. They match what we showed on slide 21."

[Fallback: if the Hive run failed, start MongoDB at 1,000,000 (about 4 minutes) and show it through to the end.]
""", parts={"Lohith": 75, "Lakshya": 45, "Sahasra": 40},
        label="Lohith shares the screen and does every click; Lohith 75 s, Lakshya 45 s, Sahasra 40 s")
    steps = [("hive", "Run page", "stage bar, batch IDs 1 to 4"),
             ("hive", "Report", "runtime, batch size, batches, average"),
             ("pg", "psql", "the etl_run row of this run"),
             ("mr", "Compare", "four engines, identical rows"),
             ("mongo", "Results", "one finding per query")]
    for i, (k, lab, body) in enumerate(steps):
        y = 1.65 + i * 1.0
        rect(s, LX, y + 0.05, 0.62, 0.62, fill=COL[k], shape=MSO_SHAPE.OVAL)
        text(s, LX, y + 0.11, 0.62, 0.5, [str(i + 1)], size=22, font=SEMI, color="FFFFFF", align=PP_ALIGN.CENTER)
        text(s, LX + 0.9, y, 2.6, 0.7, [lab], size=30, font=SEMI, color=COL[k])
        text(s, LX + 3.6, y + 0.05, 8.5, 0.7, [body], size=26)

    # 25 ----------------------------------------------------------------- team and contributions
    CONTRIB = {"pig": ["setup, controller,", "CLI, web UI"], "mr": ["grammar, batcher,", "HDFS helpers"],
               "hive": ["PostgreSQL schema,", "loader, tests"], "mongo": ["experiments,", "results, charts"]}
    s = d.slide("Who did what", "all", 35, """
[Each of us says one sentence: name, pipeline and the shared part we built, in the same words as the report,
section 11. About 8 s each.]

Parikshith: "I'm Parikshith. I built the Pig pipeline, plus the setup scripts, the run controller, the CLI and the web UI."

Lakshya: "I'm Lakshya. I built the MapReduce pipeline, plus the shared grammar, the batcher and the HDFS helpers."

Lohith: "I'm Lohith. I built the Hive pipeline, plus the PostgreSQL schema, the loader and the correctness tests."

Sahasra: "I'm Sahasra. I built the MongoDB pipeline, plus the experiments, the results and the charts."
""", parts={"Parikshith": 9, "Lakshya": 9, "Lohith": 8, "Sahasra": 9})
    for i, (roll, name, k) in enumerate(TEAM):
        y = 1.65 + i * 1.25
        rect(s, LX, y, SAFE, 1.05, fill=TINT[k], rounded=True)
        logo(s, k, LX + 0.2, y + 0.12, 1.3, 0.8)
        text(s, LX + 1.75, y + 0.12, 4.2, 0.5, [name], size=26, font=SEMI)
        text(s, LX + 1.75, y + 0.6, 4.2, 0.4, [f"{roll}  ·  {NAME[k]}"], size=22, color=COL[k])
        text(s, LX + 6.0, y + 0.15, 3.7, 0.8, CONTRIB[k], size=22, color=MUTED)

    # 26 ----------------------------------------------------------------- takeaways
    s = d.slide("Takeaways", "all", 30, """
Parikshith: "One tool runs four engines, and only the adapter changes."

Lakshya: "All 74 full-data runs match the oracle."

Lohith: "Batching has a price. Each extra batch adds 19.5 to 38.6 seconds on Hadoop, and 0.9 on MongoDB."

Sahasra: "For this workload MongoDB fits best, MapReduce is the fastest on Hadoop, and Pig needs the least code. The
code and every result are in our repository. Thank you."
""", parts={"Parikshith": 7, "Lakshya": 7, "Lohith": 8, "Sahasra": 8})
    lines = [("pig", "One tool, four engines, only the adapter changes"),
             ("mr", "All 74 full-data runs match the oracle"),
             ("hive", "Each extra batch adds 19.5 to 38.6 s on Hadoop, 0.9 s on MongoDB"),
             ("mongo", "MongoDB fits best · MapReduce fastest on Hadoop · Pig least code")]
    for i, (k, t) in enumerate(lines):
        y = 1.7 + i * 1.0
        rect(s, LX, y + 0.08, 0.62, 0.62, fill=COL["shared"], shape=MSO_SHAPE.OVAL)
        text(s, LX, y + 0.13, 0.62, 0.5, [str(i + 1)], size=22, font=SEMI, color="FFFFFF", align=PP_ALIGN.CENTER)
        text(s, LX + 1.0, y + 0.1, 10.8, 0.7, [t], size=25)
    text(s, LX, 6.05, CW, 0.6, [[("github.com/aithal007/Nosql_project", {"font": MONO, "color": COL["shared"]})]],
         size=26)

    d.prs.save(OUT)
    write_script(d)
    print(f"{OUT.name}: {d.n} slides, {d.seconds} s = {mmss(d.seconds)}")
    for person in PEOPLE:
        print(f"  {person}: {mmss(sum(e['parts'].get(person, 0) for e in d.log))}")


if __name__ == "__main__":
    build()
