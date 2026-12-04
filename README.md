# StudyBot – a RAG chatbot about TU Berlin study programs

StudyBot answers questions about study programs, admission and studying at TU Berlin.
Its answers are based only on pages of the TU Berlin website, and it shows the source links.

Built for the bachelor thesis *"Comparing Real and LLM-Simulated Users in Chatbot Evaluation:
Behavioural Similarity, Quality Judgments, and Sensitivity to Answer Degradation"*
(Quality and Usability Lab, TU Berlin).

## Architecture

### Answering a message

```mermaid
flowchart TD
    U([User message]) --> G{"Gate (LLM)<br/>type, program, search query, language"}
    H1[(Conversation<br/>last 10 messages)] -.-> G

    G -- program --> SP["Filtered search<br/>7 chunks of this program<br/>+ 3 chunks of general TU pages"]
    G -- general --> SN["Normal search<br/>10 best of 3,584 chunks"]
    G -- recommendation --> SN
    G -- unclear --> R1["Gate asks back<br/>e.g. Which program do you mean?"]
    G -- off_topic --> R2["Gate replies<br/>only questions about TU Berlin"]

    SP --> A["Answer (LLM)<br/>facts only from the sources"]
    SN --> A
    O1["Overview of all 143 programs"] -.-> A
    O2["Overview with program descriptions"] -. recommendation only .-> A
    H2[(Conversation<br/>last 20 messages)] -.-> A
    G -. program hint .-> A

    A --> C{"Study condition"}
    C -- normal --> OUT([Reply shown to the user])
    C -- incomplete / incorrect --> DG["Degrade (LLM)<br/>leave out or change one fact"] --> OUT
    R1 --> OUT
    R2 --> OUT
    OUT --> LOG[("Log<br/>conversations.jsonl")]
```

### Preparing the data (once)

```mermaid
flowchart LR
    W["TU Berlin website<br/>143 program pages + 194 linked pages"] --> CH["Chunks<br/>3,584 sections"]
    CH --> E["Embeddings<br/>qwen3-embedding-4b"] --> DB[("Chroma<br/>search database")]
    W --> P[("programs.db<br/>key facts + descriptions")]
```

## How it works

1. **Data:** 143 program pages + 194 linked TU pages (crawled in November 2026, depth 2 from the
   [program list](https://www.tu.berlin/en/studying/study-programs/all-programs-offered)).
   For every program, the key facts and a short description (the first sentences of its
   "Program overview") are stored in `programs.db`.
2. **Chunks:** the pages are cut into 3,584 text pieces (one per section).
3. **Search:** every chunk is turned into an embedding (`qwen3-embedding-4b`) and stored in Chroma.
4. **Gate:** every message first goes to the gate (one LLM call). It decides the type of request
   (`program`, `recommendation`, `general`, `unclear`, `off_topic`), recognizes the program from the
   conversation, and writes a complete English search query.
5. **Paths:** questions about one program search only that program's chunks (+ 3 general pages).
   Recommendations get an overview of all programs with descriptions. Unclear questions are answered
   with a question back, off-topic messages with a short reply, both without a search.
6. **Answer:** the LLM (`gemma-4-31b-it`, via the GWDG SAIA API) answers from the found chunks and the
   program overview. All facts must come from the sources, but the bot may give advice
   (suggest programs, next steps, whom to contact).
7. **Multi-turn:** the gate sees the last 10 messages, the answer the last 20.

## Setup (once)

```bash
cd studybot-rag
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Create a file `.env` in the project folder with your GWDG API key:

```
ACADEMIC_CLOUD_CHATAI_API_KEY="your-key-here"
```

## Build the data (once, in this order)

```bash
python src/crawl_list.py        # 143 program addresses           (~30 s)
python src/crawl_programs.py    # download the program pages       (~4 min)
python src/crawl_pages.py       # download the linked TU pages     (~6 min)
python src/build_programs.py    # key facts -> data/processed/programs.db
python src/build_chunks.py      # pages -> data/processed/chunks.jsonl
python src/build_index.py       # embeddings -> data/chroma        (~4 min)
```

## Run the chatbot

```bash
streamlit run src/app.py
```

The chat opens at http://localhost:8501. Stop it with `Ctrl + C`.

There is also a Terminal version: `python src/chat.py`

## Answer conditions (for the study)

The condition is chosen in the web address. Participants do not see it.

| Address | Condition |
|---|---|
| `http://localhost:8501` | normal (default) |
| `http://localhost:8501/?condition=incomplete` | the most important information is left out |
| `http://localhost:8501/?condition=incorrect` | one important fact is changed to a wrong value |

The correct answer is always generated first. In the incomplete/incorrect conditions,
a second LLM call changes it. Both versions are logged.

## Logs

Every turn is saved in `data/logs/conversations.jsonl` (session ID, time, condition, the gate's
decision, question, search query, found chunks, original and shown answer, response time).

```bash
python src/show_logs.py         # quick overview
```

## Checks and tests

```bash
python src/check_programs.py      # questions to the programs database
python src/check_chunks.py        # look at random chunks
python src/test_search.py         # 10 test questions for the search (8/10)
python src/test_gate.py           # 9 test messages: does the gate choose the right type? (9/9)
python -u src/test_dialogues.py   # 11 test conversations with follow-ups (28/29 turns)
python src/test_recommendation.py # a recommendation question with and without descriptions
python src/test_conditions.py     # one answer in all three conditions
```

`test_dialogues.py` can also compare history windows: `python -u src/test_dialogues.py 6 6`
runs it with 6 messages for the gate and 6 for the answer.

## Project structure

```
studybot-rag/
├── .env                    # API key (never commit!)
├── requirements.txt
├── README.md
├── data/                   # all data, not in git
│   ├── raw/                # downloaded pages
│   ├── processed/          # programs.db, chunks.jsonl
│   ├── chroma/             # search database
│   └── logs/               # conversation logs
└── src/
    ├── config.py           # API connection and model names
    ├── web.py              # download pages, find links
    ├── crawl_*.py          # crawling (Day 2)
    ├── extract.py          # HTML -> clean text sections
    ├── build_*.py          # build database, chunks, search index
    ├── embeddings.py       # texts/questions -> embeddings
    ├── search.py           # find the best chunks for a question(optionally filtered)
    ├── gate.py             # decide the type of request, the program and the search query
    ├── answer.py           # gate -> search -> answer -> conditions
    ├── conversation_log.py # save every turn
    ├── app.py              # web chat (Streamlit)
    ├── chat.py             # Terminal chat (shows the gate's decision)
    ├── generate_users.py   # create the simulated users' profiles
    ├── simulate.py         # simulated users talk to StudyBot
    └── test_*.py           # tests (search, gate, dialogues, conditions)
```

## Notes

- Pages whose address contains `/alumni` are excluded (not about studying).
- The data is a snapshot from November 2026. To update it, run the "Build the data" steps again.
- API limits of the key: 10 requests per 10 seconds, 3,000 per hour.
- The embedding model was changed on 28 November 2026 from `multilingual-e5-large-instruct`
  (no longer available at GWDG) to `qwen3-embedding-4b`. The search index was rebuilt.