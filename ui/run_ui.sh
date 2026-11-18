#!/usr/bin/env bash
# Start the LogETL web UI on http://localhost:8501
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source "$HERE/setup/env.sh"
cd "$HERE"
exec streamlit run ui/app.py --server.port "${PORT:-8501}" --server.headless true \
     --browser.gatherUsageStats false --server.fileWatcherType none
