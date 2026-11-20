"""LogETL full web interface (Streamlit), kept for Phase 2. The Phase 1 UI is ui/app.py.

Start with:  APP=ui/app_full.py bash ui/run_ui.sh      then open http://localhost:8501

* Run       - choose exactly ONE execution pipeline + batch size, launch the ETL,
              watch batch-by-batch progress, then see the report.
* Reports   - results + execution metadata of any stored run (read from PostgreSQL).
* Compare   - runtime per pipeline / batch size and the cross-pipeline equivalence check.
* Services  - health of HDFS/YARN, MongoDB, PostgreSQL and the four engines.
"""
from __future__ import annotations

import json
import math
import subprocess
import sys
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from logetl import spec  # noqa: E402
from logetl.config import load_config  # noqa: E402
from logetl.db import Store  # noqa: E402

st.set_page_config(page_title="LogETL", page_icon=":bar_chart:", layout="wide")
CFG = load_config()


def store() -> Store:
    s = Store(CFG.pg_dsn)
    s.ensure_schema()
    return s


def fmt_int(x) -> str:
    return f"{int(x):,}" if x is not None else "-"


# ------------------------------------------------------------------ report view
def show_report(run_id: int) -> None:
    from logetl.report import ReportError, load_report
    s = store()
    try:
        d = load_report(s, run_id)
    except ReportError as e:
        st.error(str(e))
        return
    r = d["run"]
    st.subheader(f"Run {r['run_id']} · {spec.PIPELINE_LABELS[r['pipeline']]}")
    c = st.columns(3)
    c[0].metric("Pipeline", r["pipeline"])
    c[1].metric("Runtime (input read -> results committed)", f"{r['runtime_seconds']:.1f} s")
    c[2].metric("Records (malformed)", f"{fmt_int(r['total_records'])} ({fmt_int(r['malformed_records'])})")
    c = st.columns(3)
    c[0].metric("Batch size", fmt_int(r["batch_size"]))
    c[1].metric("Batches (IDs 1..k)", r["num_batches"])
    c[2].metric("Average batch size", f"{float(r['avg_batch_size']):,.2f}")
    with st.expander("Execution metadata", expanded=False):
        from logetl.report import _metadata_rows
        st.table(pd.DataFrame(_metadata_rows(d), columns=["field", "value"]).set_index("field"))

    tabs = st.tabs(["Q1 Daily Traffic", "Q2 Top Resources", "Q3 Hourly Errors", "Batches", "Malformed"])
    for tab, qid in zip(tabs[:3], spec.QUERY_IDS):
        with tab:
            e = d["execs"][qid]
            st.caption(f"{spec.QUERIES[qid]['definition']}  ·  pipeline **{r['pipeline']}** · run **{r['run_id']}** · "
                       f"batch_id **{e['batch_id']}** · batch size **{r['batch_size']:,}** · avg batch size "
                       f"**{float(r['avg_batch_size']):,.2f}** · query runtime **{e['duration_seconds']:.2f} s** · "
                       f"executed at {e['finished_at']:%Y-%m-%d %H:%M:%S}")
            df = pd.DataFrame(d["results"][qid])
            cols = (["rank"] if qid == "Q2" else []) + list(spec.QUERIES[qid]["columns"])
            df = df[cols]
            if qid == "Q1":
                agg = df.assign(status=df["status_code"].astype(str))
                st.altair_chart(alt.Chart(agg).mark_bar().encode(
                    x=alt.X("log_date:T", title="date"), y=alt.Y("sum(request_count):Q", title="requests"),
                    color=alt.Color("status:N", title="status")).properties(height=260), width="stretch")
            elif qid == "Q2":
                st.altair_chart(alt.Chart(df).mark_bar().encode(
                    y=alt.Y("resource_path:N", sort="-x", title=None,
                            axis=alt.Axis(labelLimit=420, labelOverlap=False)),
                    x=alt.X("request_count:Q", title="requests"),
                    tooltip=cols).properties(height=520), width="stretch")
            else:
                ts = df.assign(when=pd.to_datetime(df["log_date"].astype(str)) + pd.to_timedelta(df["log_hour"], unit="h"))
                st.altair_chart(alt.Chart(ts).mark_line(strokeWidth=1).encode(
                    x=alt.X("when:T", title="hour"), y=alt.Y("error_rate:Q", title="error rate", axis=alt.Axis(format="%")),
                    tooltip=cols).properties(height=260), width="stretch")
            st.dataframe(df, width="stretch", hide_index=True, height=360)
    with tabs[3]:
        st.dataframe(pd.DataFrame(d["batches"])[["batch_id", "batch_size", "valid_records", "malformed_records",
                                                 "first_line_no", "last_line_no", "duration_seconds"]],
                     width="stretch", hide_index=True)
    with tabs[4]:
        st.write(f"{r['malformed_records']:,} malformed record(s) - counted, stored and excluded from the queries.")
        if d["malformed"]:
            st.dataframe(pd.DataFrame(d["malformed"]), width="stretch", hide_index=True)


# ------------------------------------------------------------------ pages
def page_run() -> None:
    st.header("Run the ETL with one execution pipeline")
    left, right = st.columns([1, 2])
    with left:
        pipeline = st.radio("Execution pipeline (choose exactly one)", spec.PIPELINES,
                            format_func=lambda p: spec.PIPELINE_LABELS[p])
        batch_size = st.number_input("Batch size (input records per batch)", min_value=1,
                                     value=CFG.default_batch_size, step=50_000)
        snapshot = st.number_input("Cumulative result snapshot every K batches (0 = final only)", min_value=0, value=0)
        go = st.button("Run ETL", type="primary", width="stretch")
    with right:
        st.markdown(
            "Same dataset, same parsing rules, same three queries for every pipeline. The runtime is measured "
            "from the moment the input files are read until the final results are committed to PostgreSQL.")
        total_hint = 3_461_613
        expected = math.ceil(total_hint / int(batch_size))
        st.info(f"{pipeline}: about **{expected}** batch(es) of up to {int(batch_size):,} records.")
    if not go:
        return
    cmd = [sys.executable, "-m", "logetl", "run", "--pipeline", pipeline, "--batch-size", str(int(batch_size)),
           "--snapshot-every", str(int(snapshot))]
    prog = st.progress(0.0, text="starting ...")
    log_box = st.empty()
    lines: list[str] = []
    run_id, status = None, None
    proc = subprocess.Popen(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
    try:
        for line in proc.stdout:
            line = line.rstrip("\n")
            if line.startswith("@@PROGRESS "):
                ev = json.loads(line[len("@@PROGRESS "):])
                if ev["event"] == "run_started":
                    run_id = ev["run_id"]
                elif ev["event"] == "batch_done":
                    prog.progress(min(ev["batch_id"] / expected, 1.0) * 0.85,
                                  text=f"batch {ev['batch_id']}/{expected} done ({ev['records_so_far']:,} records)")
                elif ev["event"] == "query_done":
                    prog.progress(0.85 + 0.05 * spec.QUERY_IDS.index(ev["query_id"]) + 0.05,
                                  text=f"{ev['query_id']} finished (batches 1..{ev['watermark']})")
                elif ev["event"] == "run_finished":
                    status = ev["status"]
                continue
            lines.append(line)
            log_box.code("\n".join(lines[-25:]), language="text")
        proc.wait()
    finally:
        # Leaving or refreshing the page stops this script; stop the run too, or it keeps the run lock.
        # SIGTERM makes `logetl run` mark the run FAILED and release its staging and lock.
        if proc.poll() is None:
            proc.stdout.close()
            proc.terminate()
            try:
                proc.wait(timeout=60)
            except subprocess.TimeoutExpired:
                proc.kill()
    if status == "SUCCESS" and run_id:
        prog.progress(1.0, text="finished")
        st.success(f"Run {run_id} finished - results stored in PostgreSQL.")
        show_report(run_id)
    else:
        st.error(f"Run failed (exit code {proc.returncode}). See the log above.")


def page_reports() -> None:
    st.header("Reports (read from PostgreSQL)")
    runs = store().list_runs(200)
    ok = [r for r in runs if r["status"] == "SUCCESS" and r["label"] != "selftest"]
    if not ok:
        st.info("No successful runs yet.")
        return
    labels = {r["run_id"]: f"run {r['run_id']} · {r['pipeline']} · batch {r['batch_size']:,} · "
                           f"{float(r['runtime_seconds']):.1f}s · {r['started_at']:%Y-%m-%d %H:%M}" for r in ok}
    ids = list(labels)
    wanted = st.query_params.get("run")
    index = ids.index(int(wanted)) if wanted and wanted.isdigit() and int(wanted) in ids else 0
    run_id = st.selectbox("Run", ids, index=index, format_func=labels.get)
    show_report(run_id)


def page_compare() -> None:
    from logetl.verify import compare, fingerprint
    st.header("Compare pipelines")
    s = store()
    rows = s._all("SELECT * FROM v_runtime_comparison ORDER BY batch_size DESC, pipeline")
    if rows:
        df = pd.DataFrame(rows)
        df["avg_runtime_s"] = df["avg_runtime_s"].astype(float)
        st.altair_chart(alt.Chart(df).mark_line(point=True).encode(
            x=alt.X("batch_size:Q", scale=alt.Scale(type="log"), title="batch size (records, log scale)"),
            y=alt.Y("avg_runtime_s:Q", title="runtime (s)"), color="pipeline:N",
            tooltip=list(df.columns)).properties(height=320), width="stretch")
        st.dataframe(df, width="stretch", hide_index=True)
    sizes = sorted({r["batch_size"] for r in s.successful_runs()}, reverse=True)
    if not sizes:
        return
    bs = st.selectbox("Equivalence check for batch size", sizes)
    latest = s.latest_successful_by_pipeline(bs)
    ids = [latest[p] for p in spec.PIPELINES if p in latest]
    ok, table = compare([fingerprint(s, i) for i in ids])
    st.dataframe(pd.DataFrame(table, columns=["pipeline", "run", "batch_size", "accounting", "batches", "Q1", "Q2", "Q3"]),
                 width="stretch", hide_index=True)
    (st.success if ok else st.error)("All pipelines produced identical results." if ok else "Mismatch found!")


def page_services() -> None:
    from logetl.engines import get_engine
    from logetl.shell import RunLog
    st.header("Services")
    rows = []
    try:
        store().close()
        rows.append(("postgresql", "UP", "results + run metadata"))
    except Exception as e:
        rows.append(("postgresql", "DOWN", str(e)[:120]))
    for p in spec.PIPELINES:
        try:
            eng = get_engine(p, CFG, RunLog(None, echo=False))
            eng.check_ready()
            rows.append((p, "READY", eng.describe()))
            eng.close()
        except Exception as e:
            rows.append((p, "NOT READY", str(e)[:160]))
    st.dataframe(pd.DataFrame(rows, columns=["component", "state", "details"]), width="stretch", hide_index=True)
    st.caption("Start everything with `bash setup/start_services.sh` (inside Ubuntu/WSL).")


PAGES = {"Run": page_run, "Reports": page_reports, "Compare": page_compare, "Services": page_services}
with st.sidebar:
    st.title("LogETL")
    st.caption("Multi-pipeline ETL & reporting · NASA HTTP logs (Jul/Aug 1995)")
    start = st.query_params.get("page", "Run")          # deep link, e.g. ?page=Reports&run=12
    page = st.radio("Page", list(PAGES), index=list(PAGES).index(start) if start in PAGES else 0)
PAGES[page]()
