# LogETL — Pipeline Architecture (Phase 1: MongoDB + Hive)

`README.md` describes the whole tool: the interface, controller, batcher, reporting, schema and the
equivalence plan. This document goes one level deeper into the two pipelines demonstrated in Phase 1,
**MongoDB** and **Hive**. The hand-written **MapReduce** pipeline is implemented too (section 4) and is
presented with Pig in Phase 2.

## 0. The common frame (same for every pipeline)

```
 CLI / menu / web UI ── selects ONE pipeline + batch size N
          │
          ▼
 Controller (logetl/controller.py) ── t0 = first read of the input
          │
          ├─ Batcher: NASA_access_log_Jul95.gz, then Aug95.gz, raw bytes ── batches of N lines, ids 1..k
          │
          ├─ Engine adapter (logetl/engines/base.py)
          │     check_ready()  prepare(run)  process_batch(run, batch)  run_query(run, Qx, watermark b)
          │        └── MongoDB adapter │ Hive adapter │ MapReduce adapter │ (Pig in Phase 2)
          │
          ├─ Validator + loader ── one PostgreSQL transaction per result set (checks counts and columns)
          ▼
 PostgreSQL: etl_run, etl_batch, query_execution, q1/q2/q3 tables, malformed_record ── t1 = final commit
          ▲
 Reporting module (CLI text, HTML, web UI) reads results + run metadata
```

Each adapter receives the same raw batches and must return the same Q1/Q2/Q3 rows. Python never parses
a log line: it only ships raw bytes in and result rows out.

**Dataset in numbers:** 3,461,613 records in the two files; 1 malformed.
With N = 1,000,000 the batches are 1,000,000 / 1,000,000 / 1,000,000 / 461,613: 4 batches, average
batch size 3,461,613 / 4 = 865,403.25.

## 1. MongoDB pipeline

**Technology:** MongoDB 8.0.16 (WiredTiger, 1 GB cache) on `127.0.0.1:27017`. The ETL and queries are
aggregation pipelines in `pipelines/mongodb/*.json`, run inside `mongod`.

### 1.1 Data flow

```
 batch b (raw bytes)
   │  Python: insert_many  {_id, batch_id: b, raw: "<line>"}  → collection <run>_stage    (unchanged lines)
   ▼
 etl_parse_batch.json   (runs on <run>_stage, inside mongod)
   $project      m = $regexFind(raw, LINE_REGEX)              ── same regex as logetl/spec.py
   $replaceWith  $cond: no match → {is_valid: false, raw}
                        match    → {is_valid: true, host, timestamp, log_date, log_hour,
                                    http_method, resource_path, protocol_version (REQUEST_REGEX),
                                    status_code ($toInt), bytes_transferred ("-" or missing → 0)}
   $merge        into <run>_parsed  (on _id)       index {batch_id, is_valid}
   │  stage dropped; adapter counts valid / malformed of batch b → etl_batch row
   ▼
 Query pipelines on <run>_parsed, filter {batch_id ≤ b, is_valid: true}
   Q1  $group (log_date, status_code) → count, sum bytes → $sort
   Q2  $match path ≠ null → $group (path, host) → $group (path): count, bytes, hosts = number of groups
       → $sort (count desc, path asc) → $limit 20
   Q3  $group (date, hour, host): total, errors → $group (date, hour): totals, errors,
       distinct_error_hosts = hosts with errors > 0 → error_rate = errors / total → $sort
   → Python reads the cursor → PostgreSQL
```

### 1.2 Design choices

- **Two-level `$group` for distinct counts.** The first `$group` makes one document per (group, host);
  the second counts those documents. This is the same idea as the MapReduce secondary sort, and it avoids
  building an `$addToSet` array of every host per group.
- **Staging collection per batch.** The raw batch is parsed once with `$merge` into one parsed
  collection, so later batches and every watermark query reuse it. `allowDiskUse` lets large groups
  spill to disk.
- **Everything runs in one server process.** There are no job start-ups, so Q1 and Q3 take 2–3 s,
  against about 25 s per MapReduce job.

## 2. Hive pipeline

**Technology:** Apache Hive 3.1.3 on the same Hadoop 3.3.6 cluster (HDFS + YARN, one node), execution
engine `mr` (classic MapReduce), embedded Derby metastore. The ETL and queries are HiveQL scripts in
`pipelines/hive/*.hql`; the adapter (`logetl/engines/hive.py`) runs each one with `hive -S -f`, passing
the run tag, batch id and paths as `--hivevar`s.

### 2.1 Tables (`00_create_tables.hql`, run in `prepare`, not timed)

| table | kind | columns | partitioned by |
|---|---|---|---|
| `raw_logs` | **external**, TEXTFILE, `RegexSerDe` with `(?s)(.*)` | `line` (the whole raw line) | `run_tag`, `batch_id` |
| `parsed_logs` | managed, **ORC** | host, ts, log_date, log_hour, http_method, resource_path, protocol_version, status_code, bytes_transferred | `run_tag`, `batch_id` |
| `malformed_logs` | managed, ORC | `line` | `run_tag`, `batch_id` |
| `batch_stats` | managed, ORC | total, valid, malformed records | `run_tag`, `batch_id` |

- `raw_logs` is **external**: Hive only records in the metastore where the batch files are; it never
  copies or rewrites them, so the engine reads the exact bytes Python staged.
- The **RegexSerDe** maps the whole line to one column. The default `LazySimpleSerDe` splits on the
  `\001` byte, which occurs in 7 records of the official dataset, and would truncate those lines.
- One **partition per batch** means a batch is added with one metastore call, and a query over
  batches 1..b reads exactly those partitions (partition pruning, visible as the `batch_id <= b` filter).
- **ORC** is columnar: Q1 reads 3 of the 9 columns, Q2 and Q3 read 3–4.

### 2.2 Data flow

```
 batch b (raw bytes)
   │  Python: HDFS create  /logetl/hive/<run>/raw/batch_0000b/batch.log    (unchanged bytes)
   ▼
 etl_batch.hql   (one `hive` session per batch)
   ALTER TABLE raw_logs ADD PARTITION (run_tag, batch_id=b) LOCATION '<that directory>'   ── metastore only
   FROM ( line RLIKE LINE_REGEX AS ok,
          regexp_extract(line, LINE_REGEX, 1..9),            ── same regex as logetl/spec.py
          regexp_extract(request, REQUEST_REGEX, 1..3) )     ── method / path / protocol, '' → NULL
   INSERT OVERWRITE parsed_logs    PARTITION (b)  SELECT … WHERE ok        ts, log_date, log_hour, bytes '-' → 0
   INSERT OVERWRITE malformed_logs PARTITION (b)  SELECT line WHERE NOT ok
   INSERT OVERWRITE batch_stats    PARTITION (b)  SELECT COUNT(*), SUM(ok), SUM(NOT ok)
   SELECT 'LOGETL_STATS' … ; SELECT 'LOGETL_MALFORMED' … LIMIT n      ── read by the adapter → etl_batch row
   ▼
 q1/q2/q3_*.hql over parsed_logs WHERE run_tag = <run> AND batch_id <= b
   INSERT OVERWRITE DIRECTORY '/logetl/hive/<run>/out/upto_batch_0000b/qX'  (tab-separated)
   → Python reads the small result → PostgreSQL
```

### 2.3 What Hive turns this into (EXPLAIN, and the YARN application list)

`EXPLAIN` on the four statements (generated by `scripts/phase1_results.sh` into
`results/phase1/hive_explain.txt`) shows the plan Hive compiles. The YARN application list of a run
shows the same jobs.

| statement | MapReduce jobs | map side | shuffle key → reduce side |
|---|---|---|---|
| ETL multi-insert | **1** | one scan of the raw partition; `RLIKE` + `regexp_extract`; rows with `ok` written straight to `parsed_logs`, the others to `malformed_logs` (map-side file outputs); partial `count/sum` (hash aggregation) | no key → 1 reducer merges the partial counts → `batch_stats` |
| Q1 daily traffic | **1** | hash aggregation (a combiner) on `(log_date, status_code)` | `(log_date, status_code)` → final `count`, `sum(bytes)` |
| Q2 top resources | **2** | job 1: hash aggregation on `(resource_path, host)` | job 1: sorted by `(path, host)`, grouped by path → `count`, `sum`, `count(DISTINCT host)`; job 2: one reducer sorts by `count desc, path asc` and keeps `LIMIT 20` |
| Q3 hourly errors | **1** | hash aggregation on `(date, hour, error host)` | sorted by `(date, hour, host)`, grouped by `(date, hour)` → errors, total, distinct error hosts |

After each insert, Hive also runs non-MapReduce stages: a conditional merge of small files, the move of
the output into the partition, and basic statistics. The two `SELECT … LIMIT` lines that report the
counts run as fetch tasks without a job.

**A run with 4 batches launches 8 YARN jobs** (4 ETL + 1 + 2 + 1), the same number as the hand-written
MapReduce pipeline. The plans also show that Hive picks the same strategies we wrote by hand in Java:
a map-side combiner, and `COUNT(DISTINCT host)` done by putting `host` into the sort key (a secondary
sort), not by holding a set of hosts in memory.

### 2.4 Design choices

- **One multi-insert per batch.** `FROM (…) INSERT … INSERT … INSERT …` parses each line once and fills
  three tables in a single job, instead of three scans.
- **The regex is written out once per extracted group** (1 `RLIKE` + 9 + 3 `regexp_extract` calls,
  13 copies, all checked by `tests/test_spec_consistency.py`). HiveQL has no "match once, return every
  group" function for strings, so the copies are the price of staying inside Hive.
- **One CLI session per batch and per query.** Each `hive` invocation starts a JVM and opens the Derby
  metastore before its job is submitted. That fixed cost repeats 7 times per run at N = 1,000,000
  (4 batches + 3 queries) and is part of the measured runtime. HiveServer2 would remove it, but it is
  out of scope (`PLAN.md`); the cost is reported, not hidden.
- **Derby metastore.** Embedded and single-user, which is enough because only one run happens at a time
  (the controller holds a run lock).

## 3. MongoDB vs Hive at a glance

| | MongoDB | Hive |
|---|---|---|
| programming model | aggregation stages (JSON), run inside one server process | SQL; Hive compiles it to MapReduce jobs on YARN |
| raw batch | documents in a staging collection | files in HDFS, one partition of an external table |
| parsed data | one collection + index on `{batch_id, is_valid}` | one ORC table, one partition per batch |
| malformed records | `is_valid: false` documents with the raw line | `malformed_logs` partition |
| distinct count | two `$group` stages | `COUNT(DISTINCT host)`; Hive sorts by `(group, host)` |
| top 20 | `$sort` + `$limit` | `ORDER BY … LIMIT 20` (a second job, one reducer) |
| fixed cost per step | none | a `hive` session (JVM + metastore) plus a YARN job, 7 sessions and 8 jobs per run |
| Phase 1 runtime at N = 1,000,000 | stored runs: `results/phase1/summary.txt` | stored runs: `results/phase1/summary.txt` |

## 4. MapReduce pipeline (implemented; presented in Phase 2)

**Technology:** Hadoop 3.3.6, HDFS + YARN on one node, Java 8 jobs in `pipelines/mapreduce/src/.../mr/`
(8 classes, about 750 lines), packed into `logetl-mr.jar` before the timed section starts.

### 4.1 Data flow

```
 batch b (raw bytes)
   │  Python: HDFS create  /logetl/mapreduce/<run>/raw/batch_0000b/batch.log    (unchanged bytes)
   ▼
 ParseBatchJob  (map-only, 0 reducers)                         one job per batch
   map(line):  LogRecordParser.parse(line)  ── LINE_REGEX + REQUEST_REGEX (same as logetl/spec.py)
      valid     → etl/batch_0000b/parsed/part-*      TSV: batch_id + 9 fields
      malformed → etl/batch_0000b/malformed/part-*   raw line kept
   counters TOTAL / VALID / MALFORMED  → read by the adapter → etl_batch row
   ▼
 Query jobs over parsed/ of batches 1..b                      after the last batch (and every K-th with snapshots)
   Q1  DailyTrafficJob        1 job
   Q2  TopResourcesJob        2 chained jobs (aggregate, then global top 20)
   Q3  HourlyErrorsJob        1 job
   output: out/upto_batch_0000b/qX/part-*   → Python reads the small result → PostgreSQL
```

A run with 4 batches launches 8 YARN jobs: 4 parse jobs and 4 query jobs.

### 4.2 The jobs

| query | map emits (key → value) | combiner | shuffle / reduce | reducers |
|---|---|---|---|---|
| ETL | — (map-only) | — | `MultipleOutputs`: parsed / malformed | 0 |
| Q1 daily traffic | `log_date \t status` → `(1, bytes)` | sums `(count, bytes)` | reducer sums → `request_count, total_bytes` | 2 |
| Q2a resource aggregate | `path \t host` → `(1, bytes)`; records with no path are skipped | sums per (path, host) | custom partitioner and grouping comparator on `path`: one reduce call per path, hosts arrive **sorted**, so a host change = one more distinct host | 2 |
| Q2b top 20 | each mapper keeps its local top 20 (`TreeSet`), emits in `cleanup()` | — | one reducer merges the local lists → global top 20, ties by path ascending | 1 |
| Q3 hourly errors | `date \t hour \t host` → `(1, isError)`; error = status 400–599 | sums per (date, hour, host) | grouping on `date \t hour`: totals, errors, and distinct error hosts (host with ≥ 1 error) from the sorted host stream; `error_rate = errors / total` | 2 |

**Secondary sort for distinct counts (Q2, Q3).** A `HashSet` of hosts per group would grow with the data.
Instead the composite key `group \t host` is sorted by the shuffle, partitioned and grouped by `group`
only (`CompositeKey.GroupPartitioner`, `CompositeKey.GroupComparator`). The reducer sees each group's
hosts in order, so it counts distinct hosts with O(1) memory.

**Combiners** pre-aggregate `(count, bytes)` on the map side, so the shuffle moves per-key partial sums,
not one record per request.

### 4.3 Design choices

- Parsing is a map-only job: no shuffle is needed to classify a line, and the parsed TSV is reused by
  all three queries and by every later watermark.
- Results are cumulative over batches 1..b. A top-20 list and distinct-host counts cannot be added up
  across batches, so each query job reads the parsed output of all batches so far.
- Cost: every job pays about 20 s of YARN start-up, which dominates small batches.

## 5. Phase 2: Pig, and MapReduce on stage

Pig runs on the same Hadoop cluster and plugs in as one more adapter behind the same interface. The
controller, batcher, loader, schema and reports stay unchanged.

- **Pig:** `LOAD` the raw batch → `REGEX_EXTRACT_ALL` with the same `LINE_REGEX` → `SPLIT` valid / malformed
  → `GROUP` / `FOREACH … GENERATE` / `ORDER` / `LIMIT 20` for the queries.
- `tests/test_spec_consistency.py` then also checks the regexes in the `.pig` file.
- The MapReduce pipeline (section 4) already runs and is verified (`results/phase1/`); Phase 2 presents
  it next to Pig and compares all four pipelines across batch sizes.
