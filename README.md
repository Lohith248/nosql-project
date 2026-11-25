# LogETL — Multi-Pipeline ETL and Reporting Framework for Web-Server Log Analytics

**DAS 839 – NoSQL Systems · End Semester Project**

**Groups 4 and 29**

| roll number | name |
|---|---|
| BT2024249 | Parikshith Aithal K V |
| BT2024248 | Lohith Pasumarthi |
| BT2024044 | Lakshya Jain |
| BT2024222 | Abbareddy Sahasra |

LogETL is one tool that runs the **same** ETL and the same three queries on the official NASA HTTP
web-server logs (July and August 1995). The user selects **one** execution pipeline per run:

| pipeline | where the work happens |
|---|---|
| `mongodb` | MongoDB aggregation pipelines (`pipelines/mongodb/*.json`) run inside `mongod` |
| `hive` | HiveQL scripts (`pipelines/hive/*.hql`), Hive 3 on MapReduce/YARN, ORC tables |
| `mapreduce` | hand-written Java MapReduce jobs (`pipelines/mapreduce/src/...`) on YARN |
| `pig` | Pig Latin scripts (`pipelines/pig/*.pig`), MapReduce mode on YARN |

Every pipeline reads the raw log lines in batches. It parses and cleans them, and it counts and keeps the
malformed records. It runs the three queries and loads the results into **PostgreSQL**. Each result row
carries the pipeline name, run id, batch id and time of execution. A separate **reporting module** (CLI
and web UI) reads the results back with the run metadata: pipeline, query name, runtime, batch IDs,
batch size and average batch size.

---

## 1. Architecture

```
            +-------------------------- LogETL tool (Python controller) ---------------------------+
 user  -->  |  CLI  /  interactive menu  /  web UI (Streamlit)  -> selects exactly ONE pipeline      |
            |                                                                                      |
            |  Batcher: streams the 2 official .gz files, cuts batches of N records (IDs 1..k)     |
            |      |  raw lines, byte-for-byte                                                    |
            |      v                                                                               |
            |  Engine adapter  -------->  Pig | MapReduce | Hive  (HDFS + YARN, single node)        |
            |      |                     MongoDB    (mongod, aggregation)                          |
            |      |  per batch: parse + clean + transform + keep malformed (inside the engine)    |
            |      |  then:      Q1, Q2, Q3 executed inside the engine                             |
            |      v                                                                               |
            |  Validator + loader  -->  PostgreSQL (results + run/batch/query metadata)            |
            +--------------------------------------------------------------------------------------+
                                   reporting module (CLI text / HTML, web UI)  <-- reads PostgreSQL
```

* **One specification.** `logetl/spec.py` holds the two regular expressions, the derived-field rules
  and the query definitions. The Pig, HiveQL, Java and MongoDB code embed exactly these regexes.
  `tests/test_spec_consistency.py` extracts the regexes from every pipeline and fails if any of
  them differs.
* **The engine does the work.** Python only moves raw batches in (an HDFS upload, or a MongoDB bulk
  insert of the unchanged lines) and the small result sets out. Parsing, cleaning, filtering, grouping,
  ranking and aggregation run in Pig, MapReduce, Hive or MongoDB.
* **One adapter per technology.** Every engine implements the same interface (`logetl/engines/base.py`):
  `check_ready`, `prepare`, `process_batch`, `run_query`. Switching the
  pipeline swaps only the adapter; the controller, batcher, loader, schema and reports do not change.
* **Pipeline internals:** `docs/ARCHITECTURE.md`. **Report:** `docs/report/LogETL_Report.pdf`.
  **Measurements:** `results/README.md` lists every results file and the script that writes it.

## 2. Design

### 2.1 Parsing strategy
* A record is **valid** if the whole line matches `LINE_REGEX`:
  `^(\S+) \S+ \S+ \[dd/Mon/yyyy:HH:mm:ss ±zzzz\] "(request)" (\d{3})( (bytes|-))?$`.
  Any other line is **malformed**: it is counted, stored with its raw text, and excluded from the queries.
* The request string is split by a second regex, `REQUEST_REGEX`, into method, path and protocol,
  each "wherever present". A missing part becomes NULL and the record stays valid. For example,
  `GET /ksc.html` (HTTP/0.9 style) has no protocol.
* Derived fields: `timestamp` (`yyyy-MM-dd HH:mm:ss`, local time as logged), `log_date`, `log_hour`,
  `status_code`, and `bytes_transferred`, which is 0 when the field is `-` or missing.
* One grammar everywhere. Every engine embeds the same two regexes, written in the common subset of
  `java.util.regex` and PCRE, so every engine classifies every line the same way.

### 2.2 ETL workflow (per batch, inside the engine)
| step | Pig | MapReduce | Hive | MongoDB |
|---|---|---|---|---|
| Extract | batch written to HDFS unchanged | batch written to HDFS unchanged | batch written to HDFS unchanged, added as a partition of the external table `raw_logs` | raw lines `insert_many` into a staging collection |
| Transform | `etl_batch.pig`: `REGEX_EXTRACT_ALL`, `SPLIT` valid / malformed, `STORE` | `ParseBatchJob` (map-only): regex parse, derived fields, valid / malformed outputs | `etl_batch.hql`: one multi-insert, `RLIKE` + `regexp_extract` into the ORC tables `parsed_logs`, `malformed_logs`, `batch_stats` | `etl_parse_batch.json`: `$regexFind`, `$cond`, `$toInt` into a parsed collection |
| Query | `q1/q2/q3_*.pig`: `GROUP`, nested `DISTINCT`, `ORDER`, `LIMIT` over batches 1..b | `DailyTrafficJob`, `TopResourcesJob`, `HourlyErrorsJob` over batches 1..b | `q1/q2/q3_*.hql`: `GROUP BY`, `COUNT(DISTINCT host)`, `ORDER BY … LIMIT 20` over partitions 1..b | `q1/q2/q3_*.json` aggregations over the parsed collection |
| Load | result rows validated, one PostgreSQL transaction | same | same | same |

### 2.3 Batching
* The batcher reads the two files in a fixed order and cuts batches of `N` records. Batch IDs are 1..k.
* A batch may span the file boundary. Only the last batch can be smaller than `N`, and it still counts.
* `average batch size = total records / non-empty batches`.
* Every pipeline receives identical batches, so a run is comparable across pipelines.
* **Result `batch_id`:** a result row with `batch_id = b` covers batches `1..b`. A top-20 list and
  distinct-host counts cannot be added up across batches, so results are cumulative. The final results
  have `batch_id = number of batches`. `--snapshot-every K` also stores the results after every K-th batch.
* **Runtime** runs from the first read of the input to the commit of the final results in PostgreSQL.
  Service start-up, staging cleanup, the jar build and report rendering are not timed.

### 2.4 Reporting schema (PostgreSQL, `sql/schema.sql`)
| table | one row per | key columns |
|---|---|---|
| `etl_run` | run | `run_id`, pipeline, status, batch_size, runtime_seconds, total / valid / malformed records, num_batches, avg_batch_size |
| `etl_batch` | batch of a run | (`run_id`, `batch_id`), records in the batch, valid, malformed, duration. `CHECK valid + malformed = batch_size` |
| `query_execution` | query × result watermark | (`run_id`, `query_id`, `batch_id`), query_name, duration, result_rows |
| `q1_daily_traffic` | date × status | log_date, status_code, request_count, total_bytes |
| `q2_top_resources` | rank 1..20 | resource_path, request_count, total_bytes, distinct_host_count |
| `q3_hourly_errors` | date × hour | error_request_count, total_request_count, error_rate, distinct_error_hosts |
| `malformed_record` | malformed line | raw_line |

Every result table carries `run_id`, `pipeline`, `batch_id` and `executed_at`. The `CHECK` constraints
make the database reject a run in which an engine drops a record without counting it.

### 2.5 Equivalence plan
1. **Same input:** identical batches for every pipeline (one batcher).
2. **Same grammar:** one regex pair, checked in every pipeline by `tests/test_spec_consistency.py`.
3. **Same semantics:** ties in Q2 break by path ascending; records without a path are valid but not
   ranked; the error range is status 400–599.
4. **Edge cases:** `./logetl.sh selftest` sends a 39-line fixture through every pipeline. It covers
   missing bytes, HTTP/0.9 requests, quotes inside requests, a truncated line and an empty line.
   The results must equal those of an independent plain-Python oracle (`tests/reference_oracle.py`),
   which the tests use and no pipeline imports.
5. **Full data:** `./logetl.sh verify --batch-size N --oracle` compares the stored Q1/Q2/Q3 rows of
   every pipeline with each other and with the oracle.

## 3. Repository layout

```
config/logetl.toml          configuration (input files, default batch size, connections)
logetl/                     the tool: controller, batcher, engine adapters, loader, reporting, CLI
  spec.py                   canonical grammar + query definitions (shared by all pipelines)
  engines/{pig,mapreduce,hive,mongodb}.py
pipelines/
  pig/        etl_batch.pig, q1/q2/q3 *.pig
  mongodb/    etl_parse_batch.json, q1/q2/q3 *.json  (aggregation pipelines)
  hive/       00_create_tables.hql, etl_batch.hql, q1/q2/q3 *.hql
  mapreduce/  Java sources (ParseBatchJob, DailyTrafficJob, TopResourcesJob, HourlyErrorsJob ...), build.sh
sql/schema.sql              PostgreSQL schema: results, run/batch/query metadata, reporting views
ui/app.py                   web interface (pipeline selection, live progress, reports, comparison)
setup/                      install + configure + start/stop scripts for the whole stack
tests/                      unit tests, regex-consistency test, edge-case fixture, test oracle
scripts/                    dataset profile, experiment matrix, charts, sample outputs, submission zip
results/                    measured runs, charts, sample outputs (generated, see results/README.md)
docs/                       ARCHITECTURE.md, VIVA_GUIDE.md, report/ (PDF + LaTeX source)
SUBMISSION.md               where each required Phase 2 item is
```

## 4. Software stack (tested versions)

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

## 5. One-time setup

In an **Ubuntu (WSL) terminal**, `cd` to the project folder (wherever you cloned or extracted it), then:

```bash
sudo bash setup/install_system_packages.sh   # Java 8, PostgreSQL, python venv
bash setup/install_bigdata_stack.sh          # Hadoop, Hive, Pig, MongoDB, venv
sudo bash setup/setup_postgres.sh            # DB 'logetl' + schema
bash setup/download_dataset.sh               # official files + SHA-256 check
```

`install_bigdata_stack.sh`
downloads about 1.3 GB, verifies checksums, configures the services, formats HDFS and initialises the Hive
metastore. It is idempotent.

## 6. Running

In an Ubuntu (WSL) terminal, from the project folder:

```bash
bash setup/start_services.sh            # HDFS, YARN, JobHistory, MongoDB (PostgreSQL runs as a service)
./logetl.sh status                      # all four pipelines must be READY

./logetl.sh menu                        # interactive: choose ONE pipeline + batch size, run, see report
./logetl.sh run -p hive -b 1000000 --report
./logetl.sh run -p mongodb -b 1000000 --snapshot-every 2   # also store cumulative snapshots

./logetl.sh report --latest --pipeline mongodb   # text report + HTML report in results/reports/
./logetl.sh runs                         # all runs stored in PostgreSQL
./logetl.sh verify --batch-size 1000000 --oracle  # cross-pipeline equivalence + independent oracle
```

**Web UI:** double-click `START_UI.cmd` in Windows, or run `bash ui/run_ui.sh` in Ubuntu, then open
<http://localhost:8501>. `START_UI.cmd` uses the WSL distro named `Ubuntu`. If yours has
another name (see `wsl -l`), set `LOGETL_DISTRO` to it once, for example `setx LOGETL_DISTRO Ubuntu-22.04` in PowerShell.

* **Run**: pick a pipeline and batch size, then watch progress batch by batch.
* **Reports**: browse stored runs.
* **Compare**: runtimes per pipeline and batch size, plus the equivalence check.
* **Services**: health of each component.

## 7. Verification

```bash
python -m unittest discover -s tests -t .      # 23 tests: 19 without services (framing, batching, grammar, regex consistency, config, HDFS output reading) + 4 UI pages
./logetl.sh selftest                            # 39 edge-case lines through all four pipelines vs. test oracle
./logetl.sh verify --oracle                     # full-dataset results of all pipelines vs. each other + oracle
```

`tests/reference_oracle.py` is an independent plain-Python implementation. The verification commands use
it only as a **test oracle**; no pipeline can use it.

## 8. Troubleshooting

| symptom | fix |
|---|---|
| `NOT READY ... start_services.sh` | `bash setup/start_services.sh` (services stop when WSL shuts down) |
| PostgreSQL down | `wsl -u root service postgresql start` |
| Hadoop daemons gone after closing the terminal | started with `setsid` already; check `bash setup/status_services.sh` |
| HDFS in safe mode | `hdfs dfsadmin -safemode leave` |
| out of memory | `.wslconfig`: `[wsl2] memory=10GB`, close browsers during benchmark runs |
