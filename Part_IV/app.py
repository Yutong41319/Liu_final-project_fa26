import streamlit as st

from feedback_worker import make_engine
from admin_workflow import (
    show_overview, show_operations, show_feedback_insights,
    show_issue_review, show_improvement, show_raw_feedback,
    read_table
)

st.set_page_config(
    page_title="Orlando Operations",
    page_icon="🎢",
    layout="wide"
)

@st.cache_resource
def database():
    return make_engine()

st.title("Orlando Theme Park Operations")
st.caption("Administrator workspace — synthetic demonstration")

try:
    engine = database()
except Exception:
    st.error("Unable to connect to the local development database.")
    st.stop()

page = st.sidebar.radio(
    "Navigation",
    [
        "Overview",
        "Tickets",
        "Operations Analysis",
        "Feedback",
        "Feedback Insights",
        "Issue Review",
        "Improvement"
    ],
    key="admin_page"
)

st.sidebar.caption("Local database: orlando_p4")

if page == "Overview":
    show_overview(engine)
elif page == "Operations Analysis":
    show_operations(engine)
elif page == "Feedback Insights":
    show_feedback_insights(engine)
elif page == "Issue Review":
    show_issue_review(engine)
elif page == "Improvement":
    show_improvement(engine)
elif page == "Tickets":
    st.subheader("Tickets")
    st.dataframe(
        read_table(engine, "AdmissionTicket"),
        use_container_width=True,
        hide_index=True
    )
elif page == "Feedback":
    show_raw_feedback(engine)
