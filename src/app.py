"""Day 6: StudyBot as a web chat in the browser.

Start from the project folder:  streamlit run src/app.py
"""
import time
import uuid
import os

import streamlit as st

from answer import respond
from conversation_log import save_turn
from welcome import WELCOME


st.set_page_config(page_title="StudyBot - TU Berlin", page_icon="🎓")
st.title("🎓 StudyBot")
st.caption("Conversations are saved anonymously for a bachelor thesis study.")

participant = st.query_params.get("participant", "anonymous")
ACCESS_CODE = os.getenv("ACCESS_CODE")  # set in .env locally and in the Streamlit secrets online

if ACCESS_CODE and not st.session_state.get("access_granted"):
    code = st.text_input("Access code", type="password")
    if code == ACCESS_CODE:
        st.session_state.access_granted = True
        st.rerun()
    elif code:
        st.error("Wrong access code.")
    st.stop()
    
def start_new_chat():
    """Empty the conversation. The next chat gets a new session ID, so it is logged separately."""
    st.session_state.history = []
    st.session_state.session_id = uuid.uuid4().hex


if "history" not in st.session_state:
    start_new_chat()

st.button("🗑️ Clear chat", on_click=start_new_chat)

with st.chat_message("assistant"):
    st.markdown(WELCOME)

for message in st.session_state.history:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

question = st.chat_input("Type your question ...")
if question:
    with st.chat_message("user"):
        st.markdown(question)
    with st.chat_message("assistant"):
        with st.spinner("Searching the TU Berlin website ..."):
            started = time.time()
            try:
                result = respond(question, st.session_state.history)
            except Exception as error:
                print(f"ERROR in session {st.session_state.session_id}: {error}")
                st.error("Sorry, something went wrong. Please try again in a moment.")
                st.stop()
            seconds = round(time.time() - started, 1)
        st.markdown(result["reply"])

    turn = len(st.session_state.history) // 2 + 1
    save_turn(participant, st.session_state.session_id, turn, question, result, seconds)

    st.session_state.history.append({"role": "user", "content": question})
    st.session_state.history.append({"role": "assistant", "content": result["reply"]})