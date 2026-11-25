# results/

Every file here is written by a script from runs stored in PostgreSQL. Nothing is typed by hand.

| path | content | written by |
|---|---|---|
| `experiments/summary.md`, `summary.csv` | runtime mean / min / max, ETL and query time, per pipeline and batch size | `python scripts/plot_experiments.py` |
| `experiments/runtime_table.md` | the same, as one batch size by pipeline table | same |
| `experiments/*.png` | charts used in the report | same |
| `experiments/conditions.csv` | start time, peak memory and peak swap of every timed run | `bash scripts/run_experiments.sh` |
| `sample_outputs/report_<pipeline>.txt`, `.html` | complete report (all rows and metadata) of one run per pipeline | `python scripts/export_sample_outputs.py` |
| `sample_outputs/<pipeline>_q1.csv`, `_q2`, `_q3` | result tables exactly as stored in PostgreSQL | same |
| `sample_outputs/verify.txt` | the four pipelines against each other and the test oracle | same |
| `sample_outputs/verify_all_runs.txt` | every successful full-data run against the test oracle | same |
| `sample_outputs/runs.txt` | all stored runs | same |
| `sample_outputs/logetl_postgres_dump.sql.gz` | dump of the reporting database (schema and data) | same |
| `selftest.txt` | 39 edge-case lines through the four pipelines against the test oracle | `./logetl.sh selftest` (its last lines) |
| `dataset_profile.json` | profile of the raw data used to design the parsing rules | `python scripts/profile_dataset.py` |
| `phase1/` | the Phase 1 runs (label `experiment`, batch size 1,000,000) | `bash scripts/phase1_results.sh` |
| `run_logs/`, `reports/` (not in git) | log of every run; HTML reports | the tool |

The Phase 2 runs carry the label `phase2`.
