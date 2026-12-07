# Employee Extraction Wireframe

How ingestion fills the `employees` row (name, title, office, discipline). Only **persona
profiles** (like `persona_profile_jane_doe.md`) are read for this. Emails, transcripts and
other documents mention many people, so they never change the row.

## Registration (at upload)

A portfolio is about the persona, not the person uploading it. Before anything is stored,
`routes/documents._assign_employees` picks the employee for each file, using
[register.py](register.py):

Only admins can import persona profiles and sample portfolios. Each named portfolio also
creates or reuses an individual persona in the library, with a private draft from its profile
and all uploaded documents linked as sources (`services/persona_import.py`). Reimporting adds
documents without replacing the profile. The employee row is its internal knowledge subject,
not a new login. Other users upload supporting documents to their own profile; their interviews
create or update one personal persona and include those documents automatically.

- **groups**: a ZIP's top folder is one portfolio (`personas.zip/Jane_Doe`), so a ZIP can
  hold several. Plain files in one request are one group.
- **name**: `profile_name` reads the labelled full name of each persona profile in a group
  with `from_profile`. Profiles of two different people in one group return 422, and nothing
  is saved.
- **employee**: `persona_employee` uses your own profile if the name is yours ("Jane" and
  "Jane Doe" are the same person). Otherwise it uses an employee with that name and no login:
  one you uploaded to before (any one, for an admin), or a new one. You stay on
  `documents.uploaded_by`, so you can still see and delete those documents.
- **the rest**: groups without a profile go on the upload's only persona, else on your own
  profile. To add files to an imported persona later, an admin sends its `employee_id`.

Ingestion then only fills in the document's employee. It never creates employees or moves
documents between them.

It runs inside `pipeline.ingest_document`, between **load** and **split**, and the result is
written in **save**. Each box is tagged with the library that does the work.

## Libraries

| Tag            | Package               | Used for |
|----------------|-----------------------|----------|
| `[Pydantic]`   | `pydantic`            | `EmployeeInfo` and its validators that clean names, blanks and disciplines |
| `[SQLAlchemy]` | `sqlalchemy[asyncio]` | `db.get(Employee, id, with_for_update=True)`, attribute updates flushed in the save transaction |
| `[stdlib]`     | `re`                  | the rules: profile file names, labelled lines, title keywords, name and office cleanup |
| tests          | `pytest`              | `tests/test_ingestion_pipeline.py` |

No new dependencies. There is no model call: the persona profiles label their fields, so rules
are enough and ingestion stays deterministic (and free in tests).

## Wireframe

```
            pages from loader.MarkdownLoader (step "load"), one file per job
                                     │
                                     ▼
┌──────────────────────────────────────────────────────────────────────────┐
│ 1. PROFILE?  employee.is_profile                               [stdlib]  │
│                                                                          │
│ The uploaded file name decides. A leading number is ignored and the      │
│ words can come in either order.                                          │
│                                                                          │
│   persona_profile_jane_doe.md       → profile                            │
│   Bob_Reynolds_Persona_Profile.md   → profile                            │
│   00_Persona_Profile_Karen_Walsh.md → profile                            │
│   CANON_reference.md, email_01.md   → not a profile: skip to split       │
└──────────────────────────────────────────────────────────────────────────┘
                                     │ profiles only
                                     ▼
┌──────────────────────────────────────────────────────────────────────────┐
│ 2. RULES  employee.from_profile                       [stdlib] [Pydantic]│
│                                                                          │
│ Profiles only. Other documents use the same labels for other things      │
│ (a doc's "| Title |" row).                                               │
│                                                                          │
│ labelled(): reads both styles                                            │
│   | Title | Senior Principal |                                           │
│   **Title:** Senior Principal                                            │
│ labels, first match wins:                                                │
│   name    Name, Full name                                                │
│   title   Title, Position, Role                                          │
│   office  Office, Home office, Base, Location, else a "home office: X"   │
│           aside anywhere ("| Region | Midwest (home office: Chicago)")   │
│ skips table headers, so the cast list's "| Name | Role |" isn't read     │
│   as a name                                                              │
│ discipline: a Discipline line, else a keyword in the title               │
│   ("…Geotechnical Engineering", "…Business Development", "…Operations")  │
└──────────────────────────────────────────────────────────────────────────┘
                                     │
                                     ▼
┌──────────────────────────────────────────────────────────────────────────┐
│ 3. CLEAN  EmployeeInfo validators  employee.py                 [Pydantic]│
│                                                                          │
│   any field   strip "*" and spaces, blank → None (never overwrites)      │
│   full_name   "Jane Doe, PE"                    → "Jane Doe"             │
│               "Dr. Sarah Mitchell"              → "Sarah Mitchell"       │
│               "Robert Reynolds — goes by Bob"   → "Robert Reynolds"      │
│   office      "Parsippany, NJ (PAR)"            → "Parsippany, NJ"       │
│               "Connecticut office"              → "Connecticut"          │
│   discipline  lowercase, "Geotechnical"         → "geotechnical"         │
└──────────────────────────────────────────────────────────────────────────┘
                                     │  EmployeeInfo, carried past split and embed
                                     ▼
┌──────────────────────────────────────────────────────────────────────────┐
│ 4. WRITE  pipeline.save → employee.update_employee           [SQLAlchemy]│
│                                                                          │
│ Same transaction as the document's sections, chunks and status, so a     │
│ failed document changes nothing. Only the document's own employee is     │
│ touched.                                                                 │
│                                                                          │
│ lock:   db.get(Employee, employee_id, with_for_update=True)              │
│         (two jobs writing one profile can't interleave)                  │
│                                                                          │
│ doc:    documents.doc_type = "profile", unless upload already set one    │
│                                                                          │
│ name first, see below. a profile of a different person on a row someone  │
│ logs in to stops here: no field is written, so two people never mix      │
│                                                                          │
│ fields: title, office, discipline                                        │
│         a value in the profile replaces what's there; one it doesn't     │
│         mention keeps its old value                                      │
│         discipline also sets discipline_status="complete",               │
│         discipline_model="rules"                                         │
│                                                                          │
│ name:   employee.merge_name(current, found)                              │
│         current is the email placeholder  → found                        │
│         same person, found is fuller      → found  ("Jane" → "Jane Doe") │
│         same person, current is fuller    → current                      │
│         different person:                                                │
│           no login on the row             → found                        │
│           someone logs in to the row      → keep the row unchanged, save │
│                                             found in                     │
│                                             documents.fields             │
│                                             ["employee_name"] + warning  │
└──────────────────────────────────────────────────────────────────────────┘
                                     │
                                     ▼
                 documents.status = "indexed" (the rest of pipeline.save)
```

Changing these rules changes what ingestion writes, so bump `pipeline.PIPELINE_VERSION` with
them.

## Where each box lives

| Box          | File                         | Functions |
|--------------|------------------------------|-----------|
| Registration | [register.py](register.py), [documents.py](../../api/routes/documents.py) | `profile_name`, `profile_names`, `persona_employee`; `_assign_employees`, `_can_upload_to` |
| 1 PROFILE?   | [employee.py](employee.py)   | `is_profile`, called by `profile_info` |
| 2 RULES      | [employee.py](employee.py)   | `from_profile`, `labelled`, `discipline_in` |
| 3 CLEAN      | [employee.py](employee.py)   | `EmployeeInfo` validators |
| 4 WRITE      | [pipeline.py](pipeline.py)   | `save`; [employee.py](employee.py) `update_employee`, `merge_name` |
| tests        | [test_ingestion_pipeline.py](../../../tests/test_ingestion_pipeline.py) | the tests after `# employees` |
