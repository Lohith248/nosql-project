#!/usr/bin/env bash
# Regenerate results/phase1/ from the runs stored in PostgreSQL (never edit those files by hand).
#   bash scripts/phase1_results.sh            (inside Ubuntu, services up)
# Phase 1 measured runs: label 'experiment', batch size 1,000,000, MapReduce and MongoDB.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$HERE"
OUT=results/phase1
BS=1000000
mkdir -p "$OUT"
export PGPASSWORD="${PG_PASS:-logetl}"
sql() { psql -h 127.0.0.1 -U "${PG_USER:-logetl}" -d "${PG_DB:-logetl}" -P footer=off "$@"; }

sql -c "SELECT pipeline, count(*) AS runs, round(avg(runtime_seconds)::numeric, 1) AS mean_s,
               round(min(runtime_seconds)::numeric, 1) AS min_s, round(max(runtime_seconds)::numeric, 1) AS max_s,
               max(num_batches) AS batches, max(avg_batch_size) AS avg_batch_size,
               max(total_records) AS records, max(malformed_records) AS malformed
        FROM etl_run WHERE status = 'SUCCESS' AND label = 'experiment' AND batch_size = $BS
        GROUP BY pipeline ORDER BY pipeline" > "$OUT/summary.txt"

sql -c "SELECT run_id, pipeline, round(runtime_seconds::numeric, 2) AS runtime_s, started_at
        FROM etl_run WHERE status = 'SUCCESS' AND label = 'experiment' AND batch_size = $BS
        ORDER BY run_id" > "$OUT/runs.txt"

sql -c "SELECT r.pipeline, q.run_id, q.query_id, q.query_name, round(q.duration_seconds::numeric, 1) AS seconds, q.result_rows
        FROM query_execution q JOIN etl_run r USING (run_id)
        WHERE r.status = 'SUCCESS' AND r.label = 'experiment' AND r.batch_size = $BS
        ORDER BY q.run_id, q.query_id" > "$OUT/query_times.txt"

IDS=$(sql -At -c "SELECT run_id FROM etl_run WHERE status = 'SUCCESS' AND label = 'experiment'
                  AND batch_size = $BS ORDER BY run_id" | tr '\n' ' ')
./logetl.sh verify --runs $IDS --oracle > "$OUT/verify.txt"
for p in mapreduce mongodb; do
  last=$(sql -At -c "SELECT max(run_id) FROM etl_run WHERE status = 'SUCCESS' AND label = 'experiment'
                     AND batch_size = $BS AND pipeline = '$p'")
  ./logetl.sh report --run-id "$last" > "$OUT/report_$p.txt"
done
echo "[ok] $OUT regenerated from runs: $IDS"
