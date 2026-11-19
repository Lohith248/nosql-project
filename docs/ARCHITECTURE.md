# LogETL — Pipeline Architecture (Phase 1)

`README.md` describes the whole tool: the interface, controller, batcher, reporting, schema and the
equivalence plan. This document goes one level deeper into the two pipelines implemented for Phase 1,
**MapReduce** and **MongoDB**, and shows where Pig and Hive plug in for Phase 2.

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
          │        └── MapReduce adapter │ MongoDB adapter │ (Pig, Hive in Phase 2)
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

## 1. MapReduce pipeline

**Technology:** Hadoop 3.3.6, HDFS + YARN on one node, Java 8 jobs in `pipelines/mapreduce/src/.../mr/`
(8 classes, about 750 lines), packed into `logetl-mr.jar` before the timed section starts.

### 1.1 Data flow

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

### 1.2 The jobs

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

### 1.3 Design choices

- Parsing is a map-only job: no shuffle is needed to classify a line, and the parsed TSV is reused by
  all three queries and by every later watermark.
- Results are cumulative over batches 1..b. A top-20 list and distinct-host counts cannot be added up
  across batches, so each query job reads the parsed output of all batches so far.
- Cost: every job pays about 20 s of YARN start-up, which dominates small batches.

## 2. MongoDB pipeline

**Technology:** MongoDB 8.0.16 (WiredTiger, 1 GB cache) on `127.0.0.1:27017`. The ETL and queries are
aggregation pipelines in `pipelines/mongodb/*.json`, run inside `mongod`.

### 2.1 Data flow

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

### 2.2 Design choices

- **Two-level `$group` for distinct counts.** The first `$group` makes one document per (group, host);
  the second counts those documents. This is the same idea as the MapReduce secondary sort, and it avoids
  building an `$addToSet` array of every host per group.
- **Staging collection per batch.** The raw batch is parsed once with `$merge` into one parsed
  collection, so later batches and every watermark query reuse it. `allowDiskUse` lets large groups
  spill to disk.
- **Everything runs in one server process.** There are no job start-ups, so Q1 and Q3 take 2–3 s,
  against about 25 s per MapReduce job.

## 3. MapReduce vs MongoDB at a glance

| | MapReduce | MongoDB |
|---|---|---|
| programming model | imperative: we write map, combine, partition, group and reduce | declarative: we describe stages, the server plans them |
| storage between steps | HDFS files (parsed TSV per batch) | collections (staging, parsed + index) |
| distinct count | secondary sort, O(1) memory per group | two `$group` stages |
| fixed cost | about 20 s per YARN job, 8 jobs per run | none per query |
| Phase 1 runtime at N = 1,000,000 | stored runs, see `results/phase1/` | stored runs, see `results/phase1/` |

## 4. Phase 2: Pig and Hive

Both run on the same Hadoop cluster and plug in as two more adapters behind the same interface. The
controller, batcher, loader, schema and reports stay unchanged.

- **Pig:** `LOAD` the raw batch → `REGEX_EXTRACT_ALL` with the same `LINE_REGEX` → `SPLIT` valid / malformed
  → `GROUP` / `FOREACH … GENERATE` / `ORDER` / `LIMIT 20` for the queries.
- **Hive:** an external table over the raw batch → `regexp_extract` with the same regex into a parsed ORC
  table → Q1–Q3 as `GROUP BY` queries with `COUNT(DISTINCT host)`.
- `tests/test_spec_consistency.py` then also checks the regexes in the `.pig` and `.hql` files.
