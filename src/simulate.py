"""Simulation, Day 2: a simulated student (Qwen) chats with StudyBot (Gemma).

Run one user:   python src/simulate.py user_01
Run all users:  python src/simulate.py
"""
import json
import sys
from datetime import datetime
from pathlib import Path

from answer import respond
from config import CHAT_MODEL, USER_MODEL, get_client
from welcome import WELCOME

TWINS = "--twins" in sys.argv    # python src/simulate.py --twins P01 P02  -> the twins of real participants
if TWINS:
    USERS_FILE = Path("data/study/twins.json")
    OUT_FILE = Path("data/study/twin_conversations.jsonl")
else:
    USERS_FILE = Path("data/simulation/users_v2.json")
    OUT_FILE = Path("data/simulation/conversations_v6.jsonl")  # v6: several programs per question, ... (keep your comment)
MAX_TURNS = 15
END_SIGNAL = "[END]"
GREETING = WELCOME   # StudyBot's first message, the same as in the web chat

# How each Big Five trait shows in a chat: (description for high values 4-5, for low values 1-2)
TRAITS = {
    "openness": ("curious: sometimes asks a related follow-up question",
                 "sticks strictly to the questions they came with"),
    "conscientiousness": ("careful: asks for exact details and checks that answers are complete",
                          "a bit careless: writes quickly and does not check details"),
    "extraversion": ("chatty: shares a little about themselves",
                     "reserved: writes short messages"),
    "agreeableness": ("polite and patient: thanks StudyBot",
                      "impatient and blunt: complains when answers are unclear"),
    "neuroticism": ("a bit worried and insecure: double-checks one or two important answers in your own words",
                    "calm and confident"),
}

STUDENT_PROMPT = """You are role-playing a prospective student who is chatting with StudyBot, the chatbot of TU Berlin.
Stay in this role the whole time. Never say that you are an AI.

Your profile:
- Name: {name}, {age} years old, region: {region}
- What you want to study: {study_plan}
- Background: {background}
- Motivation: {motivation}
- Your interests: {interests}
- Your knowledge: someone who {knowledge_level}
- Personality: {personality}
- How you write: {writing_style}

Your goals in this conversation:
{goals}
{extra_question}

Rules:
1. Write in {language}. Write only your next chat message, nothing else. Do not add links.
2. Write like a real person in a chat: usually 1-2 short sentences. Ask about one thing at a time.
3. Work through your goals. If an answer is unclear or incomplete, ask again.
4. You only know what StudyBot tells you. Do not invent facts about TU Berlin.
5. Use the program names exactly as they are written in your profile. You may write in {language}, but do not
   translate, split or change the names of the programs.
6. Before you say goodbye, check your list: you must have asked about every one of your goals (and your extra question, if you have one).
   When all of them are answered, or StudyBot clearly cannot help with them, write a short goodbye
   and put {end} at the very end of that message. The goodbye must not contain a new question:
      if you still want to ask something (for example to double-check an answer), ask it first,
   wait for the answer and say goodbye in your next message."""

client = get_client()

def describe_personality(personality):
    """Turn the Big Five numbers into behavior the student model can act out."""
    parts = []
    for trait, value in personality.items():
        high, low = TRAITS[trait]
        if value >= 4:
            parts.append(high)
        elif value <= 2:
            parts.append(low)
    return "; ".join(parts) or "average in every way"

def study_plan(user):
    """What the student wants to study, in words."""
    programs = user["target_programs"]
    if programs and (user["interest_type"] == "one" or len(programs) == 1):
        return f"{programs[0]} ({user['degree']})"
    if len(programs) > 1:
        names = " and ".join(f'"{program}"' for program in programs)
        return f"a {user['degree']} program; you are undecided between {len(programs)} programs: {names}, and want to compare them"
    if user.get("programs_text"):
        return (f"a {user['degree']} program in the field you named yourself: \"{user['programs_text']}\". "
                "It may have another name at TU Berlin, or TU Berlin may not offer it. Ask StudyBot about it")
    return (f"a {user['degree']} program, but you do not know which one yet. First ask StudyBot which programs "
            "fit your interests, choose one of its suggestions, and then ask your other questions about that program")

def student_prompt(user):
    """Fill the profile of one user into the student prompt."""
    return STUDENT_PROMPT.format(
        name=user["name"], age=user["age"], region=user["region"],
        study_plan=study_plan(user), interests=user["interests"],
        extra_question=(f"\nOne more question you want to ask StudyBot at a fitting moment, in your own words:\n"
            f"- {user['secondary_goal']}") if user.get("secondary_goal") else "",
        background=user["background"], motivation=user["motivation"],
        knowledge_level=user["knowledge_level"],
        personality=describe_personality(user["personality"]),
        writing_style=user["writing_style"],
        goals="\n".join(f"- {goal}" for goal in user["goals"]),
        language=user["language"], end=END_SIGNAL,
    )


def student_message(user, turns):
    """Ask the student model for the next message. From its view, StudyBot is the 'user'."""
    messages = [
        {"role": "system", "content": student_prompt(user)},
        {"role": "user", "content": GREETING},
    ]
    for turn in turns:
        messages.append({"role": "assistant", "content": turn["student"]})
        messages.append({"role": "user", "content": turn["bot"]})
    response = client.chat.completions.create(model=USER_MODEL, messages=messages, temperature=0.7)
    return response.choices[0].message.content.strip()

def simulate(user, condition="normal"):
    """Let one simulated student chat with StudyBot until the goals are done or MAX_TURNS is reached."""
    turns = []
    history = []
    ended_by = "max_turns"
    programs = ", ".join(user["target_programs"]) or "open"
    print(f"\n=== {user['id']} ({user['name']}, {user['interest_type']}: {programs}) ===")

    for number in range(1, MAX_TURNS + 1):
        message = student_message(user, turns)
        wants_to_end = END_SIGNAL in message and len(turns) > 0
        message = message.replace(END_SIGNAL, "").strip()
        # A goodbye that still asks something is no real goodbye: StudyBot answers it first.
        finished = wants_to_end and "?" not in message

        if finished:
            ended_by = "student"
            if message:
                turns.append({"turn": number, "student": message, "bot": None})
                print(f"\n[{number}] Student: {message}")
            break

        result = respond(message, history, condition)
        turns.append({
            "turn": number,
            "student": message,
            "bot": result["reply"],
            "search_query": result["query"],
            "gate": result["decision"],
            "original_reply": result["original_reply"],
            # the chunks StudyBot got for this answer, so the judge can check against exactly these
            "sources": [{"title": hit["title"], "section": hit["section"], "url": hit["url"], "text": hit["text"]}
                        for hit in result["hits"]],
        })
        history.append({"role": "user", "content": message})
        history.append({"role": "assistant", "content": result["reply"]})
        print(f"\n[{number}] Student: {message}")
        print(f"[{number}] StudyBot: {result['reply']}")

    return {
        "user_id": user["id"],
        "user": user,   # the full profile, so the judge uses exactly this person (ids repeat across user files)
        "condition": condition,
        "time": datetime.now().isoformat(timespec="seconds"),
        "user_model": USER_MODEL,
        "bot_model": CHAT_MODEL,
        "ended_by": ended_by,
        "number_of_turns": len(turns),
        "turns": turns,
    }

users = json.loads(USERS_FILE.read_text(encoding="utf-8"))
selected = [arg for arg in sys.argv[1:] if arg != "--twins"]
if selected:
    users = [user for user in users if user["id"] in selected]

OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
for user in users:
    conversation = simulate(user)
    with OUT_FILE.open("a", encoding="utf-8") as file:
        file.write(json.dumps(conversation, ensure_ascii=False) + "\n")
    print(f"\n--> {conversation['number_of_turns']} turns, ended by: {conversation['ended_by']}")