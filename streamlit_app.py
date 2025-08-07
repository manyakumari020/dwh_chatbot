import streamlit as st
import requests

st.title("Loan Status Summary")

try:
    response = requests.get("http://127.0.0.1:5000/api/loan-status-summary")
    response.raise_for_status()
    summary = response.json()
    st.write("Loan Status Counts:")
    for item in summary:
        st.write(f"{item['status']}: {item['count']}")
except Exception as e:
    st.error(f"Could not fetch data: {e}")
    