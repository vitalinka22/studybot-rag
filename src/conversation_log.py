"""Day 6: save every chatbot turn in a log file (one JSON line per turn) for the thesis analysis."""
import json
import os
import threading
from datetime import datetime
from pathlib import Path

from huggingface_hub import CommitScheduler

HF_LOG_REPO = os.getenv("HF_LOG_REPO")   # e.g. "vitalina/studybot-logs"; set only online (Streamlit secrets)

if HF_LOG_REPO:
    # Online: every app start writes its own file, and the folder is uploaded to Hugging Face every 2 minutes.
    LOG_DIR = Path("data/online_logs")
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    LOG_FILE = LOG_DIR / f"conversations_{datetime.now():%Y%m%d_%H%M%S}.jsonl"
    scheduler = CommitScheduler(repo_id=HF_LOG_REPO, repo_type="dataset", folder_path=LOG_DIR,
                                path_in_repo="logs", every=2, private=True, token=os.getenv("HF_TOKEN"))
    lock = scheduler.lock
else:
    # On my Mac: one local file, as before.
    LOG_FILE = Path("data/logs/conversations.jsonl")
    lock = threading.Lock()


def save_turn(participant, session_id, turn, question, result, seconds):
    """Add one turn (question, search, found chunks, answers, time) to the end of the log file."""
    entry = {
        "participant": participant,
        "session_id": session_id,
        "turn": turn,
        "time": datetime.now().isoformat(timespec="seconds"),
        "condition": result["condition"],
        "gate": result["decision"],
        "question": question,
        "search_query": result["query"],
        "hits": [
            {"title": hit["title"], "section": hit["section"], "url": hit["url"],
             "similarity": round(hit["similarity"], 3)}
            for hit in result["hits"]
        ],
        "original_reply": result["original_reply"],
        "reply": result["reply"],
        "seconds": seconds,
    }
    with lock:
        LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        with LOG_FILE.open("a", encoding="utf-8") as file:
            file.write(json.dumps(entry, ensure_ascii=False) + "\n")