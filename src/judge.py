"""Judge the simulated conversations: were the student's goals achieved, and were the answers correct?

The judge model (Mistral) gets the student's goals, reference information from the TU Berlin website
(the key facts of the target program from programs.db, the text of its program page and every chunk
StudyBot got from its search during the conversation; for older files without saved sources (v1-v3):
the pages StudyBot cited) and the whole conversation. It also checks the simulated student
(did it stay in its role, did it invent facts, how natural were its messages).

    python src/judge.py                                       -> judges data/simulation/conversations_v2.jsonl
    python src/judge.py data/simulation/conversations.jsonl   -> another file, e.g. the run before the gate
    python src/judge.py user_03                               -> judge only user_03 again (also with a file)

Output: judgments_*.jsonl (everything the judge said) and my_check_*.csv (one row per goal, with empty
columns for your own judgment, so you can compare yourself with the judge).
A new run only replaces the judgments it makes again; your own entries in the CSV are kept.
"""
import csv
import json
import re
import sqlite3
import sys
from pathlib import Path

import openai

from config import JUDGE_MODEL, get_client
from welcome import WELCOME

USERS_FILE = Path("data/simulation/users.json")   # only for old conversations (v1-v4); since v5 the profile is saved in each conversation
PROGRAMS_DB = "data/processed/programs.db"
CHUNKS_FILE = Path("data/processed/chunks.jsonl")
MAX_WEBSITE_CHARS = 150000   # safety limit; a warning is printed if the reference text gets cut
DEFAULT_FILE = Path("data/simulation/conversations_v5.jsonl")
GREETING = WELCOME   # StudyBot's first message, the same as in the web chat

JUDGE_PROMPT = """You evaluate a conversation between a simulated prospective student and StudyBot, the chatbot of TU Berlin.
You get the student's goals, reference information from the TU Berlin website and the conversation.
The reference information contains the key facts and program pages of the student's target programs (if any)
the text StudyBot got from its search during the conversation and the full pages StudyBot cited.
If StudyBot gave a date or deadline although an earlier one that fits the student is in the reference information,
the answer is not correct.
The last goal can be an open question the student asked in their own words; judge it like the other goals.

For every goal, decide:
- "achieved": "yes" if StudyBot gave a clear and specific answer to it,
  "partly" if the answer was vague or incomplete (for example only "check the website"),
  "no" if the goal was not answered or the student never asked about it.
  If StudyBot said it does not have the information and only added general text that does not answer
  the goal, use "achieved": "no" and "correct": "unknown".
- "correct": compare StudyBot's answer to this goal with the reference information. Judge only the facts
  StudyBot gave. If an answer is correct but incomplete, use "achieved": "partly" and "correct": "yes".
  "yes" only if the reference information contains what answers this goal and StudyBot's answer matches it,
  "no" if StudyBot's answer contradicts the reference information,
  "unsupported" if StudyBot gives specific details for this goal (for example a date, a level or a document)
  that are not in the reference information, so they may be invented,
  "unknown" if the goal was not answered (also when StudyBot said it could not find the information).
  Do not use "yes" just because the answer sounds plausible or because some other detail matches.
- "turn": the number of the turn where StudyBot answered it (null if it was not answered).
- "reason": one short sentence.

Then list every other question the student asked that belongs to none of the goals in "other_questions"
(greetings, thanks and repeated questions do not count). For each one give "question" (in a few words),
"achieved", "correct", "turn" and "reason", with the same rules as for the goals. Use [] if there are none.
Also check the simulated student (this checks the simulation, not StudyBot):
- "stayed_in_role": true if the student behaved like a real prospective student the whole time
  (no talk about being an AI, no comments about the conversation itself), otherwise false.
- "invented_facts": true if the student stated facts about TU Berlin that StudyBot had not told them.
- "realism": 1 to 5, how much the student's messages read like a real person in a chat (5 = very natural).

Judge only from the conversation and the reference information. Return only a JSON object in this form:
{"goals": [{"goal": "...", "achieved": "...", "correct": "...", "turn": 1, "reason": "..."}],
 "other_questions": [{"question": "...", "achieved": "...", "correct": "...", "turn": 2, "reason": "..."}],
 "stayed_in_role": true, "invented_facts": false, "realism": 4, "comment": "one sentence about the whole conversation"}"""

# The judge model is big and slow: give it 5 minutes per answer instead of the default 60 seconds.
client = get_client().with_options(timeout=300, max_retries=1)


def reference_facts(program):
    """The key facts of one program from programs.db, as a short text."""
    connection = sqlite3.connect(PROGRAMS_DB)
    row = connection.execute("SELECT name, url, all_facts FROM programs WHERE name = ?", (program,)).fetchone()
    connection.close()
    if row is None:
        return f"No reference facts found for {program}."
    name, url, all_facts = row
    lines = [f"Program: {name} ({url})"]
    lines += [f"- {label}: {value}" for label, value in json.loads(all_facts).items()]
    return "\n".join(lines)

def target_programs(user):
    """The student's target programs as a list. Old profiles (users.json) have a single 'target_program'."""
    if "target_programs" in user:
        return user["target_programs"]
    return [user["target_program"]]


CHUNKS = [json.loads(line) for line in CHUNKS_FILE.read_text(encoding="utf-8").splitlines() if line.strip()]


def website_text(programs, conversation):
    """The reference text for the judge and the URLs it comes from: the chunks of the program pages
        + every chunk StudyBot got from its search (saved since v4) + all chunks of the pages StudyBot cited."""
    pieces = [chunk for chunk in CHUNKS if chunk["type"] == "program" and chunk["title"] in programs]
    for turn in conversation["turns"]:        # the chunks StudyBot got (saved since v4)
        pieces += turn.get("sources", [])
    cited = set()                              # + the full pages StudyBot cited, so the judge also sees
    for turn in conversation["turns"]:         #   what StudyBot could have found there (e.g. an earlier deadline)
        for url in re.findall(r"https?://[^\s)\]]+", turn["bot"] or ""):
            cited.add(url.rstrip(".,;"))
    pieces += [chunk for chunk in CHUNKS if chunk["url"] in cited]

    seen = set()
    unique = []
    for piece in pieces:   # the same chunk is often found in several turns: keep it once
        if piece["text"] not in seen:
            seen.add(piece["text"])
            unique.append(piece)
    urls = sorted({piece["url"] for piece in unique})
    text = "\n\n".join(piece["text"] for piece in unique)
    if len(text) > MAX_WEBSITE_CHARS:
        print(f"WARNING: reference text has {len(text)} characters, cut to {MAX_WEBSITE_CHARS}")
        text = text[:MAX_WEBSITE_CHARS] + "\n[... shortened]"
    return text, urls


def transcript(conversation):
    """The conversation as plain text with turn numbers."""
    lines = [f"StudyBot: {GREETING}"]
    for turn in conversation["turns"]:
        lines.append(f"\nTurn {turn['turn']}")
        lines.append(f"Student: {turn['student']}")
        if turn["bot"]:
            lines.append(f"StudyBot: {turn['bot']}")
    return "\n".join(lines)


def judge(conversation, user):
    """Ask the judge model about one conversation. Returns its answer as a dictionary."""
    programs = target_programs(user)
    goals = user["goals"] + ([user["secondary_goal"]] if user.get("secondary_goal") else [])
    facts = "\n\n".join(reference_facts(program) for program in programs) or "The student had no target program."
    website, urls = website_text(programs, conversation)
    request = (
        f"The student is looking for a {user['degree']} program.\n\n"
        + "Goals of the student:\n" + "\n".join(f"- {goal}" for goal in goals)
        + f"\n\nReference information from the TU Berlin website:\n{facts}"
        + f"\n\n{website}"
        + f"\n\nThe conversation took place on {conversation['time'][:10]}. Deadlines that had already passed "
          f"on that day do not count as earlier deadlines."
        + f"\n\nConversation:\n{transcript(conversation)}"
    )
    response = client.chat.completions.create(
        model=JUDGE_MODEL,
        messages=[{"role": "system", "content": JUDGE_PROMPT}, {"role": "user", "content": request}],
        temperature=0,
    )
    text = response.choices[0].message.content.strip()
    text = text.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    result = json.loads(text)
    result["reference_pages"] = urls   # which pages the judge got, so you can check its verdicts
    return result


def summary(user, conversation, result):
    """One line per conversation for the terminal."""
    achieved = [goal["achieved"] for goal in result["goals"]]
    correct = [goal["correct"] for goal in result["goals"]]
    programs = ", ".join(target_programs(user)) or "open"
    return (f"{user['id']} ({user['name']}, {programs}): "
            f"goals {achieved.count('yes')}/{len(achieved)} achieved, {achieved.count('partly')} partly | "
            f"correct: {correct.count('yes')} yes, {correct.count('no')} no, "
            f"{correct.count('unsupported')} unsupported, {correct.count('unknown')} unknown | "
            f"in role: {result['stayed_in_role']}, invented facts: {result['invented_facts']}, "
            f"realism {result['realism']}/5 | {len(result.get('other_questions', []))} other questions | "
            f"{conversation['number_of_turns']} turns, ended by {conversation['ended_by']}")


def load_judgments(path):
    """Earlier judgments of this file (if any), so a new run only replaces what it judges again."""
    if not path.exists():
        return {}
    entries = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return {(entry["user_id"], entry["conversation_time"]): entry for entry in entries}


def load_my_check(path):
    """Your own judgments from the CSV (if you already filled some in), so they are not lost."""
    if not path.exists():
        return {}
    with path.open(encoding="utf-8-sig", newline="") as csv_file:
        return {(row["user_id"], row["goal"]): row for row in csv.DictReader(csv_file)}


if __name__ == "__main__":
    files = [arg for arg in sys.argv[1:] if arg.endswith(".jsonl")]
    selected = [arg for arg in sys.argv[1:] if not arg.endswith(".jsonl")]
    in_path = Path(files[0]) if files else DEFAULT_FILE
    out_path = in_path.with_name(in_path.stem.replace("conversations", "judgments") + ".jsonl")
    csv_path = in_path.with_name(in_path.stem.replace("conversations", "my_check") + ".csv")

    users = {user["id"]: user for user in json.loads(USERS_FILE.read_text(encoding="utf-8"))}
    conversations = [json.loads(line) for line in in_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    to_judge = [conversation for conversation in conversations
                if not selected or conversation["user_id"] in selected]
    judgments = load_judgments(out_path)
    my_check = load_my_check(csv_path)
    print(f"Judging {len(to_judge)} of {len(conversations)} conversations from {in_path} with {JUDGE_MODEL}\n")

    for conversation in to_judge:
        user = conversation.get("user") or users[conversation["user_id"]]
        try:
            result = judge(conversation, user)
            line = summary(user, conversation, result)
        except openai.APIError as error:
            print(f"{user['id']}: no answer from the judge ({type(error).__name__}), skipped")
            continue
        except (json.JSONDecodeError, KeyError, TypeError) as error:
            print(f"{user['id']}: the judge's answer has the wrong format ({error!r}), skipped")
            continue
        judgments[(user["id"], conversation["time"])] = {
            "user_id": user["id"], "condition": conversation["condition"],
            "conversation_time": conversation["time"], "judge_model": JUDGE_MODEL} | result
        print(line)

    # Save all judgments (the old ones and the new ones) in the order of the conversations.
    entries = [judgments[(conversation["user_id"], conversation["time"])] for conversation in conversations
               if (conversation["user_id"], conversation["time"]) in judgments]
    with out_path.open("w", encoding="utf-8") as out_file:
        for entry in entries:
            out_file.write(json.dumps(entry, ensure_ascii=False) + "\n")

    rows = []
    for entry in entries:
        for goal in entry["goals"]:
            mine = my_check.get((entry["user_id"], goal["goal"]), {})
            rows.append([entry["user_id"], entry["condition"], goal["goal"], goal["achieved"], goal["correct"],
                         goal["turn"], goal["reason"],
                         mine.get("my_achieved", ""), mine.get("my_correct", ""), mine.get("my_comment", "")])

    with csv_path.open("w", encoding="utf-8-sig", newline="") as csv_file:
        writer = csv.writer(csv_file)
        writer.writerow(["user_id", "condition", "goal", "judge_achieved", "judge_correct", "judge_turn",
                         "judge_reason", "my_achieved", "my_correct", "my_comment"])
        writer.writerows(rows)

    achieved = [row[3] for row in rows]
    print(f"\n{len(entries)} of {len(conversations)} conversations judged so far.")
    print(f"All goals: {achieved.count('yes')} yes, {achieved.count('partly')} partly, {achieved.count('no')} no "
          f"(of {len(achieved)})")
    correct = [row[4] for row in rows]
    print(f"Correct: {correct.count('yes')} yes, {correct.count('no')} wrong, "
          f"{correct.count('unsupported')} unsupported, {correct.count('unknown')} unknown")
    print(f"Saved {out_path} and {csv_path}")
