"""Your own judgment of the simulated conversations, made BEFORE you look at the judge's answer.

    python src/review.py            -> shows each conversation and asks you about every goal you haven't judged yet
    python src/review.py compare    -> compares your judgments with the judge's

Your answers are saved in my_check_v2.csv after every goal, so you can stop with Ctrl + C and continue later.
"""
import csv
import json
import sys
from pathlib import Path

VERSION = next((arg for arg in sys.argv[1:] if arg.startswith("v")), "v2")
CONVERSATIONS_FILE = Path(f"data/simulation/conversations_{VERSION}.jsonl")
CHECK_FILE = Path(f"data/simulation/my_check_{VERSION}.csv")
ANSWERS = {"y": "yes", "n": "no", "u": "unknown"}


def load_conversations():
    """All simulated conversations, as a dictionary: user ID -> conversation."""
    conversations = {}
    for line in CONVERSATIONS_FILE.read_text(encoding="utf-8").splitlines():
        if line.strip():
            conversation = json.loads(line)
            conversations[conversation["user_id"]] = conversation
    return conversations


def read_rows():
    """The rows of the CSV file (one row per goal)."""
    with CHECK_FILE.open(encoding="utf-8-sig", newline="") as csv_file:
        return list(csv.DictReader(csv_file))


def write_rows(rows):
    """Save all rows again (same columns, same format as judge.py writes them)."""
    with CHECK_FILE.open("w", encoding="utf-8-sig", newline="") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def ask(question):
    """Ask until the answer is y, n or u."""
    while True:
        answer = input(f"{question} [y/n/u]: ").strip().lower()
        if answer in ANSWERS:
            return ANSWERS[answer]


def review():
    conversations = load_conversations()
    rows = read_rows()
    shown_user = None
    for row in rows:
        if row["my_achieved"]:
            continue
        user_id = row["user_id"]
        if user_id != shown_user:
            conversation = conversations[user_id]
            print("\n" + "=" * 70 + f"\n{user_id}   (condition: {conversation['condition']})\n" + "=" * 70)
            for turn in conversation["turns"]:
                print(f"\n[{turn['turn']}] STUDENT: {turn['student']}")
                if turn["bot"]:
                    print(f"\n[{turn['turn']}] STUDYBOT: {turn['bot']}")
            shown_user = user_id
        print("\n" + "-" * 70 + f"\nGOAL: {row['goal']}")
        row["my_achieved"] = ask("Achieved?  y = yes, n = no")
        row["my_correct"] = ask("Correct?   y = yes, n = no, u = can't tell")
        row["my_comment"] = input("Comment (Enter = none): ").strip()
        write_rows(rows)
    print("\nAll goals are judged. Now run: python src/review.py compare")


def compare():
    rows = [row for row in read_rows() if row["my_achieved"]]
    print(f"Judged by you: {len(rows)} goals\n")
    for field in ["achieved", "correct"]:
        same = sum(1 for row in rows if row["my_" + field] == row["judge_" + field])
        print(f"{field:9} you and the judge agree on {same} of {len(rows)}")
    print("\nDifferences:")
    for row in rows:
        if row["my_achieved"] != row["judge_achieved"] or row["my_correct"] != row["judge_correct"]:
            print(f"\n{row['user_id']}: {row['goal']}")
            print(f"   you:   achieved={row['my_achieved']}, correct={row['my_correct']}   {row['my_comment']}")
            print(f"   judge: achieved={row['judge_achieved']}, correct={row['judge_correct']}   {row['judge_reason']}")


if __name__ == "__main__":
    if "compare" in sys.argv[1:]:
        compare()
    else:
        review()