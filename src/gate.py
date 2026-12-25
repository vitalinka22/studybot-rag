"""The gate: decides what kind of request a message is, before StudyBot searches and answers."""
import json
import sqlite3

from config import CHAT_MODEL, get_client

PROGRAMS_DB = "data/processed/programs.db"
MAX_HISTORY = 10  # how many earlier messages the gate sees (5 questions + 5 answers)
TYPES = ["program", "recommendation", "general", "unclear", "off_topic"]

client = get_client()


def load_program_names():
    """All program names from the database, e.g. 'Technomathematics, B.Sc.'."""
    connection = sqlite3.connect(PROGRAMS_DB)
    names = [row[0] for row in connection.execute("SELECT name FROM programs ORDER BY name")]
    connection.close()
    return names


PROGRAM_NAMES = load_program_names()
PROGRAM_LIST = "\n".join(PROGRAM_NAMES)

GATE_PROMPT = f"""You are the first step of StudyBot, the chatbot of TU Berlin. You do NOT answer the user.
You decide what kind of request the latest message is, and you prepare the search.

Return only a JSON object with these fields:
- "type": one of these values:
        "program": the message is about one or more specific study programs the user names or talked about,
            also when the user wants to compare them (e.g. "Is X or Y better for me?"). This includes follow-up questions
            about the program the conversation is about, e.g. "Can I study abroad?" after talking about it.
                           If the user switches to another program (e.g. "And what about Mathematics?"), use the new program.
               If the user names a program without a degree, keep the degree from the conversation:
               after talking about a bachelor, the bachelor of the new program is meant.
        "recommendation": the user wants advice on which programs fit them, without naming specific programs
            (e.g. "I like painting and sports, what should I study?").
    "general": a question about studying or applying at TU Berlin that is not about one specific program.
    "unclear": you cannot help without more information, e.g. "When is the deadline?" when no program
               is known from the conversation, or "Technomathematics" as the first message, when nothing
               shows whether the user means the bachelor or the master.
    "off_topic": the message has nothing to do with studying at TU Berlin.
- "programs": for "program", a list with every program the message is about (usually one), each name copied
             EXACTLY as it is written in the list below, with the same words, commas and degree
             (e.g. ["Technomathematics, B.Sc."]). Never shorten, translate or reword a name.
             For a follow-up question about all programs the conversation compares, list all of them.
             For all other types: [].
- "query": a complete search query in English. Use the conversation to fill in missing information,
           and translate German program names into their English names.
- "general_query": the same search query, but without the name of the specific program, so that it
           finds general TU pages. Keep the degree (bachelor's or master's). If the question is about
           language requirements or language certificates, write it for applicants with an international
           (foreign) school or university certificate, because the TU pages about language requirements
           are written for them (e.g. "Recognized German language certificates for bachelor's programs
           for applicants with an international school certificate").
- "language": the language of the latest message, e.g. "English" or "German".
- "reply": only for "unclear" and "off_topic": a short, friendly reply written in that language.
           For "unclear", ask for the missing information. Otherwise null.

Study programs at TU Berlin:
{PROGRAM_LIST}"""


def decide(question, history):
    """Ask the LLM what kind of request the latest message is. Returns a dictionary with the decision."""
    conversation = "\n".join(f"{turn['role']}: {turn['content']}" for turn in history[-MAX_HISTORY:])
    messages = [
        {"role": "system", "content": GATE_PROMPT},
        {"role": "user", "content": f"Conversation so far:\n{conversation or '(none)'}\n\nLatest message: {question}"},
    ]
    response = client.chat.completions.create(model=CHAT_MODEL, messages=messages, temperature=0)
    text = response.choices[0].message.content.strip()
    text = text.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    try:
        decision = json.loads(text)
    except json.JSONDecodeError:
        decision = {}

    kind = decision.get("type")
    if kind not in TYPES:
        kind = "general"
    programs = decision.get("programs") or []
    if isinstance(programs, str):          # the LLM sometimes writes one name instead of a list
        programs = [programs]
    programs = [program for program in programs if program in PROGRAM_NAMES]   # only real names
    if kind == "program" and not programs:
        kind = "general"
    reply = decision.get("reply") or ""
    if kind in ["unclear", "off_topic"] and not reply:
        kind = "general"

    return {
        "type": kind,
        "programs": programs if kind == "program" else [],
        "program": programs[0] if kind == "program" else None,   # the first one, for code that expects one program
        "program_guess": decision.get("programs"),
        "query": decision.get("query") or question,
        "general_query": decision.get("general_query") or decision.get("query") or question,
        "language": decision.get("language"),
        "reply": reply if kind in ["unclear", "off_topic"] else "",
    }