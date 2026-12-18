# PrepPilot — Intelligent Exam Preparation & Adaptive Study Planner

PrepPilot is a Streamlit + SQLite application that combines a smart study planner, a computer-based
mock examination system, performance analytics and an **adaptive revision scheduler**. After every mock
test it recalculates chapter priorities and proposes a revised timetable, explaining what changed and why.

Everything runs locally and offline. No paid APIs are used.

## Features

| Area | What it does |
|---|---|
| Setup after sign-up | 1) your details (course, semester) → 2) choose your subjects from the course library and set each exam date → 3) study routine → 4) timers & tests → 5) build the prep plan; revision is scheduled automatically before each exam |
| Subject library | 93 subjects with 523 chapters for MBA, BBA, B.Com, LLB / BA LLB, B.Tech (first year, CSE, ECE, Mechanical), BCA, B.Sc and BA; chapters, hours and difficulty are editable before saving, and any subject can also be added manually |
| Editable dashboard | Change days left, exam date or priority of each subject directly on the dashboard; the plan rebuilds and each subject shows its phase (Study → Revision → Final revision) |
| Your own settings | Exact start time, hours per day or different hours per weekday, rest days, one-off date changes, session and break length, Pomodoro times, test defaults (questions, minutes per question, negative-marking fraction), flashcard repeat days |
| Authentication | Registration with validation, duplicate-email check, PBKDF2-SHA256 password hashing with a per-user salt, sessions, logout |
| Dashboard | Next exam countdown, syllabus completion, average mock score, study hours, streak, today's schedule, chapters needing attention, weekly activity chart |
| Subjects & Syllabus | Add/edit/delete subjects (exam date, marks, duration, priority, difficulty, target) and chapters (hours, difficulty 1–5, completion %, revision status) |
| Study Planner | Automatic timetable, daily and weekly views, mark complete, reschedule, missed sessions, rest days, per-date availability, regenerate |
| Mock Exams | Subject-wise, chapter-wise, full syllabus and custom tests; persistent deadline timer; question navigation panel; mark for review; auto-submit; duplicate-submit protection |
| Question Bank | Add/edit/delete, filter, bookmark, CSV import with row-level validation, CSV template, export; 62 sample questions |
| Results | Marks, percentage, accuracy, correct/incorrect/unattempted, time taken, chapter-wise performance, full answer review, PDF report |
| Adaptive engine | Priority = 0.30·Urgency + 0.35·Weakness + 0.20·Remaining + 0.15·Difficulty; proposal with plain-language explanations; accept or keep current |
| Analytics | Score trend, subject averages, chapter accuracy, daily hours, weekly heatmap, syllabus donut, completed vs missed, strongest/weakest subject; subject and date filters |
| Revision Centre | Incorrect answers, review flags, bookmarks, weak and due chapters, flashcards with spaced repetition (1 / 3 / 7 days), retake-incorrect test |
| Study Timer | Pomodoro timer based on timestamps (no blocking loops), start/pause/reset, subject selection, automatic logging |
| Study Materials | PDF upload with safe filenames, PyMuPDF text extraction, search with page numbers, personal notes, keyword-based extractive summary |

## Installation and launch

Works on **Python 3.9 or newer** (3.11+ recommended). Tested on 3.9, 3.11 and 3.13.

```bash
cd PrepPilot
python3 -m venv .venv
# Windows: .venv\Scripts\activate      macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Using a virtual environment (`.venv`) is strongly recommended, so packages installed for other
projects don't clash with PrepPilot's.

### Troubleshooting

**`ImportError: reportlab requires 3.10+`.** An older Python (for example macOS's built-in 3.9) has
ReportLab 5 installed, which needs Python 3.10+. Install the pinned version and run again:

```bash
pip install --force-reinstall -r requirements.txt
```

**`streamlit: command not found`.** Run `python3 -m streamlit run app.py` instead.

The browser opens at `http://localhost:8501`. The database (`data/preppilot.db`) is created
automatically on the first run.

**After signing up:** PrepPilot asks for your details, lets you choose your subjects from your course
(or add your own), asks for your study routine and timer settings, and then builds your prep plan. Everything can be changed later in **Settings**
(Study routine, Timers & tests, Data), the **Study Planner** and **Subjects & Syllabus**.

**Demo content:** Settings → Data can add demo subjects and remove them again (**Remove demo data**),
or erase everything and start fresh (**Erase all my data**). Mock tests need questions: 62 sample
questions are included for Financial Management, Business Law and Cost Accounting; add questions for
your other subjects in the Question Bank (manually or by CSV).

**Updating from an older version:** your existing database is upgraded automatically and nothing is
lost. On the next login the setup wizard opens once so you can enter your own values; you can skip it.

## Running the tests

```bash
python -m pytest -q
```

50 automated tests cover registration and login, data isolation between students, subject/chapter
CRUD, schedule validity (availability limits, exam dates, rest days, zero-hour days, breaks, revision),
scoring with negative marking, submission and duplicate submission, timer expiry, insufficient
questions, adaptive recommendations, CSV import (valid and invalid), sample bank validity, PDF
reports, spaced repetition, the study streak, PDF materials, data persistence across restarts, the
student's own settings (start time, weekday hours, negative marking, flashcard days), demo removal,
full reset, the automatic upgrade of an older database, the course subject library, course detection,
saving library subjects, and editing exam dates.

## Project structure

```text
PrepPilot/
├── app.py                     # entry point: login, sidebar, page routing
├── requirements.txt
├── .streamlit/config.toml     # theme colours, telemetry off, upload limit
├── database/
│   └── db_manager.py          # schema, connections, parameterized query helpers
├── services/                  # business logic (no Streamlit code)
│   ├── catalog.py             # course subject library (subjects, chapters, hours)
│   ├── authentication.py      # PBKDF2 hashing, register/login, profile
│   ├── subject_service.py     # subjects, chapters, settings, availability, demo data
│   ├── scheduler.py           # timetable generation, complete/reschedule/missed
│   ├── adaptive_engine.py     # priority scores, chapter accuracy, proposals
│   ├── exam_engine.py         # question selection, timed tests, scoring
│   ├── question_service.py    # question bank CRUD and CSV import/export
│   ├── revision_service.py    # revision items, bookmarks, flashcards
│   ├── study_service.py       # study logs, hours, streak
│   ├── analytics_service.py   # data for the analytics page
│   ├── material_service.py    # PDF storage, extraction, search, summary
│   └── report_generator.py    # ReportLab PDF report
├── views/                     # one file per page, setup wizard (setup.py), shared forms (forms.py)
├── assets/styles.css
├── data/sample_questions.csv  # 62 sample practice questions
├── uploads/                   # uploaded PDFs (one folder per user)
├── tests/                     # pytest suite
└── docs/
    ├── PROJECT_REPORT.md      # abstract, design, algorithms, testing, viva Q&A
    ├── database_schema.sql
    └── diagrams/              # architecture, DFD, ERD, adaptive loop (PNG + Mermaid)
```

## CSV format for importing questions

```text
subject,chapter,question_text,option_a,option_b,option_c,option_d,correct_answer,explanation,difficulty,marks
```

`correct_answer` is A–D, `difficulty` is Easy/Medium/Hard, and `explanation`, `difficulty` and `marks`
are optional. Invalid rows are listed with their row number and skipped. Valid rows can still be imported.
Download a template from **Question Bank → Import / export CSV**.

## Notes

* The sample questions are **practice material** and are labelled as such. They were written for this
  project (Indian Contract Act 1872, Sale of Goods Act 1930, Negotiable Instruments Act 1881,
  Partnership Act 1932, and standard FM and Cost Accounting formulae). Check them against your syllabus.
* The keyword summary of PDFs is a reading aid. It is not verified or guaranteed to be accurate.
* A login lasts for the browser session. Refreshing the page asks you to log in again, but no data is lost.

See `docs/PROJECT_REPORT.md` for the full academic documentation.
