# LogETL — Multi-Pipeline ETL and Reporting Framework for Web-Server Log Analytics

**DAS 839 – NoSQL Systems · End Semester Project · Groups 4 and 29**

![Pig](https://img.shields.io/badge/Pig-0.17-B03A7A)
![MapReduce](https://img.shields.io/badge/MapReduce-Hadoop%203.3.6-2B6CB0)
![Hive](https://img.shields.io/badge/Hive-3.1.3-B4741A)
![MongoDB](https://img.shields.io/badge/MongoDB-8.0-2F7D4F)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-14-6A4C93)
![Python](https://img.shields.io/badge/Python-3.10-555555)

| roll number | name |
|---|---|
| BT2024249 | Parikshith Aithal K V |
| BT2024248 | Lohith Pasumarthi |
| BT2024044 | Lakshya Jain |
| BT2024222 | Abbareddy Sahasra |

LogETL is **one tool** that runs the **same ETL and the same three queries** on the official NASA HTTP
web-server logs (July and August 1995) using any of **four execution pipelines**: Pig, MapReduce, Hive
or MongoDB. The user picks exactly one pipeline per run. The tool feeds the raw log lines to that engine
in batches. The engine parses, cleans and aggregates them, and the results land in **PostgreSQL** with
full run metadata. A reporting module (CLI and web UI) reads them back.

> **The engine does the work.** Python only moves raw lines in and result rows out. Every parse, filter,
> group, rank and aggregate runs inside Pig, MapReduce, Hive or MongoDB.

### Start here

| I want to … | go to |
|---|---|
| read the final report | [`docs/report/LogETL_Report.pdf`](docs/report/LogETL_Report.pdf) |
| see every result and number on one page | [`results/RESULTS.md`](results/RESULTS.md) |
| make the slides or record the video | [`docs/presentation/`](docs/presentation): starter deck, speaker script, demo script |
| use a diagram in slides or a document | [`docs/diagrams/`](docs/diagrams): PNG and SVG of every diagram below |
| read or change a pipeline | [`pipelines/`](pipelines): Pig, MapReduce, Hive, MongoDB, file by file |
| understand the tool's code | [`logetl/`](logetl), [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) |
| install and run it | [Setup](#12-setup) and [Running](#13-running) below |
| check what the submission needs | [`SUBMISSION.md`](SUBMISSION.md) |

Every folder has its own `README.md` that explains each file in it.

## Contents

1. [Architecture](#1-architecture)
2. [One run, step by step](#2-one-run-step-by-step)
3. [Batching](#3-batching)
4. [Parsing: one grammar for four engines](#4-parsing-one-grammar-for-four-engines)
5. [The four pipelines](#5-the-four-pipelines)
6. [The three queries](#6-the-three-queries)
7. [Reporting schema (PostgreSQL)](#7-reporting-schema-postgresql)
8. [Correctness: five layers of checks](#8-correctness-five-layers-of-checks)
9. [Experiments and results](#9-experiments-and-results)
10. [Repository layout](#10-repository-layout)
11. [Software stack](#11-software-stack)
12. [Setup](#12-setup) · [Running](#13-running) · [Verification](#14-verification) · [Troubleshooting](#15-troubleshooting)

---

## 1. Architecture

```mermaid
flowchart TB
    subgraph TOP["Interfaces"]
        direction LR
        U(["👤 User"]) --> IF["CLI · interactive menu · web UI<br/>choose ONE pipeline + batch size N"]
    end

    subgraph CORE["LogETL tool (Python) — identical for every pipeline"]
        direction LR
        CTRL["Controller<br/>run lifecycle · timer t0 → t1"] --> BAT["Batcher<br/>2 official .gz files → batches 1..k"]
        BAT -->|"raw lines,<br/>byte-for-byte"| ADP{{"Engine adapter<br/>check_ready · prepare<br/>process_batch · run_query"}}
    end

    subgraph HADOOP["Hadoop 3.3.6 · HDFS + YARN · single node"]
        direction LR
        PIG["🐷 Pig<br/>Pig Latin"]
        MR["⚙️ MapReduce<br/>Java jobs"]
        HIVE["🐝 Hive<br/>HiveQL · ORC"]
        PIG ~~~ MR ~~~ HIVE
    end

    subgraph MDB["MongoDB 8.0"]
        MONGO["🍃 mongod<br/>aggregation pipelines"]
    end

    subgraph OUT["Results and reporting"]
        direction LR
        VAL["Validator + loader<br/>one transaction"] --> PG[("🐘 PostgreSQL<br/>results + run / batch / query metadata")]
        PG --> REP["Reporting module<br/>text · HTML · web UI"]
    end

    TOP -->|"run request"| CORE
    CORE -->|"batch file → HDFS"| HADOOP
    CORE -->|"raw lines → insert_many"| MDB
    HADOOP -->|"Q1 · Q2 · Q3 rows"| OUT
    MDB -->|"Q1 · Q2 · Q3 rows"| OUT

    classDef pig fill:#f6e3ee,stroke:#B03A7A,color:#3d1229
    classDef mr fill:#e2ecf7,stroke:#2B6CB0,color:#11294a
    classDef hive fill:#f7ecdc,stroke:#B4741A,color:#41290a
    classDef mongo fill:#e1f0e6,stroke:#2F7D4F,color:#10301d
    classDef pg fill:#ece6f4,stroke:#6A4C93,color:#271a3a
    class PIG pig
    class MR mr
    class HIVE hive
    class MONGO mongo
    class PG,REP pg
```

**Design principles**

| principle | how it is enforced |
|---|---|
| **One adapter per technology** | every engine implements the same interface (`logetl/engines/base.py`). Switching the pipeline swaps only the adapter; the controller, batcher, loader, schema and reports never change. |
| **One specification** | `logetl/spec.py` holds the two regular expressions, the derived-field rules and the query definitions. The Pig, HiveQL, Java and MongoDB code embed exactly these regexes; `tests/test_spec_consistency.py` fails if any copy differs. |
| **Raw input only** | the two official `.gz` files are read byte-for-byte. Decompression is the only transformation outside an engine. |
| **The database guards the data** | `CHECK` constraints make PostgreSQL reject a run in which an engine drops a record without counting it. |
| **The oracle is test-only** | `tests/reference_oracle.py` is an independent plain-Python implementation, imported by the tests and `verify`, never by a pipeline. |

### Deployment (one laptop, WSL2 Ubuntu 22.04)

```mermaid
flowchart LR
    subgraph WIN["Windows 11"]
        BR["Browser<br/>localhost:8501"]
        UI_CMD["START_UI.cmd"]
    end
    subgraph WSL["WSL2 · Ubuntu 22.04 · 10 GB RAM + 16 GB swap"]
        ST["Streamlit UI :8501"]
        TOOL["LogETL tool<br/>Python 3.10 venv"]
        subgraph HDP["Hadoop 3.3.6"]
            NN["HDFS NameNode :9870<br/>DataNode"]
            RM["YARN ResourceManager :8088<br/>NodeManager · JobHistory"]
        end
        HV["Hive 3.1.3 CLI<br/>Derby metastore"]
        PG2["Pig 0.17"]
        MG[("mongod :27017")]
        PQ[("PostgreSQL :5432")]
    end
    BR --> ST
    UI_CMD --> ST
    ST --> TOOL
    TOOL --> NN
    TOOL --> RM
    TOOL --> HV
    TOOL --> PG2
    HV --> RM
    PG2 --> RM
    TOOL --> MG
    TOOL --> PQ
```

More detail (EXPLAIN plans, job graphs, per-engine internals): [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).
Full write-up with all diagrams and measurements: [`docs/report/LogETL_Report.pdf`](docs/report/LogETL_Report.pdf).

---

## 2. One run, step by step

The timed section starts at **t0**, the first read of the input, and ends at **t1**, the commit of the
final results. Service start-up, the jar build, staging cleanup and report rendering stay outside it.

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant C as Controller
    participant B as Batcher
    participant A as Engine adapter
    participant E as Engine (Pig / MR / Hive / MongoDB)
    participant P as PostgreSQL

    User->>C: run --pipeline P --batch-size N
    C->>A: check_ready() + prepare()  (not timed)
    C->>P: INSERT etl_run (status RUNNING)
    Note over C: t0 — first input read
    loop for each batch b = 1..k
        C->>B: next batch of N raw lines
        B-->>C: batch b
        C->>A: process_batch(b)
        A->>E: raw lines (HDFS file / insert_many)
        E->>E: parse · clean · derive fields · split valid / malformed
        E-->>A: batch counts (valid, malformed)
        A-->>C: batch stats
        C->>P: INSERT etl_batch
    end
    loop Q1, Q2, Q3
        C->>A: run_query(q, batches 1..k)
        A->>E: query script
        E-->>A: result rows
    end
    C->>P: validate + load results + metadata (one transaction)
    Note over C,P: t1 — final COMMIT
    C-->>User: runtime, counts, report
```

---

## 3. Batching

The statement requires the input to be processed **in batches**, with a configurable batch size, batch
IDs and the average batch size in every report. LogETL makes batching a measured experiment variable.

```mermaid
flowchart LR
    F1[["NASA_access_log_Jul95.gz"]] --> S
    F2[["NASA_access_log_Aug95.gz"]] --> S
    S["Batcher<br/>fixed file order<br/>cut every N records"] --> B1["batch 1"] & B2["batch 2"] & BD["…"] & BK["batch k<br/>(may be partial)"]
    B1 & B2 & BD & BK --> ETL["per-batch ETL<br/>inside the engine"]
    ETL --> ST[("parsed store<br/>batches 1..k")]
    ST --> Q["Q1 · Q2 · Q3<br/>over batches 1..b"]
    Q --> R["result rows<br/>batch_id = b (watermark)"]
```

| rule | detail |
|---|---|
| Batch IDs | 1..k, in input order. A batch may span the boundary between the two files. |
| Partial batch | only the last batch can be smaller than `N`, and it still counts. |
| Average batch size | `total records / non-empty batches`, stored in `etl_run.avg_batch_size`. |
| Identical input | every pipeline receives the same batches, so runs are comparable across pipelines. |
| Result `batch_id` | a result row with `batch_id = b` covers batches `1..b`. A top-20 list and distinct-host counts cannot be added across batches, so results are **cumulative watermarks**; the final results have `batch_id = k`. `--snapshot-every K` also stores the results after every K-th batch. |

**Why batch at all?** Batching bounds the memory of each step, lets a run report progress and keep
partial results, and models a log stream that arrives over time. Its price is a fixed cost per batch,
which is large on Hadoop (one YARN job per batch) and small on MongoDB. Section 9 measures it.

---

## 4. Parsing: one grammar for four engines

```mermaid
flowchart LR
    L["raw log line"] --> M{"whole line matches<br/>LINE_REGEX?"}
    M -- no --> BAD["malformed<br/>counted + raw text stored<br/>excluded from queries"]
    M -- yes --> RQ["split request string<br/>with REQUEST_REGEX"]
    RQ --> D["derive fields<br/>timestamp · log_date · log_hour<br/>status_code · bytes (‘-’ → 0)"]
    D --> OK["valid record<br/>method / path / protocol may be NULL"]
```

* `LINE_REGEX` (host, timestamp, quoted request, status, optional bytes) and `REQUEST_REGEX`
  (method, path, protocol "wherever present") live in `logetl/spec.py`, written in the common subset of
  `java.util.regex` and PCRE, so all four engines classify every line identically.
* A missing request part becomes NULL and the record stays valid: `GET /ksc.html` (HTTP/0.9 style) has
  no protocol.
* Timestamps keep the local time as logged (`yyyy-MM-dd HH:mm:ss`).

---

## 5. The four pipelines

```mermaid
flowchart LR
    subgraph PIGP["🐷 Pig"]
        direction LR
        p1["HDFS batch file"] --> p2["etl_batch.pig<br/>REGEX_EXTRACT_ALL<br/>SPLIT valid / malformed"] --> p3["q1/q2/q3 .pig<br/>GROUP · DISTINCT · ORDER · LIMIT"]
    end
    subgraph MRP["⚙️ MapReduce"]
        direction LR
        m1["HDFS batch file"] --> m2["ParseBatchJob<br/>map-only parse"] --> m3["DailyTraffic · TopResources<br/>HourlyErrors jobs"]
    end
    subgraph HIVEP["🐝 Hive"]
        direction LR
        h1["raw_logs partition<br/>(external table)"] --> h2["etl_batch.hql<br/>multi-insert into ORC"] --> h3["q1/q2/q3 .hql<br/>GROUP BY · COUNT DISTINCT"]
    end
    subgraph MONGOP["🍃 MongoDB"]
        direction LR
        g1["staging collection<br/>(raw lines)"] --> g2["etl_parse_batch.json<br/>$regexFind · $cond · $toInt"] --> g3["q1/q2/q3 .json<br/>aggregation pipelines"]
    end
    p3 & m3 & h3 & g3 --> PGX[("PostgreSQL")]

    classDef pig fill:#f6e3ee,stroke:#B03A7A,color:#3d1229
    classDef mr fill:#e2ecf7,stroke:#2B6CB0,color:#11294a
    classDef hive fill:#f7ecdc,stroke:#B4741A,color:#41290a
    classDef mongo fill:#e1f0e6,stroke:#2F7D4F,color:#10301d
    class p1,p2,p3 pig
    class m1,m2,m3 mr
    class h1,h2,h3 hive
    class g1,g2,g3 mongo
```

| step | Pig | MapReduce | Hive | MongoDB |
|---|---|---|---|---|
| **Extract** | batch written to HDFS unchanged | batch written to HDFS unchanged | batch written to HDFS unchanged, added as a partition of the external table `raw_logs` | raw lines `insert_many` into a staging collection |
| **Transform** | `etl_batch.pig`: `REGEX_EXTRACT_ALL`, `SPLIT` valid / malformed, `STORE` | `ParseBatchJob` (map-only): regex parse, derived fields, valid / malformed outputs | `etl_batch.hql`: one multi-insert, `RLIKE` + `regexp_extract` into the ORC tables `parsed_logs`, `malformed_logs`, `batch_stats` | `etl_parse_batch.json`: `$regexFind`, `$cond`, `$toInt` into a parsed collection |
| **Query** | `q1/q2/q3_*.pig`: `GROUP`, nested `DISTINCT`, `ORDER`, `LIMIT` over batches 1..b | `DailyTrafficJob`, `TopResourcesJob` (secondary sort), `HourlyErrorsJob` over batches 1..b | `q1/q2/q3_*.hql`: `GROUP BY`, `COUNT(DISTINCT host)`, `ORDER BY … LIMIT 20` over partitions 1..b | `q1/q2/q3_*.json` aggregations over the parsed collection |
| **Load** | rows validated, one PostgreSQL transaction | same | same | same |
| **Source** | [`pipelines/pig/`](pipelines/pig) | [`pipelines/mapreduce/src/`](pipelines/mapreduce/src) | [`pipelines/hive/`](pipelines/hive) | [`pipelines/mongodb/`](pipelines/mongodb) |

---

## 6. The three queries

| id | name | output (one row per) | definition |
|---|---|---|---|
| **Q1** | Daily Traffic Summary | `log_date` × `status_code` | number of requests and total bytes |
| **Q2** | Top Requested Resources | rank 1..20 | top 20 resource paths by request count (ties: path ascending), with total bytes and distinct hosts; records without a path are not ranked |
| **Q3** | Hourly Error Analysis | `log_date` × `log_hour` | requests with status 400–599, all requests, `error_rate = errors / total`, distinct hosts with ≥ 1 error |

Q2 and Q3 need **distinct** counts, which cannot be summed across batches. That is why every query runs
over all batches seen so far (the watermark in section 3), not over a single batch.

---

## 7. Reporting schema (PostgreSQL)

```mermaid
erDiagram
    etl_run ||--o{ etl_batch : "has batches"
    etl_run ||--o{ query_execution : "runs queries"
    etl_run ||--o{ q1_daily_traffic : "stores"
    etl_run ||--o{ q2_top_resources : "stores"
    etl_run ||--o{ q3_hourly_errors : "stores"
    etl_run ||--o{ malformed_record : "keeps"

    etl_run {
        bigint run_id PK
        text pipeline
        text status
        int batch_size
        float runtime_seconds
        bigint total_records
        bigint valid_records
        bigint malformed_records
        int num_batches
        numeric avg_batch_size
        text label
    }
    etl_batch {
        bigint run_id FK
        int batch_id
        int batch_size
        int valid_records
        int malformed_records
        float duration_seconds
    }
    query_execution {
        bigint run_id FK
        text query_id
        int batch_id
        text query_name
        float duration_seconds
        int result_rows
    }
    q1_daily_traffic {
        bigint run_id FK
        text pipeline
        int batch_id
        timestamptz executed_at
        date log_date
        int status_code
        bigint request_count
        bigint total_bytes
    }
    q2_top_resources {
        bigint run_id FK
        int batch_id
        int rank
        text resource_path
        bigint request_count
        bigint total_bytes
        bigint distinct_host_count
    }
    q3_hourly_errors {
        bigint run_id FK
        int batch_id
        date log_date
        smallint log_hour
        bigint error_request_count
        bigint total_request_count
        float error_rate
        bigint distinct_error_hosts
    }
    malformed_record {
        bigint run_id FK
        int batch_id
        text raw_line
    }
```

Every result table carries `run_id`, `pipeline`, `batch_id` and `executed_at`. Full DDL, constraints and
reporting views: [`sql/schema.sql`](sql/schema.sql).

---

## 8. Correctness: five layers of checks

```mermaid
flowchart TB
    subgraph R1["Built in by design"]
        direction LR
        A["1 · Same input<br/>one batcher, identical batches<br/>for every pipeline"] --> B["2 · Same grammar<br/>regex copies checked by<br/>test_spec_consistency.py"] --> C["3 · Same semantics<br/>Q2 ties by path · errors 400–599<br/>NULL path not ranked"]
    end
    subgraph R2["Checked on every result"]
        direction LR
        D["4 · Edge cases<br/>./logetl.sh selftest: 39-line fixture<br/>through all four pipelines = oracle"] --> E["5 · Full data<br/>./logetl.sh verify --oracle:<br/>every stored run = oracle"] --> OKV(["✅ all four pipelines<br/>equivalent at every batch size"])
    end
    R1 --> R2
```

The fixture covers missing bytes, HTTP/0.9 requests, quotes inside requests, a truncated line and an
empty line. Evidence: [`results/selftest.txt`](results/selftest.txt),
[`results/sample_outputs/verify.txt`](results/sample_outputs/verify.txt) and
[`results/sample_outputs/verify_all_runs.txt`](results/sample_outputs/verify_all_runs.txt) (every
successful full-data run against the test oracle).

---

## 9. Experiments and results

**Matrix:** 4 pipelines × 4 batch sizes (1,000,000 · 500,000 · 250,000 · 100,000) × 3 repetitions = 48
timed runs on the full dataset. Method: AC power, best-performance mode, page cache dropped before each
run, one run at a time on an otherwise idle machine, peak memory and swap recorded per run
([`conditions.csv`](results/experiments/conditions.csv)).

<p align="center">
  <img src="results/experiments/runtime_vs_batch_size.png" alt="Runtime against batch size for the four pipelines" width="720">
</p>

<p align="center">
  <img src="results/experiments/runtime_breakdown.png" alt="Runtime split into ETL, queries and load at batch size 500,000" width="720">
</p>

**All the numbers** (runtimes with min–max, cost per batch, time breakdown, query times, what the queries
found) are in [`results/RESULTS.md`](results/RESULTS.md), generated by `python scripts/make_results_summary.py`.
The charts are regenerated by `python scripts/plot_experiments.py` from the runs stored in PostgreSQL.

**What the measurements show**

* **The Hadoop pipelines pay per batch.** Each batch starts at least one YARN job, so MapReduce, Pig and
  Hive slow down steadily as the batch size falls and the number of batches grows.
* **MongoDB stays flat.** A batch is one `insert_many` plus one aggregation inside a running server, so
  its runtime barely changes between 4 and 35 batches, and it is clearly the fastest at small batches.
* **MapReduce < Pig < Hive** at every batch size: hand-written jobs avoid the compilers' extra stages.
  At the largest batches MapReduce and MongoDB overlap, so no winner is claimed there.
* **Queries:** MongoDB answers Q1 and Q3 in seconds; on Hadoop every query is at least one YARN job.

More charts: [`seconds_per_batch.png`](results/experiments/seconds_per_batch.png),
[`query_times.png`](results/experiments/query_times.png). Sample result tables, full reports and a
database dump: [`results/sample_outputs/`](results/sample_outputs). Every results file and the script
that writes it: [`results/README.md`](results/README.md).

---

## 10. Repository layout

```
data/raw/                   the two official NASA log files (.gz, unchanged) + their checksums
config/logetl.toml          configuration (input files, default batch size, connections)
logetl/                     the tool: controller, batcher, engine adapters, loader, reporting, CLI
  spec.py                   canonical grammar + query definitions (shared by all pipelines)
  engines/                  base.py (adapter interface), pig.py, mapreduce.py, hive.py, mongodb.py
pipelines/
  pig/                      etl_batch.pig, q1/q2/q3 *.pig
  mapreduce/                Java sources (ParseBatchJob, DailyTrafficJob, TopResourcesJob, HourlyErrorsJob …), build.sh
  hive/                     00_create_tables.hql, etl_batch.hql, q1/q2/q3 *.hql
  mongodb/                  etl_parse_batch.json, q1/q2/q3 *.json (aggregation pipelines)
sql/schema.sql              PostgreSQL schema: results, run / batch / query metadata, reporting views
ui/                         Streamlit web interface
setup/                      install, configure, start and stop scripts for the whole stack
tests/                      unit tests, regex-consistency test, edge-case fixture, test oracle
scripts/                    dataset profile, experiment matrix, charts, sample outputs, submission zip
results/                    RESULTS.md (all numbers), experiment charts, query-result charts, sample outputs
docs/
  report/                   final report PDF + LaTeX source + number generator
  diagrams/                 the README diagrams as .mmd, PNG and SVG
  presentation/             slide deck, speaker script, demo script, video checklist
  ARCHITECTURE.md           engine internals in depth
SUBMISSION.md               where each required submission item is
```

## 11. Software stack

| component | version | notes |
|---|---|---|
| OS | Windows 11 + WSL2 Ubuntu 22.04.5 LTS | 10 GB RAM + 16 GB swap for WSL (`.wslconfig`); setup scripts support Ubuntu 22.04 and later |
| Java | OpenJDK 1.8.0 | required by Hive 3 / Pig 0.17 |
| Hadoop | 3.3.6 | HDFS + YARN, pseudo-distributed (single node) |
| Hive | 3.1.3 | MapReduce execution engine, embedded Derby metastore |
| Pig | 0.17.0 | MapReduce mode |
| MongoDB | 8.0.16 | WiredTiger, 1 GB cache |
| PostgreSQL | 14 | result store |
| Python | 3.10 | psycopg 3, pymongo, pandas, streamlit |

## 12. Setup

In an **Ubuntu (WSL) terminal**, `cd` to the project folder, then:

```bash
sudo bash setup/install_system_packages.sh   # Java 8, PostgreSQL, python venv
bash setup/install_bigdata_stack.sh          # Hadoop, Hive, Pig, MongoDB, venv
sudo bash setup/setup_postgres.sh            # DB 'logetl' + schema
bash setup/download_dataset.sh               # checks data/raw/*.gz (downloads only if missing)
```

`install_bigdata_stack.sh` downloads about 1.3 GB, verifies checksums, configures the services, formats
HDFS and initialises the Hive metastore. It is idempotent.

## 13. Running

```bash
bash setup/start_services.sh            # HDFS, YARN, JobHistory, MongoDB (PostgreSQL runs as a service)
./logetl.sh status                      # all four pipelines must be READY

./logetl.sh menu                        # interactive: choose ONE pipeline + batch size, run, see report
./logetl.sh run -p hive -b 1000000 --report
./logetl.sh run -p mongodb -b 1000000 --snapshot-every 2   # also store cumulative snapshots

./logetl.sh report --latest --pipeline mongodb   # text report + HTML report in results/reports/
./logetl.sh runs                                 # all runs stored in PostgreSQL
./logetl.sh verify --batch-size 1000000 --oracle # cross-pipeline equivalence + independent oracle
```

**Web UI:** double-click `START_UI.cmd` in Windows, or run `bash ui/run_ui.sh` in Ubuntu, then open
<http://localhost:8501>. `START_UI.cmd` uses the WSL distro named `Ubuntu`; if yours has another name
(see `wsl -l`), set `LOGETL_DISTRO` once, for example `setx LOGETL_DISTRO Ubuntu-22.04` in PowerShell.
The UI has six pages: Overview, Run (all four pipelines, live progress), Results, Engines, Compare and System; see [`ui/README.md`](ui/README.md). `APP=ui/app.py bash ui/run_ui.sh` starts the smaller Phase 1 UI.

## 14. Verification

```bash
python -m unittest tests.test_batcher_and_oracle tests.test_spec_consistency tests.test_config tests.test_hdfs_lines   # no services needed
python -m unittest tests.test_ui_smoke tests.test_ui_full_smoke   # UI pages render (PostgreSQL up)
./logetl.sh selftest                                              # 39 edge-case lines through all four pipelines vs. test oracle
./logetl.sh verify --oracle                                       # full-dataset results of all pipelines vs. each other + oracle
```

## 15. Troubleshooting

| symptom | fix |
|---|---|
| `NOT READY ... start_services.sh` | `bash setup/start_services.sh` (services stop when WSL shuts down) |
| PostgreSQL down | `wsl -u root service postgresql start` |
| Hadoop daemons gone after closing the terminal | started with `setsid` already; check `bash setup/status_services.sh` |
| HDFS in safe mode | `hdfs dfsadmin -safemode leave` |
| out of memory | `.wslconfig`: `[wsl2] memory=10GB`; close browsers during benchmark runs |

---

<sub>Dataset: NASA Kennedy Space Center WWW server logs, July and August 1995, from the
[Internet Traffic Archive](https://ita.ee.lbl.gov/html/contrib/NASA-HTTP.html); the two official files are in
`data/raw/`, byte-for-byte as published (SHA-256 in `data/raw/README.md`).</sub>
