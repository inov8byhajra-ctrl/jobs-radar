"""Jobs Radar dashboard. Run with: streamlit run dashboard/app.py"""

import requests
import streamlit as st

from data import download_jobs

st.set_page_config(page_title="Jobs Radar", page_icon="🎯", layout="wide")


@st.cache_data(ttl=3600, show_spinner="Loading the latest jobs...")
def get_jobs() -> list[dict]:
    return download_jobs()


st.title("🎯 Jobs Radar")
st.write("Remote data jobs, scored against my skills.")

try:
    jobs = get_jobs()
except requests.RequestException:
    st.error("Could not download the jobs. Check your internet and reload the page.")
    st.stop()

st.metric("Jobs scored", len(jobs))
st.dataframe(
    jobs,
    hide_index=True,
    column_config={
        "match_score": st.column_config.ProgressColumn(
            "Score", min_value=0, max_value=100, format="%d"),
        "title": "Job",
        "company": "Company",
        "seniority": "Level",
        "pakistan_eligible": "Open to Pakistan",
        "url": st.column_config.LinkColumn("Link", display_text="Apply"),
    },
)
