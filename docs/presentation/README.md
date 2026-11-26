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

The demo (section 4) covers the first five points. The speaker split (section 2) covers the rest.

## 2. Running order and speaker split

Target length 15–18 minutes. One owner per pipeline presents that pipeline's part. The owner names below
are placeholders until the team fills them in (Lohith: MongoDB).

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

## 4. Demo script

Do this once as a dry run the day before. Run the demo with **MongoDB at batch size 500,000** (about 4
minutes, 7 batches), so it fits the video; Hive takes 8+ minutes.

**Before recording (10 minutes ahead), in Ubuntu (WSL), in the project folder:**

```bash
bash setup/start_services.sh        # HDFS, YARN, MongoDB; PostgreSQL runs as a service
source setup/env.sh
./logetl.sh status                  # all four pipelines READY
```

Close browsers and other heavy programs, plug in the charger, set the terminal font large enough to read.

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
