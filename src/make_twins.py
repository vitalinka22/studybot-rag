"""Study: build a simulated twin for every participant from their form answers.

1. Google Sheet "StudyBot study – participant answers", tab "Form Responses 1"
   -> File -> Download -> Comma-separated values (.csv) -> save as data/study/answers.csv
2. python src/make_twins.py                      (or: python src/make_twins.py path/to/answers.csv)

Output: data/study/twins.json, in the same format as data/simulation/users_v2.json.
Twins that already exist are kept; only new participants get a twin.
"""
import csv
import json
import sys
from pathlib import Path

from config import USER_MODEL, get_client
from gate import PROGRAM_NAMES

ANSWERS_FILE = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("data/study/answers.csv")
TWINS_FILE = Path("data/study/twins.json")

# Column names = question titles in the form (study/create_form.gs)
BFI_TITLE = "I see myself as someone who …"
AGREEMENT = {"Disagree strongly": 1, "Disagree a little": 2, "Neither agree nor disagree": 3,
             "Agree a little": 4, "Agree strongly": 5}
# BFI-10: each trait has one normal and one reversed item (reversed: 6 - answer)
BFI_ITEMS = {
    "… is reserved": ("extraversion", True),
    "… is outgoing, sociable": ("extraversion", False),
    "… is generally trusting": ("agreeableness", False),
    "… tends to find fault with others": ("agreeableness", True),
    "… tends to be lazy": ("conscientiousness", True),
    "… does a thorough job": ("conscientiousness", False),
    "… is relaxed, handles stress well": ("neuroticism", True),
    "… gets nervous easily": ("neuroticism", False),
    "… has few artistic interests": ("openness", True),
    "… has an active imagination": ("openness", False),
}
REGIONS = {"Germany": "german", "Another EU country": "non-German European", "Outside the EU": "outside the EU"}
KNOWLEDGE = {
    "Almost nothing": "knows almost nothing about studying in Germany",
    "I have read a little on the TU Berlin website": "has read a little on the TU Berlin website",
    "I know the German university system well": "knows the German university system well",
}
INTEREST_TYPES = {
    "I am interested in one specific study program": "one",
    "I am undecided between a few study programs": "several",
    "I don't have a study program in mind yet": "open",
}
DEGREES = {"Bachelor": "Bachelor", "Master": "Master", "Not sure yet": "Bachelor or Master (not sure yet)"}
GENDERS = {"male": "male", "female": "female", "diverse": "diverse", "I prefer not to answer": "not specified"}

TWIN_PROMPT = """You create the profile of a simulated "twin" of a real participant in a research study.
You get the participant's answers from a questionnaire. Add only these fields and return them as JSON:
- "name": a first name that fits the region and gender (for "diverse" or "not specified": a name used for all genders)
- "background": 2-3 sentences about the person's current situation, based only on "situation"; do not invent details
- "motivation": 1 sentence about why they are looking at TU Berlin, based on their answers
- "writing_style": 1-2 sentences about how they write chat messages, based on their personality
  values (1 = low, 5 = high) and their communication style
- "target_programs": the study programs from "programs_text", each copied EXACTLY from the list below;
  only if it is clearly the same program (same subject, not just a similar name).
  [] if the text is empty or a program is not in the list. If the degree is unclear, use the degree in "degree".

Study programs at TU Berlin:
""" + "\n".join(PROGRAM_NAMES)

client = get_client()


def personality(row):
    """Big Five values 1-5 from the 10 BFI answers: the mean of the normal and the reversed item, rounded."""
    values = {}
    for item, (trait, reversed_item) in BFI_ITEMS.items():
        answer = AGREEMENT[row[f"{BFI_TITLE} [{item}]"]]
        values.setdefault(trait, []).append(6 - answer if reversed_item else answer)
    return {trait: int(sum(pair) / 2 + 0.5) for trait, pair in values.items()}


def facts_from_form(row):
    """The parts of the twin that come directly from the form."""
    language = row["In which language would you like to chat with StudyBot?"]
    style = row["How do you usually write in chats?"]
    return {
        "id": row["Participant number"].strip().upper(),
        "role": "prospective student who wants to get admitted to TU Berlin",
        "degree": DEGREES[row["Which degree are you interested in?"]],
        "interest_type": INTEREST_TYPES[row["Which describes you best?"]],
        "age": int(row["Age"]),
        "gender": GENDERS[row["What gender identity do you identify with?"]],
        "region": REGIONS[row["Where did you get your school-leaving certificate (for a bachelor) or your first degree (for a master)?"]],
        "language": language,
        "communication_style": "formal" if style.startswith("Formal") else "informal",
        "knowledge_level": KNOWLEDGE[row["How much do you know about studying in Germany?"]],
        "personality": personality(row),
        "goals": [row[f"Goal {n}"].strip() for n in (1, 2, 3) if row[f"Goal {n}"].strip()],
        "interests": row["What are your general interests and hobbies?"].strip(),
        "secondary_goal": "",   # the real participant had no extra goal, so the twin gets none either
    }


def write_free_parts(facts, situation, programs_text):
    """Let the LLM write name, background, motivation and writing style, and map the program names."""
    request = json.dumps(facts | {"situation": situation, "programs_text": programs_text}, ensure_ascii=False, indent=2)
    response = client.chat.completions.create(
        model=USER_MODEL,
        messages=[{"role": "system", "content": TWIN_PROMPT}, {"role": "user", "content": request}],
        temperature=0.3,
    )
    text = response.choices[0].message.content.strip()
    text = text.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    return json.loads(text)


twins = {}
if TWINS_FILE.exists():
    twins = {twin["id"]: twin for twin in json.loads(TWINS_FILE.read_text(encoding="utf-8"))}

with ANSWERS_FILE.open(encoding="utf-8") as file:
    rows = list(csv.DictReader(file))

for row in rows:
    facts = facts_from_form(row)
    if facts["id"] in twins:
        print(f"{facts['id']}: twin exists, kept")
        continue
    free = write_free_parts(facts, row["What are you doing at the moment?"],
                            row["If you have study programs in mind, which ones?"])
    programs = [program for program in free.get("target_programs", []) if program in PROGRAM_NAMES]
    twin = facts | {
        "target_programs": programs,
        "name": free["name"], "background": free["background"],
        "motivation": free["motivation"], "writing_style": free["writing_style"],
        "situation": row["What are you doing at the moment?"],   # the original answer, for checking
        "programs_text": row["If you have study programs in mind, which ones?"],   # the original answer, for checking
    }
    twins[twin["id"]] = twin
    print(f"{twin['id']}: {twin['name']}, {twin['age']}, {twin['degree']} [{twin['interest_type']}] "
          f"-> {', '.join(programs) or 'open'}")
    print(f"   personality: {twin['personality']}")
    print(f"   goals: {'; '.join(twin['goals'])}")
    print(f"   programs: \"{twin['programs_text']}\" -> {', '.join(programs) or 'none'}   <- check this!")

TWINS_FILE.parent.mkdir(parents=True, exist_ok=True)
TWINS_FILE.write_text(json.dumps(list(twins.values()), ensure_ascii=False, indent=2), encoding="utf-8")
print(f"\nSaved {len(twins)} twins to {TWINS_FILE}")