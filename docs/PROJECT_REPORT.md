# PrepPilot: Intelligent Exam Preparation & Adaptive Study Planner

**Project report** · Python 3.9+ · Streamlit · SQLite · Pandas · Plotly · PyMuPDF · ReportLab

---

## 1. Abstract

Students preparing for semester examinations usually plan their study time by hand and practise with
mock tests that are disconnected from that plan. As a result, weak topics found in a mock test rarely
change how the next week of study is spent. **PrepPilot** is a desktop-browser application written in
Python that combines a syllabus tracker, an automatic study timetable, a computer-based mock
examination system, performance analytics, a revision centre with spaced-repetition flashcards, a
Pomodoro timer and a PDF study-material manager.

The main contribution is an **adaptive study planning algorithm**. After every mock test the system
measures accuracy for each chapter and calculates a normalised priority score from exam urgency (30%),
weakness (35%), remaining syllabus (20%) and chapter difficulty (15%). It then generates a revised
timetable, explains each change in plain language (for example, *"245 additional minutes have been
recommended for Working Capital Management because your recent mock test accuracy was 0%"*), and lets the
student accept the revision or keep the current plan. Completed sessions and past results are never
changed.

The application uses Streamlit for the interface, SQLite with foreign keys and parameterized queries for
storage, PBKDF2 for password security, Plotly for interactive charts, PyMuPDF for PDF text extraction and
ReportLab for downloadable reports. It runs fully offline. A suite of 50 automated tests checks the
scheduling rules, scoring, timer expiry, CSV validation, data isolation and persistence.

## 2. Problem statement

1. **Static plans.** Students make timetables once and do not update them when their performance changes.
2. **Disconnected practice.** Mock test results are not used to decide what to study next.
3. **Poor time allocation.** Students often spend time on comfortable topics instead of weak ones that
   have an exam coming soon.
4. **Scattered tools.** Timers, notes, question banks and progress records live in different places, so
   there is no single, reliable picture of preparation.
5. **No feedback loop.** Without data, a student cannot tell which subjects are improving or which study
   habits are inconsistent.

The problem is to build one integrated, offline application that plans study time automatically,
measures performance through realistic mock tests, and uses those measurements to **re-plan study time
in a transparent way**.

## 3. Objectives

1. Provide secure, separate accounts for each student (validated registration, salted PBKDF2 hashing).
2. Let students record subjects, exam details and chapter-level progress.
3. Generate a daily and weekly timetable that respects availability, rest days, session length, breaks
   and exam dates, and that reserves revision time before each exam.
4. Conduct timed mock tests whose timer survives page reruns. Tests must submit automatically when time
   expires and must not be submitted twice.
5. Score tests accurately (including optional negative marking) and give a detailed review and a PDF report.
6. Implement an adaptive algorithm that converts mock test performance into a revised, explained timetable.
7. Visualise performance and study habits with interactive charts.
8. Support revision through mistake tracking, bookmarks, flashcards with spaced repetition and retake tests.
9. Track real study time with a Pomodoro timer and manage PDF study materials with search and notes.
10. Keep the code modular, readable and tested, so that it suits an intermediate Python student.

## 4. Scope

**In scope:** single-machine use by multiple students, offline operation, multiple-choice questions with
four options, PDF materials with a text layer, English-language interface.

**Out of scope:** online synchronisation, teacher accounts, descriptive (written-answer) questions, OCR of
scanned PDFs, and AI-generated content.

## 5. Technology stack

| Technology | Purpose in PrepPilot |
|---|---|
| Python 3.9+ (3.11+ recommended) | Core language |
| Streamlit | Web interface, session state, fragments for the live timers |
| SQLite (`sqlite3`) | Relational database with foreign keys |
| Pandas | Data processing for analytics, CSV parsing and validation |
| Plotly | Interactive line, bar, donut and heatmap charts |
| `datetime`, `calendar` logic | Exam countdowns, scheduling, deadlines, streaks |
| `random` | Random question selection for mock tests |
| PyMuPDF | Text extraction from uploaded PDFs |
| ReportLab | Downloadable PDF performance reports |
| `hashlib`, `secrets`, `hmac` | PBKDF2-HMAC-SHA256 hashing, random salts, constant-time comparison |
| pytest | Automated testing |

## 6. System architecture

PrepPilot follows a **three-layer architecture**:

* **Presentation layer** (`app.py`, `views/`): Streamlit pages only. They collect input and display
  results, and contain no SQL.
* **Service layer** (`services/`): all business rules, including scheduling, scoring, the adaptive engine,
  CSV validation and report generation. Services can be tested without the interface.
* **Data layer** (`database/db_manager.py`): connection handling, schema creation and parameterized query
  helpers. Foreign keys are switched on for every connection.

![System architecture](diagrams/architecture.png)

## 7. Data flow diagrams

**Level 0 (context diagram)**

![DFD level 0](diagrams/dfd_level0.png)

**Level 1**

![DFD level 1](diagrams/dfd_level1.png)

## 8. Database design

### 8.1 Entity relationship diagram

![ERD](diagrams/erd.png)

### 8.2 Tables

| Table | Purpose | Key relationships |
|---|---|---|
| `users` | Account details, password hash and salt | `email` is UNIQUE |
| `user_settings` | Daily hours, preferred time, session/break length, rest days, per-date overrides, timer settings | 1-to-1 with `users` |
| `subjects` | Exam date, marks, duration, priority, difficulty, target | `user_id → users` (CASCADE) |
| `chapters` | Estimated hours, difficulty 1–5, completion %, revision status, latest mock accuracy | `subject_id → subjects` (CASCADE) |
| `questions` | Question bank (text, 4 options, answer, explanation, difficulty, marks, sample flag) | `user_id → users` |
| `mock_tests` | One row per test, including the **persistent deadline** and status | `user_id → users` |
| `mock_test_answers` | Each question in a test, a **snapshot** of its text and answer, the choice made, review flag, marks | `mock_test_id → mock_tests`; `question_id → questions` (SET NULL) |
| `study_schedules` | Planned sessions with status `pending / completed / missed / proposed` | `subject_id`, `chapter_id` (CASCADE) |
| `study_sessions` | Actual study time from the timer, the planner or manual logs | `subject_id` (SET NULL) |
| `revision_items` | Incorrect, marked-for-review and bookmarked questions | `question_id → questions` |
| `flashcards` | Front/back, interval, next due date, last rating | `question_id` (SET NULL) |
| `study_materials` | Stored PDF path, extracted text, notes | `subject_id`, `chapter_id` (SET NULL) |

The full SQL is in `docs/database_schema.sql`.

**Design decisions**

* **Answer snapshots.** `mock_test_answers` copies each question's text, options, answer and marks, so
  editing or deleting a question later never changes a historical result.
* **Cascades vs. SET NULL.** Deleting a subject removes its chapters and planned sessions (CASCADE), but
  logged study time and study materials are kept (SET NULL) because they are history.
* **Per-user isolation.** Every student-specific query includes `user_id = ?`, which is checked
  automatically in `test_users_cannot_see_each_others_data`.
* **Security.** Only `?` placeholders are used, never string formatting of user input, which prevents
  SQL injection.

### 8.3 Student-controlled settings

Every value that depends on the student is entered by the student and stored in `user_settings`:
study hours per day (or different hours for each weekday), the exact start time of the first session,
rest days, one-off date changes, session and break length, Pomodoro focus and break time, mock test
defaults (number of questions, minutes per question, negative-marking fraction of ¼, ⅓, ½ or full
marks), and flashcard repeat intervals. New accounts go through a five-step **setup wizard**:
your details → choose subjects → study routine → timers & tests → build prep plan.

**Course subject library (`services/catalog.py`).** 93 subjects with 523 chapters for MBA, BBA, B.Com,
LLB / BA LLB, B.Tech (first year, CSE, ECE, Mechanical), BCA, B.Sc and BA. The course typed at sign-up
("mba", "B.Com (Hons)", "BA LLB"…) is matched to a library course; the student ticks their subjects,
sets each exam date and edits the suggested chapters and hours before saving. Law subjects use the new
criminal laws (Bharatiya Nyaya Sanhita, Bharatiya Nagarik Suraksha Sanhita and Bharatiya Sakshya
Adhiniyam, 2023) and the four labour codes.

**Editable dashboard.** The "Your exams" table lets the student change days left, exam date or priority;
saving rebuilds the plan. Each subject shows its phase: Study, then Revision (last 7 days), then Final
revision (last 2 days). Older databases are upgraded automatically
with `ALTER TABLE`, so no existing data is lost.

## 9. Module descriptions

| Module | Responsibility |
|---|---|
| `app.py` | Page configuration, database initialisation, login/registration screen, sidebar navigation, logout, banner for a test in progress, automatic submission of expired tests on every load |
| `services/authentication.py` | Input validation, duplicate-email check, PBKDF2 (200,000 iterations, 16-byte salt), login, profile and password change |
| `services/subject_service.py` | Subject and chapter CRUD, hour-weighted completion, settings, rest days, per-date availability, demo data |
| `services/scheduler.py` | Timetable generation (`build_plan`), saving, regenerating, marking missed, completing (logs time and advances completion), rescheduling with validation |
| `services/adaptive_engine.py` | Factor normalisation, priority formula, chapter accuracy update, weak-chapter detection, proposal creation, change explanations, accept/discard |
| `services/exam_engine.py` | Random selection, test creation with deadline, answer saving with deadline check, scoring, atomic submission, auto-submit, revision-item and flashcard creation |
| `services/question_service.py` | Question CRUD, filters, CSV parsing with row-level errors, import, template, export, sample bank loading |
| `services/revision_service.py` | Revision items, bookmarks, chapters due for revision, flashcards and spaced repetition |
| `services/study_service.py` | Logging study time, total hours, daily minutes, streak |
| `services/analytics_service.py` | DataFrames for every analytics chart, with subject and date filters |
| `services/material_service.py` | Safe filenames, PDF validation, PyMuPDF extraction with page markers, search, notes, keyword summary |
| `services/report_generator.py` | ReportLab PDF with summary, chapter table and answer review |
| `services/catalog.py` | Course subject library and course detection |
| `views/setup.py` | Five-step setup after sign-up: details, subjects, routine, timers & tests, build plan |
| `views/forms.py` | Shared forms: study routine, date changes, timers & tests, subject with all its chapters |
| `views/*.py` | One Streamlit page per sidebar item, plus `components.py` for shared cards, badges and chart styling |

## 10. Algorithms

### 10.1 Adaptive priority score

Every chapter that is unfinished, weak (accuracy below 60%) or not yet revised receives four factors,
each normalised to the range 0–1:

| Factor | Formula | Meaning |
|---|---|---|
| Urgency (U) | `1 − (min(days_left, 60) − 1) / 59` | 1.0 when the exam is tomorrow, 0.0 at 60 or more days. Chapters whose exam is today or over are excluded. |
| Weakness (W) | `1 − accuracy / 100` | Accuracy comes from the chapter's 20 most recent mock answers. A chapter with **no history gets a neutral 0.5**. |
| Remaining (R) | `1 − completion% / 100` | Share of the chapter still to study |
| Difficulty (D) | `(rating − 1) / 4` | Rating 1 gives 0.0 and rating 5 gives 1.0 |

```text
Priority Score = 0.30·U + 0.35·W + 0.20·R + 0.15·D
```

The subject's own settings then adjust the score slightly to give an **allocation weight**: priority
High ×1.25, Medium ×1.0, Low ×0.8; subject difficulty Hard ×1.1, Medium ×1.0, Easy ×0.9.

**Worked example (from the project brief).** Three chapters each have 8 estimated hours, are 40%
complete, have difficulty 3 and an exam in 20 days, with 5 study hours available per day.

| Subject (accuracy) | U | W | R | D | Score |
|---|---|---|---|---|---|
| Financial Management (40%) | 0.678 | 0.60 | 0.60 | 0.50 | **0.608** |
| Business Law (65%) | 0.678 | 0.35 | 0.60 | 0.50 | 0.521 |
| Cost Accounting (85%) | 0.678 | 0.15 | 0.60 | 0.50 | 0.451 |

With this input the scheduler plans exactly 300 minutes on day 1. Over the first week Financial
Management receives **475 minutes**, compared with 290 minutes each for Business Law and Cost Accounting.
Financial Management also gets the first session of each day. All three subjects are still covered
because exam dates and unfinished chapters matter too.

### 10.2 Timetable generation (`scheduler.build_plan`)

```text
for each day from today until the day before the last exam (at most 60 days):
    available = daily hours, or 0 on a rest day, or the per-date override
    if today: subtract minutes already completed today and ignore time already passed
    while at least 15 minutes remain:
        for every chapter that still needs time and whose exam is AFTER this day:
            score = priority formula recalculated for THIS day (urgency grows as the exam nears)
            value = weight / (1 + 0.5 × sessions this chapter already has today)
            if the exam is within 2 days: value × 1.5 (final-revision boost)
        pick the chapter with the highest value
        duration = min(session length, minutes left today, minutes the chapter still needs)
        reduce the chapter's remaining need and the day's available minutes
    place the sessions on the clock from the preferred start time with breaks between them
```

How much time each chapter needs:

* **New study:** `estimated hours × (1 − completion%)`.
* **Revision/practice:** `estimated hours × (0.15 + 0.35 × weakness)`, with a minimum of 30 minutes. A
  weaker chapter therefore needs more revision time. Revision is held back for the final week before the
  exam, except for weak chapters, which get practice time straight away.
* **Final revision:** every chapter gets a 30-minute slot in the last two days before its exam.

Guarantees that the tests check: the plan never exceeds available minutes, never schedules a chapter on
or after its exam date, leaves rest days and zero-hour days empty, puts at least the break length between
sessions, and marks sessions in the final two days as revision.

### 10.3 The adaptive loop after a mock test

![Adaptive loop](diagrams/adaptive_loop.png)

1. Save the results (`exam_engine.submit_test`).
2. Update chapter-level accuracy: correct answers ÷ questions asked, over the chapter's 20 most recent answers.
3. Identify weak chapters (below 60%).
4. Recalculate priority scores.
5. Generate a new plan and store it with status `proposed`. The current timetable is not touched.
6. Compare the minutes per chapter for the next 7 days, current vs. proposed, and explain every change of
   15 minutes or more. The reason given is low accuracy, a near exam, unfinished syllabus or a relative
   priority shift.

When the student **accepts**, future `pending` sessions are replaced by the proposal. Sessions that are
`completed` or `missed` are never changed. When the student **keeps** the current schedule, the proposal
is deleted.

### 10.4 Scoring

For each question: correct = `+marks`; incorrect = `−marks × 0.25` if negative marking is on, otherwise 0;
unattempted = 0.

```text
Percentage = marks obtained ÷ total marks × 100
Accuracy   = correct ÷ attempted × 100
Time taken = min(submit time, deadline) − start time
```

### 10.5 Persistent exam timer and safe submission

* On creation the test stores `deadline = start + duration` in the database. The countdown is always
  `deadline − now`, so Streamlit reruns, page refreshes and changing pages do not reset it.
* A Streamlit fragment refreshes the countdown every second. At zero it submits the test with
  `auto_submitted = 1`. Every page load also auto-submits expired tests, and saving an answer after the
  deadline is rejected by the server.
* The questions shown during a test are loaded **without** the correct answer or explanation.
* Submission runs `UPDATE … SET status='submitted' WHERE status='in_progress'` inside a transaction. A
  second submission updates zero rows and is ignored.

### 10.6 Spaced repetition

Wrong answers automatically become flashcards. After revealing the answer the student rates the card:
**Difficult → due in 1 day, Medium → 3 days, Easy → 7 days** by default; each student can change these days in Settings. Only cards with `due_date ≤ today` are shown.

### 10.7 Pomodoro timer without blocking loops

The timer stores `end_ts = now + remaining`. A fragment redraws every second using `end_ts − now`.
Pausing saves the remaining seconds. When a study phase reaches zero its minutes are logged once (a
`logged` flag prevents duplicates) and a break starts.

### 10.8 Extractive keyword summary

Words are counted after removing stop-words. Each sentence of 40–400 characters is scored by the
normalised frequency of its keywords divided by √(sentence length), and the top N sentences are shown in
their original order. The interface clearly states that the summary is not verified.

### 10.9 Password hashing

`PBKDF2-HMAC-SHA256(password, 16-byte random salt, 200,000 iterations)`. Each user has a different salt.
Logins are compared with `hmac.compare_digest`, and the same error message is shown for an unknown email
and a wrong password.

## 11. Testing and results

### 11.1 Automated tests (`python -m pytest -q` → **50 passed**)

| # | Scenario from the brief | Test(s) | Result |
|---|---|---|---|
| 1 | Registration and login | `test_registration_and_login` (valid login, wrong password, duplicate email, weak or invalid input, password not stored) | Pass |
| 2 | Adding and deleting subjects | `test_subject_and_chapter_crud` | Pass |
| 3 | Creating and editing chapters | `test_subject_and_chapter_crud` (also checks hour-weighted completion = 50%) | Pass |
| 4 | Generating a valid study schedule | `test_never_exceeds_daily_availability`, `test_no_sessions_on_or_after_exam_date`, `test_exam_already_passed_is_not_scheduled`, `test_sessions_have_breaks_and_do_not_overlap`, `test_revision_is_planned_before_exam`, `test_reschedule_rules`, `test_generate_complete_and_regenerate_keeps_history` | Pass |
| 5 | Attempting and submitting a mock exam | `test_attempt_and_submit` (answers hidden during the test, one active test only, duplicate submission ignored, no changes after submission) | Pass |
| 6 | Calculating examination scores | `test_scoring_with_negative_marking` | Pass |
| 7 | Handling timer expiration | `test_timer_expiry_auto_submits` (late answer rejected, auto-submitted, time capped at deadline) | Pass |
| 8 | Automatic schedule recommendations | `test_recommendations_after_mock_test` (weak chapter found, more minutes with the reason "accuracy was 0%", history unchanged on accept) | Pass |
| 9 | Importing valid and invalid CSV files | `test_import_valid_and_invalid_csv` (1 valid row and 3 invalid rows with reasons; wrong columns; empty file) | Pass |
| 10 | Generating PDF reports | `test_pdf_report` | Pass |
| 11 | Preserving data after restart | `test_data_persists_after_restart` (a fresh Python process reads the same database) | Pass |
| 12 | Insufficient question bank | `test_insufficient_questions` | Pass |
| 13 | Days with no study time | `test_rest_days_and_zero_hour_days_are_empty`, `test_no_available_time_gives_empty_plan` | Pass |
| — | Data isolation between students | `test_users_cannot_see_each_others_data` | Pass |
| — | Adaptive formula and normalisation | `test_priority_score_formula`, `test_factor_normalisation`, `test_lower_accuracy_gives_higher_priority`, `test_weaker_chapter_gets_more_time` | Pass |
| — | Student-controlled settings and data management | `test_own_routine_start_time_and_weekday_hours`, `test_own_flashcard_intervals`, `test_own_negative_marking_fraction`, `test_remove_demo_data_keeps_own_subjects`, `test_reset_all_data`, `test_old_database_is_upgraded_without_losing_data` | Pass |
| — | Course library and setup | `test_every_course_subject_has_chapters`, `test_sample_question_chapters_are_in_the_library`, `test_course_guessing` (10 cases), `test_add_library_subject_with_chapters`, `test_library_subject_is_not_mistaken_for_demo`, `test_editing_exam_date_moves_the_plan` | Pass |
| — | Spaced repetition, streak, PDF materials | `test_spaced_repetition_intervals`, `test_study_streak_and_hours`, `test_pdf_upload_extract_search_and_delete`, `test_non_pdf_is_rejected` | Pass |

### 11.2 Interface testing

Every page was rendered with Streamlit's `AppTest` (no exceptions). The main flows were driven in a real
browser: login and registration, starting a test, answering, marking for review, navigating, submitting,
accepting the revised schedule, flashcards, retake test, timer start/pause, completing and regenerating
planner sessions, and uploading and searching a PDF. The suite also passes on Python 3.9 (Streamlit 1.50),
on Python 3.11 with pandas 2.2, and on Python 3.13 with pandas 3.

### 11.3 Sample result

A Financial Management test in which every Working Capital Management question was answered wrongly
produced this recommendation:

> 245 additional minutes have been recommended for Working Capital Management (Financial Management)
> because your recent mock test accuracy was 0%.
> 115 fewer minutes are planned for Capital Budgeting (Financial Management) because you scored 100% in
> this chapter.

### 11.4 Screenshots

**Dashboard**

![Dashboard](screenshots/dashboard.png)

**Mock examination screen** (persistent timer, navigation panel with ✓ answered and ⚑ marked for review)

![Mock exam](screenshots/mock_exam.png)

**Results with the adaptive recommendation**

![Results and adaptive panel](screenshots/result_adaptive.png)

**Study timer**

![Study timer](screenshots/study_timer.png)

## 12. Limitations

* Login lasts only for the browser session. Refreshing the page requires logging in again (no data is lost).
* SQLite suits a single machine and is not designed for many simultaneous users over a network.
* Only four-option multiple-choice questions are supported.
* Scanned PDFs without a text layer give no extracted text, because there is no OCR.
* The keyword summary is purely statistical and may pick sentences that are not the most important.
* Chapter accuracy depends on how many questions exist for that chapter; a chapter with very few
  questions gives a noisy estimate.
* The question bank links to chapters by name, so a question's subject and chapter must match the
  syllabus names (renaming a subject or chapter in the app updates them automatically).
* The countdown refreshes once per second, so the display can lag the real time by up to one second.

## 13. Future scope

* "Remember me" login with secure, expiring tokens.
* Teacher accounts that share question banks and see class-level analytics.
* More question types (multiple correct, numerical answer, case-based).
* OCR (for example, Tesseract) for scanned PDFs, and generating questions from notes with a local model.
* Item-response theory to estimate question difficulty from student data.
* An SM-2-style spaced-repetition algorithm with ease factors.
* Calendar export (iCalendar) and reminders.
* PostgreSQL support for multi-user deployment, and a mobile-friendly layout.

## 14. Conclusion

PrepPilot shows how a modular Python application can turn raw study data into practical decisions. The
planner, exam engine and analytics share one relational database. The adaptive engine closes the loop
between practice and planning with a simple, explainable formula, and it always lets the student make
the final decision. The project uses database design, secure authentication, scheduling algorithms, data
visualisation, file handling and automated testing.

---

## 15. Common viva questions and answers

**Q1. What is the main unique feature of your project?**
The adaptive study planner. After every mock test it updates chapter accuracy, recalculates priority
scores, generates a revised timetable, and explains each change. The student can accept the revision or
keep the old plan.

**Q2. Explain the priority score formula.**
`0.30 × Urgency + 0.35 × Weakness + 0.20 × Remaining + 0.15 × Difficulty`. Each factor is first normalised
to 0–1 so that no factor dominates just because of its units. Weakness has the highest weight because the
project's goal is to respond to mock test performance.

**Q3. Why normalise the factors?**
They are measured in different units: days, percentages and a rating out of 5. Normalising puts them on
the same 0–1 scale, so the weights really mean "30%, 35%, 20% and 15% of the importance".

**Q4. What happens for a chapter with no mock test history?**
It gets a neutral weakness value of 0.5, so it is neither favoured nor ignored until real data exists.

**Q5. How do you make sure the planner never allocates more time than the student has?**
Each day starts with the available minutes (after rest days and per-date overrides, and after time already
completed today). Every session's duration is capped by the minutes left that day. Breaks are added on the
clock but are not counted as study time. A unit test checks the daily total.

**Q6. How do you avoid scheduling study after an exam has passed?**
For each day, chapters are considered only if their exam date is after that day. The urgency function also
returns "None" when the exam is today or over, so those chapters are skipped.

**Q7. Why does the timer not reset when Streamlit reruns the script?**
Streamlit reruns the whole script on every interaction, so a counter in a normal variable would reset.
Instead we store a fixed **deadline** in the database when the test starts and always display
`deadline − now`.

**Q8. How is the test auto-submitted?**
A Streamlit fragment reruns every second. When the remaining time reaches zero it calls `submit_test` with
`auto=True`. As a backup, every page load submits expired tests, and the server rejects answers saved
after the deadline.

**Q9. How do you prevent duplicate submissions?**
Submission runs `UPDATE mock_tests SET status='submitted' WHERE id=? AND status='in_progress'`. Only the
first call changes a row. A second call sees zero affected rows and returns without scoring again.

**Q10. How do you hide correct answers during the exam?**
The function that loads questions for an attempt selects only the question text, options, marks and the
student's own choice. The correct option is read from the database only for scoring and review.

**Q11. How are passwords stored?**
They are never stored. We store a random 16-byte salt and the PBKDF2-HMAC-SHA256 hash of the password with
200,000 iterations. To log in we hash the typed password with the same salt and compare the results with
`hmac.compare_digest`.

**Q12. Why use a salt and PBKDF2 instead of plain SHA-256?**
A salt makes identical passwords produce different hashes and defeats precomputed rainbow tables. The many
iterations of PBKDF2 make brute-force guessing much slower.

**Q13. How do you prevent SQL injection?**
Every query uses `?` placeholders, so `sqlite3` sends the values separately from the SQL text and user
input is never executed as SQL.

**Q14. How is each student's data kept separate?**
Every student-specific table has a `user_id` (or is reached through one), and every query includes
`WHERE user_id = ?` with the logged-in user's id. A test confirms that one user cannot open another user's
test or question.

**Q15. Why did you enable foreign keys explicitly?**
SQLite does not enforce foreign keys unless `PRAGMA foreign_keys = ON` is run on each connection. Without
it, cascading deletes and integrity checks would not work.

**Q16. Why does `mock_test_answers` copy the question text?**
So that history never changes. If a question is later edited or deleted, past results still show exactly
what was asked and how it was scored.

**Q17. What is the difference between `study_schedules` and `study_sessions`?**
`study_schedules` is the **plan** (pending, completed, missed or proposed sessions). `study_sessions` is
**actual study time**, logged by the timer, completed planner sessions or manual entries. Total hours and
the streak come from `study_sessions`.

**Q18. How is the study streak calculated?**
Count consecutive days with logged study, going backwards from today. If nothing is logged yet today, the
count starts from yesterday, so the streak is not broken until the day ends.

**Q19. How does the spaced repetition work?**
Difficult cards come back in 1 day, Medium in 3 days and Easy in 7 days. Only cards due today or earlier
are shown.

**Q20. How is chapter accuracy calculated, and why use only recent answers?**
Correct answers ÷ questions asked, over the 20 most recent answers for that chapter. Using recent answers
lets the plan respond when a student improves, instead of being dragged down by old mistakes.

**Q21. How do you validate CSV imports?**
Pandas reads the file and the required columns are checked first. Each row is then validated: no empty
fields, an answer of A–D, a valid difficulty, positive marks and four different options. Invalid rows are
reported with their row number and skipped, and valid rows are imported in one transaction.

**Q22. Why Streamlit instead of Tkinter or Flask?**
Streamlit gives a modern web interface written in pure Python, has built-in widgets, file upload and
Plotly support, and needs no HTML or JavaScript. That keeps the focus on the logic, which suits an
intermediate-level project.

**Q23. Why SQLite?**
It needs no server, stores everything in one file, ships with Python, and supports SQL, transactions and
foreign keys, which is ideal for a single-machine student application.

**Q24. How are uploaded files stored safely?**
Each file is checked to really be a PDF (it must start with `%PDF`) and to be under 25 MB. It is saved in
a per-user folder with a cleaned filename (only letters, numbers, `_` and `-`) plus a random prefix, so
path tricks such as `../` cannot be used and names never clash.

**Q25. Is the PDF summary generated by AI?**
No. It is an extractive keyword method: it chooses existing sentences that contain the document's most
frequent words. It works offline, and the interface states that it is not verified.

**Q26. What is the time complexity of the scheduler?**
For D days, S sessions per day and C chapters it is about O(D × S × C). With at most 60 days, around 10
sessions a day and a few dozen chapters, that is only tens of thousands of simple operations, which is
instant.

**Q27. Why is the scheduler split into `build_plan` and database functions?**
`build_plan` is a pure function: it takes data in and returns a plan without touching the database. That
makes it easy to unit test with exact dates and edge cases such as rest days or exams that have passed.

**Q28. What happens to completed sessions when the timetable is regenerated?**
Only future sessions with status `pending` are deleted and replaced. `completed` and `missed` sessions are
history and stay as they are. Minutes completed today are subtracted from today's availability.

**Q29. What are the limitations of your project?**
Session-only login, SQLite for a single machine, multiple-choice only, no OCR for scanned PDFs, a simple
statistical summary, and accuracy estimates that are noisy for chapters with few questions.

**Q30. How would you improve it in future?**
Persistent login tokens, teacher accounts and shared banks, more question types, OCR, an SM-2 repetition
algorithm, calendar export, and PostgreSQL for multi-user deployment.
