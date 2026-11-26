"""Build the starter slide deck docs/presentation/LogETL_Slides.pptx.

    python docs/presentation/build_deck.py        (python-pptx, Pillow; no services needed)

Every number on the slides is read from the stored results (results/experiments/summary.csv,
results/sample_outputs/, results/dataset_profile.json), every picture from docs/diagrams/ and
results/, and the code on the "same query, four languages" slide from pipelines/. Each slide carries
its speaker script in the notes pane. Restyle freely in PowerPoint or Google Slides; if a number has to
change, change the stored results and rebuild instead of typing it.
"""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches, Pt

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "presentation" / "LogETL_Slides.pptx"
DIAG = ROOT / "docs" / "diagrams"
EXP = ROOT / "results" / "experiments"
INS = ROOT / "results" / "insights"
SAMPLE = ROOT / "results" / "sample_outputs"

INK, MUTED, RULE, PANEL = "1F2328", "59636E", "D8DEE4", "F6F8FA"
COL = {"mapreduce": "2B6CB0", "pig": "B03A7A", "hive": "B4741A", "mongodb": "2F7D4F", "pg": "6A4C93"}
NAME = {"mapreduce": "MapReduce", "pig": "Pig", "hive": "Hive", "mongodb": "MongoDB"}
PIPES = ["pig", "mapreduce", "hive", "mongodb"]
TEAM = [("BT2024249", "Parikshith Aithal K V"), ("BT2024248", "Lohith Pasumarthi"),
        ("BT2024044", "Lakshya Jain"), ("BT2024222", "Abbareddy Sahasra")]
FONT, MONO = "Calibri", "Consolas"
W, H = Inches(13.333), Inches(7.5)
M = Inches(0.6)                                   # side margin


def rgb(h: str) -> RGBColor:
    return RGBColor.from_string(h)


# ---------------------------------------------------------------------------------------------- data
def load() -> dict:
    rows = list(csv.DictReader((EXP / "summary.csv").open(encoding="utf-8")))
    cell = {(r["pipeline"], int(r["batch_size"])): r for r in rows}
    sizes = sorted({int(r["batch_size"]) for r in rows}, reverse=True)
    prof = json.loads((ROOT / "results" / "dataset_profile.json").read_text(encoding="utf-8"))
    allruns = (SAMPLE / "verify_all_runs.txt").read_text(encoding="utf-8")
    d = {"cell": cell, "sizes": sizes, "prof": prof, "total": int(prof["total_records"]),
         "malformed": int(rows[0]["malformed"]),
         "batches": {bs: int(cell[("mongodb", bs)]["batches"]) for bs in sizes},
         "verified": re.search(r"All (\d+) successful full-data runs", allruns).group(1),
         "timed": sum(int(r["runs"]) for r in rows)}
    fit = {}
    for p in PIPES:
        xs = [d["batches"][bs] for bs in sizes]
        ys = [float(cell[(p, bs)]["runtime_mean"]) for bs in sizes]
        mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
        c = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs)
        fit[p] = (my - c * mx, c)
    d["fit"] = fit
    q2 = list(csv.DictReader((SAMPLE / "mongodb_q2.csv").open(encoding="utf-8")))
    d["top1"] = min(q2, key=lambda r: int(r["rank"]))
    return d


def mean(d, p, bs) -> float:
    return float(d["cell"][(p, bs)]["runtime_mean"])


def code_lines(paths) -> int:
    n = 0
    for p in paths:
        for line in p.read_text(encoding="utf-8").splitlines():
            s = line.strip()
            if s and not s.startswith(("--", "//", "/*", "*", "#")):
                n += 1
    return n


def q2_code() -> dict:
    pl = ROOT / "pipelines"
    pig = (pl / "pig" / "q2_top_resources.pig").read_text(encoding="utf-8")
    hive = (pl / "hive" / "q2_top_resources.hql").read_text(encoding="utf-8")
    mongo = (pl / "mongodb" / "q2_top_resources.json").read_text(encoding="utf-8")
    pig = pig[pig.index("with_path ="):pig.index("STORE")].strip()
    hive = hive[hive.index("SELECT"):].strip().replace("run_tag = '${hivevar:RUN_TAG}' AND ", "")
    mongo = "\n".join(l for l in mongo.splitlines() if l.strip().startswith(("{\"$", "\"", "}")) and "description" not in l)
    mongo = mongo[mongo.index('{"$match": {"resource_path"'):mongo.index('{"$project"')].strip()
    java = "\n".join([
        "TopResourcesJob = two chained jobs",
        "job 1  map: emit composite key (path, host)",
        "       combiner pre-sums count + bytes",
        "       partition + group by path only, so the",
        "       hosts of a path arrive sorted:",
        "       distinct hosts = number of host changes",
        "job 2  each mapper keeps a top-20 TreeSet,",
        "       one reducer merges: count DESC, path ASC",
    ])
    return {"pig": pig, "hive": hive, "mongodb": mongo, "mapreduce": java}


# ---------------------------------------------------------------------------------------------- drawing
def text(slide, x, y, w, h, s, size=18, color=INK, bold=False, font=FONT, align=PP_ALIGN.LEFT,
         anchor=MSO_ANCHOR.TOP):
    tb = slide.shapes.add_textbox(x, y, w, h)
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = Inches(0.05)
    for i, line in enumerate(s.split("\n")):
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        para.alignment = align
        r = para.add_run()
        r.text = line
        r.font.size, r.font.name, r.font.bold = Pt(size), font, bold
        r.font.color.rgb = rgb(color)
    return tb


def bullets(slide, x, y, w, h, items, size=18):
    tb = slide.shapes.add_textbox(x, y, w, h)
    tf = tb.text_frame
    tf.word_wrap = True
    for i, it in enumerate(items):
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        para.space_after = Pt(8)
        bold, rest = (it.split("|", 1) if "|" in it else ("", it))
        r0 = para.add_run()
        r0.text = "■  "
        r0.font.size, r0.font.color.rgb = Pt(size - 6), rgb(COL["mapreduce"])
        if bold:
            r1 = para.add_run()
            r1.text = bold
            r1.font.size, r1.font.bold, r1.font.name = Pt(size), True, FONT
            r1.font.color.rgb = rgb(INK)
        r2 = para.add_run()
        r2.text = rest
        r2.font.size, r2.font.name = Pt(size), FONT
        r2.font.color.rgb = rgb(INK)
    return tb


def rect(slide, x, y, w, h, fill, line=None):
    s = slide.shapes.add_shape(1, x, y, w, h)
    s.fill.solid()
    s.fill.fore_color.rgb = rgb(fill)
    if line:
        s.line.color.rgb = rgb(line)
        s.line.width = Pt(1)
    else:
        s.line.fill.background()
    s.shadow.inherit = False
    return s


def picture(slide, path: Path, x, y, w, h):
    """Fit the image inside the box, keep its aspect ratio, centre it."""
    iw, ih = Image.open(path).size
    scale = min(w / iw, h / ih)
    pw, ph = int(iw * scale), int(ih * scale)
    return slide.shapes.add_picture(str(path), x + (w - pw) // 2, y + (h - ph) // 2, pw, ph)


def table(slide, x, y, w, data, col_w=None, size=13, head_fill=INK, row_h=Inches(0.42), colors=None, left_cols=1):
    rows, cols = len(data), len(data[0])
    t = slide.shapes.add_table(rows, cols, x, y, w, row_h * rows).table
    if col_w:
        for i, cw in enumerate(col_w):
            t.columns[i].width = cw
    for r in range(rows):
        for c in range(cols):
            cl = t.cell(r, c)
            cl.margin_left = cl.margin_right = Inches(0.08)
            cl.fill.solid()
            cl.fill.fore_color.rgb = rgb(head_fill if r == 0 else ("FFFFFF" if r % 2 else PANEL))
            p = cl.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT if c < left_cols else PP_ALIGN.RIGHT
            run = p.add_run()
            run.text = str(data[r][c])
            run.font.size, run.font.name = Pt(size), FONT
            run.font.bold = r == 0
            color = "FFFFFF" if r == 0 else INK
            if colors and r == 0 and colors.get(c):
                cl.fill.fore_color.rgb = rgb(colors[c])
            run.font.color.rgb = rgb(color)
    return t


class Deck:
    def __init__(self):
        self.prs = Presentation()
        self.prs.slide_width, self.prs.slide_height = W, H
        self.n = 0

    def slide(self, title: str, kicker: str = "", notes: str = "", accent: str = INK):
        s = self.prs.slides.add_slide(self.prs.slide_layouts[6])
        self.n += 1
        rect(s, 0, 0, W, Inches(0.12), accent)
        if kicker:
            text(s, M, Inches(0.32), W - 2 * M, Inches(0.35), kicker.upper(), 12, MUTED, True)
        text(s, M, Inches(0.6), W - 2 * M, Inches(0.8), title, 30, INK, True)
        text(s, W - Inches(1.6), H - Inches(0.45), Inches(1.0), Inches(0.3), str(self.n), 11, MUTED,
             align=PP_ALIGN.RIGHT)
        text(s, M, H - Inches(0.45), Inches(6), Inches(0.3), "LogETL · DAS 839 NoSQL Systems", 11, MUTED)
        if notes:
            s.notes_slide.notes_text_frame.text = notes.strip()
        return s


# ---------------------------------------------------------------------------------------------- slides
def build() -> None:
    d = load()
    sz = d["sizes"]
    big, small = sz[0], sz[-1]
    kb, ks = d["batches"][big], d["batches"][small]
    dk = Deck()
    top = Inches(1.55)                             # content starts below the title
    body_h = H - top - Inches(0.6)

    # 1 title
    s = dk.prs.slides.add_slide(dk.prs.slide_layouts[6])
    dk.n += 1
    rect(s, 0, 0, Inches(0.35), H, INK)
    for i, p in enumerate(PIPES):
        rect(s, Inches(0.35), Inches(1.875) * i, Inches(0.12), Inches(1.875), COL[p])
    text(s, Inches(1.1), Inches(1.3), Inches(11), Inches(1.2), "LogETL", 60, INK, True)
    text(s, Inches(1.1), Inches(2.45), Inches(11), Inches(1.2),
         "One ETL and reporting tool, four execution pipelines:\nPig · MapReduce · Hive · MongoDB", 26, MUTED)
    text(s, Inches(1.1), Inches(4.0), Inches(11), Inches(0.5),
         "DAS 839 – NoSQL Systems · End Semester Project · Groups 4 and 29", 18, INK, True)
    text(s, Inches(1.1), Inches(4.6), Inches(11), Inches(1.6),
         "\n".join(f"{roll}   {name}" for roll, name in TEAM), 16, MUTED)
    s.notes_slide.notes_text_frame.text = (
        "Speaker: whoever opens (webcam on, name visible). 20 seconds.\n"
        "Say: We built LogETL, one tool that runs the same ETL and the same three queries on the NASA web "
        "server logs with any of four engines: Pig, MapReduce, Hive and MongoDB. Each of us will present a part. "
        "Introduce all four members by name.")

    # 2 problem
    s = dk.slide("The task: same workload, four engines", "Problem", accent=COL["pg"], notes=f"""
Speaker: opener. 45 seconds.
Say: The statement asks for one tool, not four scripts. The user picks exactly one pipeline. That pipeline must
read the raw log files in batches, parse them, run the same three queries, and store the results with the run
metadata in a relational database. A reporting module then reads them back. The point is a fair comparison:
same data, same grammar, same queries, so the only thing that changes is the engine.""")
    bullets(s, M, top, Inches(6.4), body_h, [
        "Input: |the two official NASA HTTP logs, read raw",
        "Choose: |exactly ONE pipeline per run (Pig, MapReduce, Hive or MongoDB)",
        "Process: |in batches with IDs 1..k; parse, clean, keep malformed lines",
        "Query: |Q1 daily traffic · Q2 top 20 resources · Q3 hourly errors",
        "Store: |results + run, batch and query metadata in PostgreSQL",
        "Report: |runtime, batch IDs, batch size, average batch size",
        "Compare: |implementation style, runtime, batching, suitability",
    ], 18)
    rect(s, Inches(7.4), top, Inches(5.3), Inches(4.6), PANEL)
    text(s, Inches(7.7), top + Inches(0.25), Inches(4.8), Inches(0.4), "The rule we built around", 16, MUTED, True)
    text(s, Inches(7.7), top + Inches(0.8), Inches(4.8), Inches(3.6),
         "The engine does the work.\n\nPython only moves raw lines in and result rows out. Every parse, filter, "
         "group, rank and aggregate runs inside Pig, MapReduce, Hive or MongoDB.", 20, INK)

    # 3 dataset
    p = d["prof"]
    s = dk.slide("The data: NASA Kennedy Space Center web logs, 1995", "Dataset", accent=COL["pg"], notes=f"""
Speaker: opener. 45 seconds.
Say: Two months of requests to the NASA Kennedy Space Center web server: {d['total']:,} lines. Before writing any
parser we profiled every line. The data is messy: dashes instead of byte counts, requests without a protocol,
quotes inside requests, non-ASCII bytes. Exactly {d['malformed']} line cannot be parsed at all; it is counted and
stored, never dropped silently.""")
    rows = [["file", "records", "uncompressed"]] + [
        [k, f"{v['records']:,}", f"{v['uncompressed_bytes'] / 1e6:,.1f} MB"] for k, v in p["files"].items()] + [
        ["total", f"{d['total']:,}", ""]]
    table(s, M, top, Inches(6.6), rows, [Inches(3.4), Inches(1.6), Inches(1.6)], 15)
    cats = p["categories"]
    rows = [["edge case in the raw data", "lines"],
            ["bytes field is “-” (counted as 0)", f"{cats['bytes_dash']:,}"],
            ["protocol glued to a From header", f"{cats['protocol_glued_to_From_header']:,}"],
            ["invalid protocol token", f"{cats['invalid_protocol_token_HTTP/V1.0'] + cats['invalid_protocol_token_HTTP/*']:,}"],
            ["quote inside the request", f"{cats['request_with_inner_quote']:,}"],
            ["non-ASCII bytes", f"{cats['lines_with_non_ascii_bytes']:,}"],
            ["no resource path", f"{cats['no_resource_path']:,}"],
            ["malformed (cannot be parsed)", f"{d['malformed']:,}"]]
    table(s, Inches(7.4), top, Inches(5.3), rows, [Inches(4.0), Inches(1.3)], 14)
    text(s, M, top + Inches(2.1), Inches(6.6), Inches(2.5),
         "Profiled with scripts/profile_dataset.py before any parser was written.\nFull numbers: results/RESULTS.md §2.",
         14, MUTED)

    # 4 architecture
    s = dk.slide("Architecture: one tool, swappable engine", "Architecture", accent=COL["mapreduce"], notes="""
Speaker: architecture owner. 90 seconds.
Say (top to bottom): The user picks one pipeline and a batch size in the CLI, the menu or the web UI. The
controller starts the timer, the batcher cuts the two raw files into batches, and the engine adapter hands each
batch to the selected engine unchanged: an HDFS file for Pig, MapReduce and Hive, an insert_many for MongoDB.
The engine parses and aggregates. The rows come back to one validator and loader, which writes everything to
PostgreSQL in one transaction. The reporting module reads it back. Only the adapter changes between pipelines:
every engine implements the same four methods.""")
    picture(s, DIAG / "01_architecture.png", M, top, W - 2 * M, body_h)

    # 5 one run
    s = dk.slide("One run, step by step", "Architecture", accent=COL["mapreduce"], notes="""
Speaker: architecture owner. 45 seconds.
Say: The timer starts at t0, the first read of the input, and stops at t1, the commit of the final results.
Setup, the jar build and report rendering are outside, as the statement says. Each batch is processed and
logged in etl_batch; after the last batch the three queries run over all batches, then everything is validated
and committed at once.""")
    picture(s, DIAG / "03_run_sequence.png", M, top, W - 2 * M, body_h)

    # 6 parsing
    s = dk.slide("Parsing: one grammar, embedded in all four engines", "Design", accent=COL["pig"], notes="""
Speaker: parsing owner. 60 seconds.
Say: A line is valid only if the whole line matches one regular expression. A second regex splits the request
into method, path and protocol wherever present, so a request with no protocol is still valid. Both regexes are
written in the common subset of Java regex and PCRE, and the exact same text is embedded in the Pig script, the
HiveQL, the Java code and the MongoDB pipeline. A unit test extracts all copies and fails if any differs. That is
why all four engines classify every line identically.""")
    picture(s, DIAG / "05_parsing.png", M, top, W - 2 * M, Inches(1.9))
    bullets(s, M, top + Inches(2.2), W - 2 * M, Inches(3), [
        "Valid: |the whole line matches LINE_REGEX (host, timestamp, \"request\", status, optional bytes)",
        "Request: |REQUEST_REGEX extracts method, path, protocol wherever present; missing part = NULL",
        "Derived: |timestamp, log_date, log_hour, status_code, bytes (“-” → 0)",
        "Checked: |tests/test_spec_consistency.py compares every embedded copy with logetl/spec.py",
    ], 17)

    # 7 batching
    a_m, c_m = d["fit"]["mapreduce"]
    s = dk.slide("Batching: required, measured, and explained", "Design", accent=COL["pig"], notes=f"""
Speaker: batching owner. 75 seconds.
Say: The statement requires batches, batch IDs from 1, a partial last batch that still counts, and the average
batch size. One batcher cuts identical batches for every pipeline. Results are cumulative: a result row with
batch_id b covers batches 1 to b, because a top-20 list and distinct-host counts cannot be added up across batches.
Why batch at all? It bounds memory, allows progress and partial results, and models a log that arrives over
time. The price is a fixed cost per batch, and we measured it: about {c_m:.0f} seconds per batch on MapReduce,
under one second on MongoDB.""")
    picture(s, DIAG / "04_batching.png", M, top, W - 2 * M, Inches(1.6))
    rows = [["batch size N", "batches k", "average batch size"]] + [
        [f"{bs:,}", str(d["batches"][bs]), f"{float(d['cell'][('mongodb', bs)]['avg_batch_size']):,.2f}"] for bs in sz]
    table(s, M, top + Inches(1.95), Inches(5.8), rows, [Inches(2.0), Inches(1.6), Inches(2.2)], 15)
    bullets(s, Inches(6.9), top + Inches(1.95), Inches(5.8), Inches(3.4), [
        "IDs: |1..k in input order; a batch may span the two files",
        "Last batch: |may be smaller than N and still counts",
        "Average: |total records / non-empty batches",
        "Results: |batch_id = b means batches 1..b (cumulative)",
    ], 16)

    # 8 pipelines
    s = dk.slide("The four pipelines", "Implementation", accent=COL["hive"], notes="""
Speaker: each pipeline owner says one sentence about their engine (or 4 short turns). 90 seconds.
Pig: etl_batch.pig parses with REGEX_EXTRACT_ALL and SPLITs valid and malformed; queries use GROUP, nested
DISTINCT, ORDER and LIMIT.
MapReduce: a map-only ParseBatchJob, then Java jobs per query; Q2 chains two jobs, with a composite key and
secondary sort to count distinct hosts.
Hive: each batch becomes a partition of an external raw table; one multi-insert writes ORC tables; queries are
plain GROUP BY SQL.
MongoDB: raw lines go into a staging collection; a $regexFind aggregation parses them; queries are aggregation
pipelines.""")
    picture(s, DIAG / "06_pipelines.png", M, top, W - 2 * M, body_h)

    # 9 same query four languages
    code = q2_code()
    s = dk.slide("Same query, four languages: Q2 top 20 resources", "Implementation", accent=COL["hive"], notes="""
Speaker: rotate, each owner reads their own box (or one person). 60 seconds.
Say: This is the same Query 2 in all four engines: count requests per path, sum bytes, count distinct hosts, sort
by count then path, keep 20. Pig and Hive express it in a few lines. MongoDB groups twice to count distinct hosts
without large arrays. MapReduce needs two chained jobs: a secondary sort on (path, host) to count distinct hosts,
then a top-20 job; that is why it has the most code.
The code on this slide is read from pipelines/ when the deck is built.""")
    bw, bh, gap = (W - 2 * M - Inches(0.3)) / 2, (body_h - Inches(0.25)) / 2, Inches(0.3)
    for i, p in enumerate(["pig", "hive", "mongodb", "mapreduce"]):
        x = M + (bw + gap) * (i % 2)
        y = top + (bh + Inches(0.25)) * (i // 2)
        rect(s, int(x), int(y), int(bw), int(bh), PANEL, RULE)
        rect(s, int(x), int(y), Inches(0.08), int(bh), COL[p])
        text(s, int(x + Inches(0.2)), int(y + Inches(0.08)), int(bw - Inches(0.3)), Inches(0.35), NAME[p], 14, COL[p], True)
        lines = code[p].splitlines()
        size = 11 if len(lines) <= 11 else 9
        text(s, int(x + Inches(0.2)), int(y + Inches(0.42)), int(bw - Inches(0.3)), int(bh - Inches(0.5)),
             "\n".join(lines), size, INK, font=MONO)

    # 10 schema
    s = dk.slide("Reporting schema in PostgreSQL", "Storage", accent=COL["pg"], notes="""
Speaker: schema / reporting owner. 60 seconds.
Say: One etl_run row per run with the pipeline, batch size, runtime, record counts, number of batches and
average batch size. One etl_batch row per batch, one query_execution row per query. Each result table carries
run_id, pipeline, batch_id and executed_at, as required. CHECK constraints make the database reject a run where
valid plus malformed does not equal the batch size, so an engine cannot drop a record silently.""")
    picture(s, DIAG / "07_schema.png", M, top, W - 2 * M, body_h)

    # 11 correctness
    s = dk.slide(f"Correctness: all {d['verified']} full-data runs equal the oracle", "Verification",
                 accent=COL["mongodb"], notes=f"""
Speaker: verification owner. 60 seconds.
Say: Five layers. Same input, same grammar, same semantics by design. Then a 39-line edge-case file goes through
all four pipelines and must equal an independent plain-Python oracle that no pipeline imports. Finally, verify
compares every stored full-data run with the oracle: all {d['verified']} runs, at every batch size, return
identical rows. So the runtime comparison that follows compares engines that produce the same answer.""")
    picture(s, DIAG / "08_correctness.png", M, top, W - 2 * M, body_h)

    # 12 experiment setup
    s = dk.slide("Experiment: 4 pipelines × 4 batch sizes × 3 runs", "Experiments", accent=COL["mapreduce"], notes=f"""
Speaker: experiments owner. 45 seconds.
Say: {d['timed']} timed runs on the full dataset. Batch sizes from one million down to one hundred thousand
records, which gives {kb} to {ks} batches. Every run on AC power, page cache dropped, nothing else running, and the
four pipelines interleaved so that any drift affects all of them alike. Memory and swap were recorded per run;
swap stayed at zero.""")
    bullets(s, M, top, Inches(7), body_h, [
        f"Matrix: |{len(PIPES)} pipelines × {len(sz)} batch sizes × 3 repetitions = {d['timed']} timed runs",
        "Batch sizes: |" + ", ".join(f"{bs:,}" for bs in sz) + f"  →  {kb} to {ks} batches",
        "Timed: |first input read → final PostgreSQL commit",
        "Fair: |AC power, page cache dropped, one run at a time, pipelines interleaved",
        "Recorded: |peak memory and swap per run (results/experiments/conditions.csv)",
        "Machine: |one laptop, WSL2 Ubuntu 22.04, single-node Hadoop",
    ], 18)

    # 13 runtime
    best_small = min(PIPES, key=lambda p: mean(d, p, small))
    worst_small = max(PIPES, key=lambda p: mean(d, p, small))
    s = dk.slide("Runtime against batch size", "Results", accent=COL["mapreduce"], notes=f"""
Speaker: experiments owner. 90 seconds.
Say: Lower is better; to the right are fewer, larger batches. The three Hadoop pipelines get much slower as the
batches get smaller: Hive goes from {mean(d, 'hive', big):.0f} to {mean(d, 'hive', small):.0f} seconds. MongoDB
stays flat, between {min(mean(d, 'mongodb', b) for b in sz):.0f} and {max(mean(d, 'mongodb', b) for b in sz):.0f}
seconds at every size. At {small:,} records per batch {NAME[best_small]} is fastest and {NAME[worst_small]} slowest.
At the largest batches MapReduce and MongoDB overlap, so we do not claim a winner there.""")
    picture(s, EXP / "runtime_vs_batch_size.png", M, top, Inches(7.6), body_h)
    rows = [["mean s"] + [f"{bs // 1000:,}k" for bs in sz]] + [
        [NAME[p]] + [f"{mean(d, p, bs):,.0f}" for bs in sz] for p in ["mapreduce", "pig", "hive", "mongodb"]]
    table(s, Inches(8.4), top + Inches(0.4), Inches(4.3), rows, [Inches(1.3)] + [Inches(0.75)] * 4, 13)
    text(s, Inches(8.4), top + Inches(2.8), Inches(4.3), Inches(1.8),
         "Mean of 3 runs. Min–max ranges: results/RESULTS.md §3.", 13, MUTED)

    # 14 cost per batch
    s = dk.slide("Why: every batch has a fixed cost on Hadoop", "Results", accent=COL["mapreduce"], notes=f"""
Speaker: experiments owner. 75 seconds.
Say: Fitting runtime as a + c times the number of batches gives the cost of one extra batch. On Hadoop every
batch starts at least one YARN job, with containers, JVMs and an HDFS commit: {d['fit']['mapreduce'][1]:.1f} s per batch
on MapReduce, {d['fit']['pig'][1]:.1f} on Pig, {d['fit']['hive'][1]:.1f} on Hive. MongoDB processes a batch inside an
already running server, so a batch costs {d['fit']['mongodb'][1]:.1f} s. That is the whole story of the previous chart.""")
    rows = [["pipeline", "s per extra batch", "fixed s", f"{kb} → {ks} batches"]] + [
        [NAME[p], f"{d['fit'][p][1]:.1f}", f"{d['fit'][p][0]:.0f}", f"{mean(d, p, small) / mean(d, p, big):.1f}×"]
        for p in ["mapreduce", "pig", "hive", "mongodb"]]
    table(s, M, top, Inches(6.2), rows, [Inches(1.6), Inches(1.7), Inches(1.2), Inches(1.7)], 16, row_h=Inches(0.55))
    picture(s, EXP / "seconds_per_batch.png", Inches(7.0), top, Inches(5.7), body_h)

    # 15 breakdown
    s = dk.slide("Where the time goes", "Results", accent=COL["mapreduce"], notes="""
Speaker: experiments owner. 45 seconds.
Say: Split of one run into ETL over all batches, the three queries, and loading. Hive spends most of its time in
ETL, one Hive session per batch. MongoDB answers Q1 and Q3 in seconds; Q2 is its most expensive query, since
the distinct-host count needs a two-stage group. On Hadoop every query is at least one YARN job.""")
    picture(s, EXP / "runtime_breakdown.png", M, top, Inches(7.4), body_h)
    picture(s, EXP / "query_times.png", Inches(8.2), top, Inches(4.5), body_h)

    # 16 what the data says
    t1 = d["top1"]
    s = dk.slide("What the queries found", "Results", accent=COL["mongodb"], notes=f"""
Speaker: query owner. 60 seconds.
Say: The answers themselves. Q1: traffic peaks on 13 July 1995, the day of the STS-70 shuttle launch, and there are
gaps: the July file ends on 28 July, and the server was down on 2 August. Q2: the most requested resource is
{t1['resource_path']} with {int(t1['request_count']):,} requests, because small logos are embedded in every page.
Q3: errors peak in the early morning hours. All four pipelines return exactly these rows.""")
    picture(s, INS / "q1_requests_per_day.png", M, top, Inches(6.3), Inches(2.4))
    picture(s, INS / "q3_error_rate_by_hour.png", M, top + Inches(2.6), Inches(6.3), Inches(2.4))
    picture(s, INS / "q2_top20_resources.png", Inches(7.1), top, Inches(5.6), body_h)

    # 17 comparison
    loc = {"pig": code_lines(sorted((ROOT / "pipelines" / "pig").glob("*.pig"))),
           "mapreduce": code_lines(sorted((ROOT / "pipelines" / "mapreduce" / "src").rglob("*.java"))),
           "hive": code_lines(sorted((ROOT / "pipelines" / "hive").glob("*.hql"))),
           "mongodb": code_lines(sorted((ROOT / "pipelines" / "mongodb").glob("*.json")))}
    s = dk.slide("Comparison", "Conclusions", accent=COL["pg"], notes="""
Speaker: closer. 90 seconds.
Say: Same correct answers everywhere. MongoDB is the most suitable here: flat runtime at any batch size and a
natural fit for semi-structured records. MapReduce is the fastest Hadoop engine but needs by far the most code.
Pig and Hive trade runtime for much shorter code; Hive is the easiest to read for anyone who knows SQL and the
slowest because every step is a new Hive session. On a real cluster with much more data, Hadoop's fixed costs
would matter less.""")
    rows = [["", "Pig", "MapReduce", "Hive", "MongoDB"],
            ["style", "dataflow script", "hand-written Java", "SQL (HiveQL)", "aggregation pipeline"],
            ["lines of code", str(loc["pig"]), str(loc["mapreduce"]), str(loc["hive"]), str(loc["mongodb"])],
            [f"runtime @ {big // 1000:,}k", *(f"{mean(d, p, big):.0f} s" for p in PIPES)],
            [f"runtime @ {small // 1000:,}k", *(f"{mean(d, p, small):.0f} s" for p in PIPES)],
            ["s per extra batch", *(f"{d['fit'][p][1]:.1f}" for p in PIPES)],
            ["best for", "ETL dataflows", "full control", "SQL analytics", "small batches, interactive"]]
    table(s, M, top, W - 2 * M, rows, [Inches(2.4)] + [Inches(2.43)] * 4, 15, row_h=Inches(0.6), left_cols=5,
          colors={i + 1: COL[p] for i, p in enumerate(PIPES)})

    # 18 demo
    s = dk.slide("Live demo", "Demo", accent=COL["mongodb"], notes="""
Speaker: demo owner (screen share). 3 to 4 minutes. The statement requires a LIVE demo: pipeline selection,
one run, results generated, stored in PostgreSQL, report with runtime and batch statistics.
Steps (see docs/presentation/README.md, "Demo script"):
1. ./logetl.sh status  -> all four pipelines READY
2. web UI: choose MongoDB, batch size 500,000, Run; watch batches 1..7 complete
3. report: pipeline, query names, runtime, batch IDs, batch size, average batch size, Q1/Q2/Q3 rows
4. psql: SELECT run_id, pipeline, runtime_seconds, num_batches, avg_batch_size FROM etl_run ORDER BY run_id DESC LIMIT 3;
5. optional: start a Hive run to show switching the backend keeps the same outputs (./logetl.sh verify).""")
    bullets(s, M, top, W - 2 * M, body_h, [
        "1  |Services ready: ./logetl.sh status",
        "2  |Choose ONE pipeline and a batch size in the web UI, start the run",
        "3  |Watch the batches complete (batch IDs 1..k)",
        "4  |Report: runtime, batch IDs, batch size, average batch size, Q1 · Q2 · Q3",
        "5  |Show the stored rows in PostgreSQL (etl_run, q2_top_resources)",
        "6  |Switch the pipeline: same outputs (./logetl.sh verify --oracle)",
    ], 22)

    # 19 team
    s = dk.slide("Team and contributions", "Team", accent=COL["pg"], notes="""
Speaker: everyone, webcams on. 30 seconds. Each member says in one sentence what they built.
Fill in the contribution column before recording (same text as the report, section 11).""")
    rows = [["roll number", "name", "contribution"]] + [[r, n, "to be filled in"] for r, n in TEAM]
    table(s, M, top, W - 2 * M, rows, [Inches(2.2), Inches(3.4), W - 2 * M - Inches(5.6)], 16, row_h=Inches(0.6), left_cols=3)

    # 20 takeaways
    s = dk.slide("Takeaways", "Conclusions", accent=INK, notes="""
Speaker: closer. 45 seconds. End with the repository link and thank the audience.""")
    bullets(s, M, top, W - 2 * M, body_h, [
        "One tool, four engines: |only the adapter changes; the grammar, batches, queries and schema are shared",
        f"Correct everywhere: |all {d['verified']} full-data runs equal an independent oracle",
        f"Batching has a price: |{d['fit']['mapreduce'][1]:.0f}–{d['fit']['hive'][1]:.0f} s per batch on Hadoop, "
        f"{d['fit']['mongodb'][1]:.1f} s on MongoDB",
        "Best fit here: |MongoDB for small batches; MapReduce fastest on Hadoop; Pig and Hive the least code",
        "Everything reproducible: |every number comes from stored runs and scripts in the repository",
    ], 20)

    cp = dk.prs.core_properties
    cp.title, cp.author, cp.last_modified_by = "LogETL", "Groups 4 and 29", "Groups 4 and 29"
    cp.comments = "Built by docs/presentation/build_deck.py from the stored results"
    OUT.parent.mkdir(parents=True, exist_ok=True)
    dk.prs.save(OUT)
    print(f"wrote {OUT.relative_to(ROOT)} ({dk.n} slides)")


if __name__ == "__main__":
    build()
