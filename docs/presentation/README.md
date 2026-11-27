# Presentation and video kit

Everything needed to make the Phase 2 slides and record the video, without asking anyone where a number
or a picture comes from.

| file | what it is |
|---|---|
| [`LogETL_Slides.pptx`](LogETL_Slides.pptx) | **starter deck, 20 slides, 16:9**, with a speaker script in the notes of every slide. Open it in PowerPoint or upload it to Google Slides and restyle freely. |
| [`build_deck.py`](build_deck.py) | rebuilds the deck from the stored results, the diagrams and the pipeline code: `python docs/presentation/build_deck.py` |
| [`../diagrams/`](../diagrams) | the 8 architecture diagrams as PNG (slides) and SVG (print); regenerate with `python docs/diagrams/export_diagrams.py` |
| [`../../results/RESULTS.md`](../../results/RESULTS.md) | **every number** of the project in one page, generated from the stored runs |
| [`../../results/experiments/`](../../results/experiments) | runtime charts (PNG) |
| [`../../results/insights/`](../../results/insights) | charts of the query answers (traffic per day, top 20, error rate per hour) |
| [`../report/LogETL_Report.pdf`](../report/LogETL_Report.pdf) | the written report; same story in more depth |

**Rule for slides:** take numbers only from `results/RESULTS.md` (or rebuild the deck). Never type a
runtime from memory; the examiners can check every number against the repository.

---

## 1. What the statement requires from the video

From `docs/project_statement.pdf`, Phase 2:

- [ ] a **live demonstration** of the tool, not only slides or screenshots
- [ ] the interface for **pipeline selection**
- [ ] the **execution of at least one run**
- [ ] **generation of results** and their **storage in PostgreSQL**
- [ ] the **reporting output with runtime and batch statistics**
- [ ] **all members present**, **webcams on**, **names visible**, everyone speaking
- [ ] the work and the contribution of each member clearly visible

The app-led plan (section 2) covers all of them: the live run in tab A is the demo.

## 2. Recommended format: present from the app

Present the video **from the web UI** (`ui/app_full.py`, the default UI), not from slides. The app has one
page for every part of the story, every number on it is read live from PostgreSQL, and the live run is the
demo the statement asks for. Use only three slides: title and team, contributions, takeaways
(slides 1, 19 and 20 of the deck).

Open **two browser tabs** on <http://localhost:8501>:

- **Tab A, the live run.** Start it right after the introduction and leave the tab alone: closing or
  reloading it stops the run. Hive at batch size 1,000,000 takes about 7 to 8 minutes, enough to cover
  speakers 1 and 2. If time is short, use MongoDB at 1,000,000 (about 4 minutes).
- **Tab B, everything else.** All speakers present from here while the run continues in tab A.

Owner names are placeholders until the team fills them in (Lohith: Hive).

| # | speaker | tab and page | what to show | time |
|---|---|---|---|---|
| 0 | all | slide 1 | names and roles, one sentence each | 0:45 |
| 1 | Pig owner | B · **Overview** | the task, the dataset numbers, "How one run works" (the batcher only cuts lines; the engine does all the work), the three queries | 2:00 |
| – | Pig owner | A · **Run** | choose **Hive**, batch size **1,000,000**, start. Point at "What will happen": 4 batches, average batch size, expected time | 0:45 |
| 1 | Pig owner | B · **Engines → Pig** | the data flow, `REGEX_EXTRACT_ALL` and `SPLIT` in the ETL code, Q2 in Pig Latin, measured cost per batch | 1:30 |
| 2 | MapReduce owner | B · **Overview → "One grammar"** | the regex, the first July line split into fields, the one malformed line | 1:00 |
| 2 | MapReduce owner | B · **Run** (do not press Run) | click the batch sizes 100k → 1M: batches 35 → 4, average batch size; batch IDs 1..k; results with batch_id k cover batches 1..k | 1:00 |
| 2 | MapReduce owner | B · **Engines → MapReduce** | map-only `ParseBatchJob`, combiner, Q2 as two chained jobs with secondary sort, the "Code lines" card (most code of the four) | 1:30 |
| 3 | Hive owner | A · **Run** (the run has finished by now) | the stage bar, the batch timings chart, **"Stored in PostgreSQL for this run"** (rows per table), this run vs the stored runs, then the report: runtime, batch size, batches, average batch size, Q1/Q2/Q3 with metadata | 2:00 |
| 3 | Hive owner | B · **Engines → Hive** | `raw_logs` partitions, the multi-insert into ORC, Q2 as plain SQL, why Hive pays the most per batch | 1:30 |
| 3 | Hive owner | B · **Compare → 4** | all four engines return identical rows; all stored runs equal the oracle | 0:45 |
| 4 | MongoDB owner | B · **Engines → MongoDB** | `$regexFind`, `$merge`, no job per batch | 1:15 |
| 4 | MongoDB owner | B · **Compare → 1, 2, 3** | runtime vs batch size (MongoDB flat, Hive steep), head to head **Hive vs MongoDB** with the reasons, where the time goes | 2:30 |
| 4 | MongoDB owner | B · **Results** | the findings sentence above each query (busiest day, top resource, worst error hour) | 1:00 |
| – | all | slides 19, 20 | contributions, takeaways | 1:15 |

That is about 19 minutes. Rehearse once with a timer; cut the Results page first if it runs long.

**Plan B (slides).** The deck still works as the main medium, followed by a separate demo on the app
(Run page, one run, the report, Compare → 4). Its running order:


Target length 15–18 minutes. One owner per pipeline presents that pipeline's part. The owner names below
are placeholders until the team fills them in (Lohith: Hive).

| # | slide | speaker | time | picture on the slide |
|---|---|---|---|---|
| 1 | Title, team | all, one by one | 0:30 | – |
| 2 | The task | opener | 0:45 | – |
| 3 | The data | opener | 0:45 | dataset tables (generated) |
| 4 | Architecture | architecture owner | 1:30 | `diagrams/01_architecture.png` |
| 5 | One run, step by step | architecture owner | 0:45 | `diagrams/03_run_sequence.png` |
| 6 | Parsing | Pig owner | 1:00 | `diagrams/05_parsing.png` |
| 7 | Batching | MapReduce owner | 1:15 | `diagrams/04_batching.png` |
| 8 | The four pipelines | each owner, one sentence | 1:30 | `diagrams/06_pipelines.png` |
| 9 | Q2 in four languages | each owner reads own box | 1:00 | code from `pipelines/` |
| 10 | Reporting schema | Hive owner | 1:00 | `diagrams/07_schema.png` |
| 11 | Correctness | MongoDB owner | 1:00 | `diagrams/08_correctness.png` |
| 12 | Experiment set-up | experiments owner | 0:45 | – |
| 13 | Runtime vs batch size | experiments owner | 1:30 | `experiments/runtime_vs_batch_size.png` |
| 14 | Cost of one batch | experiments owner | 1:15 | `experiments/seconds_per_batch.png` |
| 15 | Where the time goes | experiments owner | 0:45 | `experiments/runtime_breakdown.png`, `query_times.png` |
| 16 | What the queries found | query owner | 1:00 | `insights/*.png` |
| 17 | Comparison | closer | 1:30 | table (generated) |
| 18 | **Live demo** | demo owner | 3:00–4:00 | screen share |
| 19 | Team and contributions | all | 0:30 | fill in the contribution column |
| 20 | Takeaways | closer | 0:45 | – |

The full speaker script is in the notes of each slide (PowerPoint: View → Notes). The script states the
facts; say them in your own words.

## 3. The story in one paragraph

The statement asks for one tool, not four scripts. We kept everything identical except the engine: one
batcher, one grammar embedded in all four languages, one schema, one loader, one oracle. That makes the
comparison fair, and it lets us prove correctness: every full-data run of every pipeline returns exactly the
rows of an independent oracle. With correctness settled, the experiment isolates the engine. The finding is
that batching has a price that depends on the engine: on Hadoop every batch starts YARN jobs, about 20–40
seconds each, so runtime grows with the number of batches; MongoDB processes a batch inside a running
server for under a second, so its runtime stays flat. Pig and Hive need far less code than MapReduce, which
in return is the fastest Hadoop engine.

## 4. Demo checklist (app-led)

Do one full dry run the day before, with the same pipeline and batch size.

**Before recording (10 minutes ahead), in Ubuntu (WSL), in the project folder:**

```bash
bash setup/start_services.sh        # HDFS, YARN, MongoDB; PostgreSQL runs as a service
source setup/env.sh
./logetl.sh status                  # all four pipelines READY
bash ui/run_ui.sh                   # or double-click START_UI.cmd in Windows
```

Then open <http://localhost:8501/?page=System> and press **Check the four engines**: all four READY.
Close other heavy programs, plug in the charger, zoom the browser to 110–125 % so text is readable.

**Useful deep links** (paste into tab B):

| link | opens |
|---|---|
| `http://localhost:8501/?page=Overview` | the opening page |
| `http://localhost:8501/?page=Engines&engine=hive` | one engine (`pig`, `mapreduce`, `hive`, `mongodb`) |
| `http://localhost:8501/?page=Compare` | the comparison |
| `http://localhost:8501/?page=Results&run=<id>` | the report of one stored run |

**If the live run fails on camera:** say so, open **Results** with the latest stored Hive run (same report,
same metadata), and run `./logetl.sh status` in a terminal. Do not cut the failure; restart the services
with `bash setup/start_services.sh` and start the run again if there is time.

**Command-line alternative** (also fine for the statement): the steps below show the same thing in a terminal.

**On camera:**

| step | do | say |
|---|---|---|
| 1 | `./logetl.sh status` | "All four engines are up; the tool checks each one before a run." |
| 2 | open <http://localhost:8501> (`bash ui/run_ui.sh`, or `START_UI.cmd` on Windows) | "This is the interface: the user picks exactly one pipeline and a batch size." |
| 3 | choose **mongodb**, batch size **500000**, start | "The batcher reads the two raw .gz files and cuts batches; you can see batch IDs 1, 2, 3 … complete." |
| 4 | wait for the run to finish | while waiting, explain that the engine does the parsing and that the timer runs from the first read to the final commit |
| 5 | show the report in the UI, or `./logetl.sh report --latest --pipeline mongodb` | point at: pipeline, query names, **runtime**, **batch IDs**, **batch size**, **average batch size**, Q1/Q2/Q3 rows |
| 6 | `psql "host=127.0.0.1 dbname=logetl user=logetl password=logetl" -c "SELECT run_id, pipeline, batch_size, num_batches, avg_batch_size, runtime_seconds FROM etl_run ORDER BY run_id DESC LIMIT 3;"` | "The results and the metadata are stored in PostgreSQL." |
| 7 | same with `SELECT rank, resource_path, request_count, distinct_host_count FROM q2_top_resources WHERE run_id = <id> ORDER BY rank LIMIT 5;` | "Every result row carries the pipeline, run id, batch id and execution time." |
| 8 | `./logetl.sh verify --batch-size 500000 --oracle` | "Switching the backend keeps the same outputs: the stored runs of all four pipelines are compared with each other and with the oracle." |

If something fails on camera, keep the terminal visible and run `./logetl.sh status`; restart the
services with `bash setup/start_services.sh`.

## 5. Recording checklist

- [ ] every member's webcam on, with their name shown (meeting display name or a caption)
- [ ] each member speaks for their own part; nobody presents alone
- [ ] slides at 16:9, readable on a laptop screen; terminal font at least 16 pt
- [ ] the demo is live: the run starts and finishes on camera
- [ ] the report and PostgreSQL rows are visible on screen
- [ ] contributions slide filled in (same text as the report, section 11)
- [ ] repository link on the last slide: <https://github.com/Lohith248/nosql-project>

## 6. Questions to be ready for

| question | short answer | where |
|---|---|---|
| Why does everyone batch? Why did you? | The statement requires batch processing, batch IDs and the average batch size. We also measured what it costs per engine: the fixed cost per batch is the main finding. | `RESULTS.md` §4, report §4 |
| Doesn't the Python batcher do part of the work? | It only cuts raw lines into groups of N without reading their content. Parsing, cleaning and all aggregation run inside the engine. | report §3, `logetl/batcher.py` |
| Why are results cumulative per batch? | Top 20 lists and distinct host counts cannot be added across batches; the result with batch_id b covers batches 1..b. | README §3 |
| How do you know the four pipelines agree? | One grammar in all engines (tested), a 39-line edge-case selftest, and `verify --oracle` on every full-data run: all equal. | README §8 |
| Why is MongoDB flat? | A batch is one insert plus one aggregation inside a running server; on Hadoop each batch starts YARN jobs. | `RESULTS.md` §4 |
| Why is Hive the slowest? | Each step is a new Hive session that compiles and plans its query and starts YARN jobs. | report §9 |
| What is the one malformed line? | The last line of the July file is truncated (`alyssa.p`). It is counted and stored, not dropped. | `results/dataset_profile.json` |
| How is runtime measured? | From the first read of the input to the commit of the final results in PostgreSQL; setup and report rendering are excluded. | README §2 |
| Why `(?s)` and `\z` in the regex? | Java (Pig, Hive, MapReduce) and PCRE (MongoDB) treat `.` and `$` differently around line-break characters; with `(?s)` and `\z` both match every line the same way. | `logetl/spec.py` |
| Why are timestamps in `-0400` and not UTC? | We keep the server's local time as logged, so dates and hours match the log; every record has the same zone. | report §2 |
| Why is `error_rate` identical in every engine? | Every engine divides two counts as an IEEE-754 double, and `verify` compares the stored values exactly. | `q3_hourly_errors.*` |

### Per pipeline (the member who presents it)

| pipeline | question | short answer | where |
|---|---|---|---|
| MongoDB | How do you count distinct hosts? | Two `$group` stages: first by (path, host), then by path; the number of first-stage groups is the number of distinct hosts. No `$addToSet` array per path. | `ARCHITECTURE.md` §1.2 |
| MongoDB | Why a staging collection? | An aggregation can only read a collection, so the raw lines are inserted unchanged, parsed once with `$merge` into the run's parsed collection, then the staging collection is dropped. | §1.1 |
| Hive | Why a one-column raw table with `RegexSerDe '(?s)(.*)'`? | Hive's default text format splits on the byte `0x01`, which 7 real lines contain; one column keeps every line whole, as in the other engines. | §2.1 |
| Hive | Why is the regex written 13 times? | HiveQL has no "match once, return all groups" function, so `RLIKE` plus one `regexp_extract` per field each repeat it; the consistency test checks all 13. | §2.4 |
| Hive | What does Hive run on YARN? | `EXPLAIN`: one job per ETL batch, one for Q1, two for Q2 (aggregate, then sort and limit), one for Q3; 8 jobs at 4 batches. | §2.3, `results/phase1/hive_explain.txt` |
| MapReduce | Distinct hosts without running out of memory? | Secondary sort: key `group<TAB>host`, partitioned and grouped by the group only (`CompositeKey`), so a reducer sees the hosts in order and counts changes. | §3.2 |
| MapReduce | How is the top 20 found? | A second job: every mapper keeps a local top 20, one reducer merges them, ties broken by path ascending. | §3.2 |
| Pig | How are malformed lines separated? | `REGEX_EXTRACT_ALL` returns a NULL tuple when the line does not match; `SPLIT` sends those to the malformed output. | §4.1 |
| Pig | Why is Pig faster than Hive here? | Both compile to MapReduce jobs. Hive also opens a metastore session for every step and evaluates the regex 13 times per line; Pig matches it once. The measured cost per extra batch is lower for Pig. | §4.2, `results/RESULTS.md` §4 |
