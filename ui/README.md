# ui/ — web interface (Streamlit)

| file | what it is |
|---|---|
| `app.py` | the default web UI: choose one pipeline and a batch size, run it with live batch progress, browse past results with their metadata |
| `app_full.py` | the extended UI: Run, Reports, Compare (runtimes per pipeline and batch size, equivalence check) and Services pages, all four pipelines |
| `run_ui.sh` | starts the UI on <http://localhost:8501>; `APP=ui/app_full.py bash ui/run_ui.sh` starts the extended one |

From Windows, double-click `START_UI.cmd` in the project root: it starts the services and the UI inside
WSL. Both UIs read and write the same PostgreSQL database as the command line.
