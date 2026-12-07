# Interview storage

Saves a user's knowledge-capture interviews so they can be started, reloaded, continued after
an interruption, completed, and deleted. Questions come from the interview agent
(`app/services/interview_agent.py`): the client sends each answer to `/answer` and shows the
returned `next_question`. `/turns` still saves a finished question/answer sent by the client.

All of it uses async SQLAlchemy through the request's `DbSession`.

## Folder layout

```text
InterviewStorage/
├── __init__.py
├── interviews.py   # start, own_interview (ownership), list, append_turn, complete, delete
├── topics.py # ROLE_TOPICS: up to 5 topics per role
└── README.md
```

| Integration | Where |
| --- | --- |
| Tables | migrations `20261105_interviews`, `20261106_interview_sessions`, `20261107_interview_turns`, `20261116_interview_agent`, `20261116_interview_status_enum`, `20261118_interview_employee`, `20261124_interview_clock`, models `Interview`, `InterviewTurnRow` |
| Routes | `app/api/routes/interviews.py` |
| Schemas | `InterviewStart`, `InterviewTurn`, `InterviewTurnRead`, `InterviewSummary`, `InterviewDetail`, `InterviewList`, `InterviewAnswer`, `CapturedTopic` |
| Tests | `tests/test_interviews.py`, interview section of `tests/test_db_schema.py`, `tests/test_interview_agent.py` |
| Agent | `app/services/interview_agent.py`, model from `app/services/llm.py` |

## Database: `public.interviews`, one row per interview

| Column | Type | Null | Default | Notes |
| --- | --- | --- | --- | --- |
| `interview_id` | `uuid` | no | `gen_random_uuid()` | PK |
| `user_id` | `uuid` | no | | FK `users(user_id) ON DELETE CASCADE`, the owner |
| `employee_id` | `bigint` | yes | | FK `employees(id) ON DELETE SET NULL`: whose knowledge is captured, the same profile their documents point at. Set on start from the caller's profile (made if missing, named from the signup name or the start's `full_name`). Backfilled from the owner's profile; `NULL` only for old interviews whose owner had no profile, filled in on confirm |
| `target_persona` | `text` | yes | | free-text label. The link to the person is `employee_id` |
| `subject` | `text` | yes | | what the interview is about |
| `role` | `text` | yes | | the interviewee's job role |
| `status` | `interview_status` enum | no | `'in_progress'` | `'in_progress'` or `'completed'`, `InterviewStatus` in `app/models` |
| `created_at` | `timestamptz` | no | `now()` | |
| `ended_at` | `timestamptz` | yes | | set on complete. `CHECK ((status = 'completed') = (ended_at IS NOT NULL))` |
| `topics` | `text[]` | no | `'{}'` | the configured topics, in order |
| `current_topic` | `integer` | no | `0` | progress: index into `topics`. `CHECK (current_topic >= 0)`, the API also checks it is `< len(topics)` |
| `updated_at` | `timestamptz` | no | `now()` | set on every turn and on complete. Sorts the list |
| `next_question` | `text` | yes | | the agent's question to answer next. `NULL` once completed |
| `summary` | `jsonb` | yes | | `[{topic, captured[], gaps[]}]`, set by the agent on completion |

Indexes: `interviews_user_updated_idx (user_id, updated_at DESC, interview_id DESC)` for the
list, `interviews_employee_id_idx (employee_id)` for joining interviews to a person's documents.

## Database: `public.interview_turns`, one row per question/answer

| Column | Type | Null | Default | Notes |
| --- | --- | --- | --- | --- |
| `id` | `bigint` | no | identity | PK, also the turn order |
| `interview_id` | `uuid` | no | | FK `interviews(interview_id) ON DELETE CASCADE` |
| `question` | `text` | no | | |
| `answer` | `text` | no | | |
| `topic` | `integer` | yes | | index into the interview's `topics`: where progress was once the turn was saved. `CHECK (topic >= 0)`. `NULL` for turns split out of old transcripts |
| `asked_at` | `timestamptz` | yes | | when the question was asked, sent by the client. Capped at `answered_at`. `NULL` if not sent |
| `answered_at` | `timestamptz` | no | `now()` | when the turn was saved. `CHECK (asked_at IS NULL OR asked_at <= answered_at)` |

Index: `interview_turns_interview_idx (interview_id, id)`.

Before `20261107_interview_turns`, turns were one `transcript` string (`Q: …\nA: …` separated by
blank lines). That migration splits saved transcripts into rows and drops the column; its
downgrade joins them back. Turns kept as rows can later be written out in the ingestion
transcript format (`**[time] Speaker:** …`) without guessing where questions end.

## API

| Request | Body | What it does |
| --- | --- | --- |
| `GET /api/interviews/profile` | | `{full_name, title, discipline, office}` from your employee profile. With no profile yet: your signup name and the rest `null`, which the form takes as "ask for it" |
| `PUT /api/interviews/profile` | `{full_name?, title?, discipline?, office?}` | saves them on your profile (made now if missing) so the form remembers them. `409` if another employee already has the name, nothing saved |
| `POST /api/interviews` | `{subject, target_persona, role?, topics[], full_name?}` | start. `201` with the interview, `409` with `{message, interview_id}` while you have an unfinished one, `409` with a message if another employee already has `full_name` |
| `GET /api/interviews/topics` | | the roles and their topics, for the setup screen |
| `GET /api/interviews?status=in_progress&scope=own&limit=50` | | your interviews without turns, most recently active first. `status` is optional. `scope=all` lists everyone's (admins only, `403` otherwise); each item has `user_id` |
| `GET /api/interviews/{id}` | | load: setup, turns, progress, status. Admins can load anyone's |
| `POST /api/interviews/{id}/turns` | `{question, answer, current_topic?, asked_at?}` | continue: save one turn, optionally move progress |
| `POST /api/interviews/{id}/answer` | `{turn, answer}` | answer `next_question` (`turn` = how many turns the interview had when it was shown). Saves the turn and returns the next question, or completes with a `summary`. `409` if that turn was already answered (e.g. a double-submit), `502` if the model fails (nothing saved, resend) |
| `POST /api/interviews/{id}/complete` | | complete: sets `status` and `ended_at`. If the agent ran, it first summarizes what was covered |
| `DELETE /api/interviews/{id}` | | delete: removes the interview and its turns. `204`, in progress or completed |

Every write except delete returns the full interview (same shape as the load). Every interview
in a response also has `user_id` and `employee_id`.

**Resuming:** the client lists `?status=in_progress`, loads one by id, and continues from
`current_topic` with the saved `turns`. Each turn is saved as soon as it is sent, so a
reload or crash loses at most the turn that was being typed.

## Rules

- **Owner only, admins can review.** Anything that isn't yours returns 404, so ids can't be probed.
  Admins (HR) can list everyone's interviews (`?scope=all`) and load any of them, but every
  write (turns, complete, confirm, retry, delete) stays owner only.
- **One unfinished interview at a time, as many as you like overall.** While you have an
  interview in progress, or completed but not yet confirmed, starting another returns 409 with
  its id so the page resumes it. Once it's confirmed you can start another, and each confirmed
  transcript becomes its own document on your profile. The check counts interviews on your
  employee profile run by another account too. start locks the user's row first, so two
  starts at once can't both get through. The page (`MyKnowledgePage`) opens an unfinished
  interview automatically; with none, it sets up a new one and lists the rest under "Saved
  interviews".
- **Your profile: name, job title, discipline and office.** The setup form shows what your
  employee profile says (at first just the name you signed up with, `users.name`, which never
  changes). An empty field is typed straight in; a saved one is read-only with a pencil
  button to change it, and the heading reads "name, job title". There is no per-field save:
  pressing Start interview sends only the typed or edited values through `PUT /profile`,
  then starts, so a taken name stops it before anything starts. Name and job title are needed to start; discipline
  and office are optional. A typed discipline is marked `discipline_model = "user"`. The name
  is trimmed and single spaced, and if any other employee has it, ignoring case and spacing,
  the request returns 409 and saves nothing, not even a newly made profile. The check holds a
  per-name lock shared with persona uploads (`ingestion/register.name_employee`).
- **Completed is final.** New turns on a completed interview return 409. Completing again
  returns the interview unchanged, keeping the first `ended_at`.
- **Appends are safe under races.** Saving a turn first updates the interview row with a
  re-check of the owner and `in_progress` (which locks the row until commit), then inserts the
  turn. So a turn can't land after completion, and turns from two tabs are saved one at a time.
  If the interview was completed in between it's a 409; if it was deleted, a 404.
- **Completing races too.** If another request completes the interview first, complete returns
  that result; if it was deleted in between, 404.
- **Validation.** Subject, persona and every topic must be non-blank (at least one topic, max 5).
  Question and answer must be non-blank. No text field may contain `\x00` (Postgres can't store it, 422).
  `asked_at` must include a timezone. `current_topic` must point at a configured topic (422).
- **Deleting is permanent.** There is no soft delete; a deleted interview is gone from the
  list and load returns 404.
- Deleting a user deletes their interviews.
- **The agent.** After each answer it judges the current topic from the whole interview (answers under other topics count): thin answers get a follow-up, a covered topic moves on with a first question built on what was already said. It ends after `INTERVIEW_MAX_QUESTIONS` answers or `INTERVIEW_MAX_MINUTES` of answering (20 each by default; a pause counts as at most `CHAT_IDLE_MINUTES`); each topic gets an equal share of the questions.
- **One way of answering.** Once the agent has answered for an interview, `/turns` returns 409; once `/turns` has saved a turn, `/answer` returns 409.
- **Every topic is summarized.** The summary has one entry per configured topic, in order. A topic the model leaves out gets the gaps noted for it, or "Not covered".
