import streamlit as st

from rooming.config import NAME
from ui.views import main

st.set_page_config(
    page_title=NAME + " · Group booking reconciliation",
    page_icon="🗂️",
    layout="wide",
    initial_sidebar_state="collapsed",
)
main()
