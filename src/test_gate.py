"""Test the gate: does it recognize the kind of request (and the program) correctly?"""
import time

from gate import decide

TECHNOMATH = [
    {"role": "user", "content": "Can you give me more details about the Technomathematics bachelor?"},
    {"role": "assistant", "content": "The Technomathematics, B.Sc. program combines mathematics and engineering. It has 180 credit points."},
]
ARCHITECTURE = [
    {"role": "user", "content": "Tell me about the Architecture bachelor."},
    {"role": "assistant", "content": "The Architecture, B.Sc. program focuses on planning and designing buildings."},
]

# Each test: (message, conversation so far, expected type, expected program or None)
TESTS = [
    ("How many credit points does the Electrical Engineering bachelor have?", [], "program", "Electrical Engineering, B.Sc."),
    ("Can I take a semester abroad?", TECHNOMATH, "program", "Technomathematics, B.Sc."),
    ("I like to paint and I like sports. Which bachelor would you recommend?", [], "recommendation", None),
    ("What is the difference between the Mathematics and the Technomathematics bachelor?", [], "program", "Mathematics, B.Sc."),
    ("How do I apply with a foreign school certificate?", [], "general", None),
    ("When is the application deadline?", [], "unclear", None),
    ("What's the weather in Berlin today?", [], "off_topic", None),
    ("Wie viele Leistungspunkte hat der Master Luft- und Raumfahrttechnik?", [], "program", "Aeronautics and Astronautics, M.Sc."),
    ("What about Computer Science instead?", ARCHITECTURE, "program", "Computer Science, B.Sc."),
]

passed = 0
for number, (question, history, expected_type, expected_program) in enumerate(TESTS, start=1):
    decision = decide(question, history)
    correct = decision["type"] == expected_type and (expected_program is None or decision["program"] == expected_program)
    if correct:
        passed += 1
    print(f"{number}. {'PASS' if correct else 'FAIL'}  {question}")
    print(f"     type: {decision['type']} (expected: {expected_type})   program: {decision['program']}")
    print(f"     query: {decision['query']}")
    if decision["reply"]:
        print(f"     reply: {decision['reply']}")
    time.sleep(1)

print(f"\nScore: {passed}/{len(TESTS)}")