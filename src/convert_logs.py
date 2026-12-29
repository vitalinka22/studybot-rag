"""Turns the real chats from the StudyBot logs (one line per turn) into conversations for the judge.

Usage:  python src/convert_logs.py data/study/logs/*.jsonl
Output: data/study/real_conversations.jsonl  (same format as twin_conversations.jsonl)
"""
import json
import sys
from pathlib import Path

from config import CHAT_MODEL

TWINS_FILE = Path("data/study/twins.json")
CHUNKS_FILE = Path("data/processed/chunks.jsonl")
OUT_FILE = Path("data/study/real_conversations.jsonl")


def read_turns(paths):
    """All turns from all log files, except chats without a participant number ("anonymous")."""
    turns = []
    for path in paths:
        for line in Path(path).read_text(encoding="utf-8").splitlines():
            if line.strip():
                turn = json.loads(line)
                if turn["participant"] != "anonymous":
                    turns.append(turn)
    return turns
CHUNKS = [json.loads(line) for line in CHUNKS_FILE.read_text(encoding="utf-8").splitlines() if line.strip()]


def sources_from_hits(hits):
    """The log only keeps title, section and URL of each hit, not its text.
    So we take every chunk with the same URL and section (sometimes a few more than StudyBot got)."""
    wanted = {(hit["url"], hit["section"]) for hit in hits}
    return [chunk for chunk in CHUNKS if (chunk["url"], chunk["section"]) in wanted]

def conversation(participant, turns, user):
    """All turns of one participant as one conversation, in the same format as the twin conversations."""
    turns = sorted(turns, key=lambda turn: turn["time"])
    return {
        "user_id": participant,
        "user": {key: value for key, value in user.items()
            if key not in ("background", "motivation", "writing_style")},
        "condition": turns[0]["condition"],
        "time": turns[0]["time"],
        "user_model": "human",
        "bot_model": CHAT_MODEL,
        "ended_by": "student",
        "number_of_turns": len(turns),
        "sessions": len({turn["session_id"] for turn in turns}),
        "turns": [{
            "turn": number,
            "student": turn["question"],
            "bot": turn["reply"],
            "search_query": turn.get("search_query"),
            "gate": turn.get("gate"),
            "original_reply": turn.get("original_reply"),
            "sources": sources_from_hits(turn.get("hits", [])),
        } for number, turn in enumerate(turns, start=1)],
    }

if __name__ == "__main__":
    twins = {twin["id"]: twin for twin in json.loads(TWINS_FILE.read_text(encoding="utf-8"))}

    by_participant = {}
    for turn in read_turns(sys.argv[1:]):
        by_participant.setdefault(turn["participant"], []).append(turn)

    with OUT_FILE.open("w", encoding="utf-8") as out_file:
        for participant in sorted(by_participant):
            if participant not in twins:
                print(f"{participant}: no form answers in {TWINS_FILE} yet (run make_twins.py first), skipped")
                continue
            result = conversation(participant, by_participant[participant], twins[participant])
            out_file.write(json.dumps(result, ensure_ascii=False) + "\n")
            print(f"{participant}: {result['number_of_turns']} turns in {result['sessions']} chat(s)")

    print(f"\nSaved to {OUT_FILE}")