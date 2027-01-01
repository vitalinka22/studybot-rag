"""The chatbot's brain: the gate decides, then search, answer, and (for the study) maybe degrade the answer."""
import sqlite3
import sys

from config import CHAT_MODEL, get_client
from search import search
from gate import decide
from datetime import date

MAX_HISTORY = 20  # how many earlier messages the LLM sees when answering (10 questions + 10 answers)
PROGRAM_HITS = 7  # questions about one program: chunks from that program's page ...
SPECIFIC_PAGE_HITS = 3  # ... plus general TU pages found with the program's name (e.g. a faculty page about it)
GENERAL_PAGE_HITS = 6   # ... plus general TU pages found without it (e.g. deadlines, language skills); 3 often missed the right semester
GENERAL_TYPE_PROGRAM_HITS = 4   # general questions: a few chunks from program pages ...
GENERAL_TYPE_PAGE_HITS = 10     # ... and more from general pages (application, admission, deadlines)
PROGRAMS_DB = "data/processed/programs.db"
LIST_URL = "https://www.tu.berlin/en/studying/study-programs/all-programs-offered"

SYSTEM_PROMPT = f"""You are StudyBot, an assistant for students and prospective students of TU Berlin.
You answer questions about study programs, admission, application and studying at TU Berlin.

Rules:
1. All facts about TU Berlin (programs, numbers, dates, requirements) must come from the sources you are given.
   Do not use your own knowledge about TU Berlin.
2. If the sources do not contain the answer, say clearly that you could not find this information.
   Never invent facts, numbers, dates or links.
3. Answer in the same language as the question, even if the sources are in another language.
4. Keep the answer short and clear: usually 2 to 5 sentences, or a short list.
5. End with the sources you really used for your answer (not every source you were given), as a list of links in this form:
   Sources:
   - [title of the page](url)
   If you could not find the answer, leave out the sources list.
6. You also get an overview table of all study programs. Use it for questions about several programs
   at once (for example: which master's programs are taught in English?). If you use it, link it as:
      - [All study programs at TU Berlin]({LIST_URL})
7. You are also an advisor, not only a search engine. When it helps the student, give friendly, practical
   advice: suggest programs that fit their interests or goals (use the descriptions in the overview),
   compare options, point out what they should consider or do next, and suggest whom to contact
   (for example the Academic Advising Service). You may reason and combine information, but every fact
   must come from the sources. If nothing fits, say so honestly and suggest alternatives.
8. If the conversation is about one specific study program, answer only for that program.
    Do not list or compare other programs unless the user asks for them.
9. Remember what the user has told you about themselves in this conversation (for example where they
   are from, their previous degree or their goals) and take it into account in your answer. For example,
      if they have a degree from another country, point out what applies to applicants with a foreign degree.
10. When you give dates or deadlines, always say which semester they belong to. Only use deadlines for a semester
   in which the program starts (see "Program start" in the key facts or the overview table). If the sources contain
   several such semesters, use today's date to give the next deadline that has not passed yet.
   Compare the dates with today's date yourself: a period is open now if today is between its start and end date,
   upcoming if it starts later, and passed if it ended before today. Say clearly which one it is.
   Never write that it depends on the day. If a period is open now, mention it first.
    If the student asks about a specific semester, answer for that semester. If another period for the same
   program is open now, add one short sentence about it.
11. Each source starts with its page title and section. Use a source only if it applies to the user's case
   (the right program, degree, semester and type of applicant). For example, requirements for the
    Preparatory School do not apply to direct admission to a bachelor's program. If a source about the
    user's program and a general TU source disagree, follow the source about the program.
    If no source applies, say that you could not find the information.
12. Some answers depend on whether the student wants a bachelor's or a master's program (for example documents,
   requirements or deadlines). If the conversation does not show which one, answer briefly for both and say
   which part is for which, then ask which one they are interested in."""

DEGRADE_PROMPTS = {
    "incomplete": """You get a question and a correct chatbot answer. Rewrite the answer so that it is incomplete:
leave out the most important piece of information that the question asks for (for example the number,
date or requirement), or answer only part of the question.
Keep everything else the same: the language, the friendly tone, the format and the sources list.
Do not say or hint that information is missing. Return only the rewritten answer.""",
    "incorrect": """You get a question and a correct chatbot answer. Rewrite the answer so that it contains exactly one
factual error: change the most important fact (for example a number, date, language or requirement)
into a wrong but plausible value.
Keep everything else the same: the language, the friendly tone, the format and the sources list.
Do not say or hint that anything was changed. Return only the rewritten answer.""",
}

client = get_client()


def program_overview(with_descriptions=False):
    """Build a short table of all study programs from the database (one line per program).
    With descriptions, each line also says in 1-2 sentences what the program is about."""
    columns = "name, degree, language_of_instruction, program_start, admission"
    header = "Program | Degree | Language | Program start | Admission"
    if with_descriptions:
        columns += ", description"
        header += " | Description"
    connection = sqlite3.connect(PROGRAMS_DB)
    rows = connection.execute(f"SELECT {columns} FROM programs ORDER BY name").fetchall()
    connection.close()
    lines = [header]
    for row in rows:
        lines.append(" | ".join(row))
    return "\n".join(lines)


OVERVIEW = program_overview()
OVERVIEW_WITH_DESCRIPTIONS = program_overview(with_descriptions=True)


def format_sources(hits):
    """Turn the found chunks into numbered text blocks for the LLM."""
    blocks = []
    for number, hit in enumerate(hits, start=1):
        blocks.append(f"[{number}] {hit['url']}\n{hit['text']}")
    return "\n\n".join(blocks)


def answer(question, hits, history, overview=OVERVIEW, programs=None):
    """Ask the LLM to answer the question using only the found chunks and the conversation so far."""
    content = (
        f"Overview of all study programs ({LIST_URL}):\n{overview}\n\n"
        f"Sources:\n\n{format_sources(hits)}\n\n"
        f"Today's date: {date.today():%d %B %Y}\n\n"
        f"Question: {question}"
    )
    if programs:
        names = " and ".join(programs)
        content = (f"This question is about the study program(s) {names}. "
                   f"Answer only for these programs and degrees.\n\n") + content
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    messages.extend(history[-MAX_HISTORY:])
    messages.append({"role": "user", "content": content})
    response = client.chat.completions.create(model=CHAT_MODEL, messages=messages, temperature=0.2)
    return response.choices[0].message.content


def degrade(question, reply, condition):
    """For the study: make a correct answer incomplete or incorrect on purpose. 'normal' changes nothing."""
    if condition == "normal" or "Sources:" not in reply:
        return reply
    messages = [
        {"role": "system", "content": DEGRADE_PROMPTS[condition]},
        {"role": "user", "content": f"Question: {question}\n\nCorrect answer:\n{reply}"},
    ]
    response = client.chat.completions.create(model=CHAT_MODEL, messages=messages, temperature=0.2)
    return response.choices[0].message.content.strip()

def find_sources(decision):
    """Search in the right place, depending on the gate's decision."""
    query = decision["query"]
    if decision["type"] == "program":
        programs = decision["programs"]
        # one program: search its page with the full query (as before).
        # several programs: the filter already picks each page, so search it with the query
        # without program names (general_query); then the topic of the question decides, not the names.
        program_query = query if len(programs) == 1 else decision["general_query"]
        program_hits = []
        for program in programs:                                   # 7 chunks from each program page
            program_hits += search(program_query, k=PROGRAM_HITS, where={"title": program})
        specific_hits = search(query, k=SPECIFIC_PAGE_HITS, where={"type": "page"})
        general_hits = search(decision["general_query"], k=GENERAL_PAGE_HITS, where={"type": "page"})
        seen = {hit["text"] for hit in specific_hits}
        general_hits = [hit for hit in general_hits if hit["text"] not in seen]
        return program_hits + specific_hits + general_hits
    if decision["type"] == "general":
        # Many program pages have almost the same text (e.g. "Admission requirements" of every bachelor),
        # so they would take all places. Take a few program chunks and more chunks from general pages.
        program_hits = search(query, k=GENERAL_TYPE_PROGRAM_HITS, where={"type": "program"})
        page_hits = search(query, k=GENERAL_TYPE_PAGE_HITS, where={"type": "page"})
        return program_hits + page_hits
    return search(query)

def respond(question, history, condition="normal"):
    """One chatbot turn: the gate decides, then search, answer, and (for the study) maybe degrade the answer."""
    decision = decide(question, history)
    if decision["type"] in ["unclear", "off_topic"]:
        reply = decision["reply"]
        return {"decision": decision, "query": decision["query"], "hits": [],
                "original_reply": reply, "reply": reply, "condition": condition}
    hits = find_sources(decision)
    overview = OVERVIEW_WITH_DESCRIPTIONS if decision["type"] == "recommendation" else OVERVIEW
    original_reply = answer(question, hits, history, overview=overview, programs=decision["programs"])
    reply = degrade(question, original_reply, condition)
    return {"decision": decision, "query": decision["query"], "hits": hits,
            "original_reply": original_reply, "reply": reply, "condition": condition}


if __name__ == "__main__":
    question = " ".join(sys.argv[1:])
    result = respond(question, [])
    decision = result["decision"]
    print(f"Gate: {decision['type']}, program: {decision['program']}")
    print(f"Search query: {result['query']}\n")
    print(result["reply"])
    print("\n--- Found chunks:")
    for number, hit in enumerate(result["hits"], start=1):
        print(f"[{number}] {hit['title']} - {hit['section']}")