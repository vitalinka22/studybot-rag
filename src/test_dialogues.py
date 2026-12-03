"""Test conversations: whole dialogues run automatically through StudyBot, with simple checks.

Run:  python src/test_dialogues.py          (history windows as in the code)
      python src/test_dialogues.py 10 20    (gate sees 10 messages, answer sees 20)
"""
import sys
import time

import answer
import gate
from answer import respond

if len(sys.argv) == 3:
    gate.MAX_HISTORY = int(sys.argv[1])
    answer.MAX_HISTORY = int(sys.argv[2])


def turn(message, kind=None, program=None, has_any=(), has_none=()):
    """One user message and what we expect: the gate's type and program, and words in the reply.
    None or () means: don't check this."""
    return {"message": message, "type": kind, "program": program, "has_any": has_any, "has_none": has_none}


DIALOGUES = [
    ("1. Follow-up about one program (Adnan)", [
        turn("Can you give me more details about Technomathematics, B.Sc.?", "program", "Technomathematics, B.Sc."),
        turn("Can I take a semester abroad?", "program", "Technomathematics, B.Sc.",
             has_none=["Business Mathematics", "Computer Science"]),
    ]),
    ("2. Short follow-up: bachelor -> master", [
        turn("How many credit points does the Electrical Engineering bachelor have?", "program", "Electrical Engineering, B.Sc."),
        turn("And the master?", "program", "Electrical Engineering, M.Sc.", has_any=["120"]),
    ]),
    ("3. Recommendation (Adnan)", [
        turn("I like to paint and I like sports. Which bachelor would you recommend me to apply for?", "recommendation",
             has_none=["cannot recommend"]),
    ]),
    ("4. Unclear question, then the user answers the bot", [
        turn("When is the application deadline?", "unclear"),
        turn("For the Electrical Engineering master.", "program", "Electrical Engineering, M.Sc."),
    ]),
    ("5. Follow-up in German", [
        turn("Wie viele Leistungspunkte hat der Master Luft- und Raumfahrttechnik?", "program", "Aeronautics and Astronautics, M.Sc."),
        turn("Und kann ich ihn auf Englisch studieren?", "program", "Aeronautics and Astronautics, M.Sc.",
             has_any=[" und ", " der ", " ist "]),
    ]),
    ("6. Topic switch", [
        turn("Tell me about the Architecture bachelor.", "program", "Architecture, B.Sc."),
        turn("What about Computer Science instead?", "program", "Computer Science, B.Sc."),
    ]),
    ("7. Long chain: 5 follow-ups, switch, and back (gate window)", [
        turn("Tell me about the Mathematics bachelor.", "program", "Mathematics, B.Sc."),
        turn("How long does it take?", "program", "Mathematics, B.Sc."),
        turn("Is it taught in English?", "program", "Mathematics, B.Sc."),
        turn("Do I need to do an internship?", "program", "Mathematics, B.Sc."),
        turn("Can I study abroad?", "program", "Mathematics, B.Sc."),
        turn("What are the admission requirements?", "program", "Mathematics, B.Sc."),
        turn("What about Architecture?", "program", "Architecture, B.Sc."),
        turn("Which language is it taught in?", "program", "Architecture, B.Sc."),
        turn("How long does it take?", "program", "Architecture, B.Sc."),
        turn("OK, back to the first program I asked about. When can I start?", "program", "Mathematics, B.Sc."),
    ]),
    ("8. Personal information from turn 1 (answer window)", [
        turn("Hi! I'm from Nigeria and I have a bachelor's degree in Computer Science. "
             "I want to do a master's in Computer Engineering."),
        turn("Is the program taught in English?"),
        turn("How long does it take?"),
        turn("Do I need to do an internship?"),
        turn("Which documents do I need for my application?",
            has_any=["Nigeria", "uni-assist", "international applicant", "foreign university", "degree from abroad"]),
    ]),
    ("9. More recommendations", [
        turn("I love animals and nature. What could I study?", "recommendation", has_none=["cannot recommend"]),
    ]),
    ("10. More recommendations", [
        turn("I want to use technology to help people. Which bachelor fits me?", "recommendation", has_none=["cannot recommend"]),
    ]),
    ("11. More recommendations", [
        turn("I'm interested in climate change and cities. What should I study?", "recommendation", has_none=["cannot recommend"]),
    ]),
]


def check(expected, result):
    """Compare one turn with what we expected. Returns a list of problems (empty = PASS)."""
    problems = []
    decision = result["decision"]
    if expected["type"] and decision["type"] != expected["type"]:
        problems.append(f"gate type is {decision['type']}, expected {expected['type']}")
    if expected["program"] and decision["program"] != expected["program"]:
        problems.append(f"gate program is {decision['program']}, expected {expected['program']}")
    reply = result["reply"].lower()
    if expected["has_any"] and not any(word.lower() in reply for word in expected["has_any"]):
        problems.append(f"the reply mentions none of {list(expected['has_any'])}")
    for word in expected["has_none"]:
        if word.lower() in reply:
            problems.append(f"the reply mentions '{word}'")
    return problems


# Safety check before spending API calls: every expected program must exist in the database.
expected_programs = {t["program"] for name, turns in DIALOGUES for t in turns if t["program"]}
missing = expected_programs - set(gate.PROGRAM_NAMES)
if missing:
    for program in sorted(missing):
        first_word = program.split()[0]
        similar = [name for name in gate.PROGRAM_NAMES if first_word in name]
        print(f"Not in the database: {program}   (similar: {similar})")
    sys.exit("Fix these names in DIALOGUES first.")

print(f"History windows: gate {gate.MAX_HISTORY}, answer {answer.MAX_HISTORY} messages\n")

turns_passed = 0
turns_total = 0
dialogues_passed = 0
seconds = []

for name, turns in DIALOGUES:
    print(f"=== {name} ===")
    history = []
    dialogue_ok = True
    for number, expected in enumerate(turns, start=1):
        started = time.time()
        result = respond(expected["message"], history)
        seconds.append(time.time() - started)
        history.append({"role": "user", "content": expected["message"]})
        history.append({"role": "assistant", "content": result["reply"]})

        problems = check(expected, result)
        turns_total += 1
        if problems:
            dialogue_ok = False
        else:
            turns_passed += 1
        decision = result["decision"]
        print(f"\n{number}. {'FAIL' if problems else 'PASS'}  You: {expected['message']}")
        print(f"   gate: {decision['type']}, program: {decision['program']}, query: {decision['query']}   ({seconds[-1]:.1f} s)")
        for problem in problems:
            print(f"   ! {problem}")
        print(f"   StudyBot: {result['reply']}")
        time.sleep(1)
    if dialogue_ok:
        dialogues_passed += 1
    print(f"\n--- {name}: {'PASS' if dialogue_ok else 'FAIL'} ---\n")

print(f"History windows: gate {gate.MAX_HISTORY}, answer {answer.MAX_HISTORY} messages")
print(f"Turns:     {turns_passed}/{turns_total} PASS")
print(f"Dialogues: {dialogues_passed}/{len(DIALOGUES)} PASS")
print(f"Answer time: average {sum(seconds) / len(seconds):.1f} s, slowest {max(seconds):.1f} s")