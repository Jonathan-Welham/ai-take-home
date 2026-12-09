# Your tickets

Prepared for Jonathan. 6 of them.

https://github.com/MutualofOmahaReverse/moom-ai-take-home

They are independent. No order, no dependency between them, and no expectation
that you get through all of them in an hour. Depth or breadth is your call. One
thing done thoroughly and explained well beats five half-finished, and the
reverse is also fine if that is a deliberate choice you can defend.

If you fix one and explain the rest as "here is what I would have done and why I
did not," that is a real answer.

---

# API-01: The missing-documents report says a file is complete when it isn't

**Area:** api · **Rough size:** small · **Depends on:** nothing

Open `LF-10027` (Augustin Delacroix). The app reports nothing missing.

That file has two documents on it. One is a pay stub. The other is a form letter
from a servicer that nobody has classified. It is not a complete file by any
definition, and the report says it is.

Work out why, fix it, and decide what the report *should* say for a file in this
state. There is a product decision buried in here as well as a code one. A file
that cannot be evaluated is not the same thing as a file that passes, and right
now the API cannot tell you which one you are looking at.

Add a test. This endpoint is the one piece of business logic in the app and it
currently has no test coverage at all.

---

# API-04: Classification fails when the model wraps its answer in a code fence

**Area:** api · **Rough size:** small · **Depends on:** nothing

The live classification path asks the model for JSON and parses the reply. It
works when the reply is bare JSON and fails when it is not. And "not" includes
the single most common thing a model actually returns, which is the JSON
inside a fenced code block, sometimes with a sentence of preamble first.

When the parse fails the document is silently left unclassified and the caller
gets a 502.

Make the parse robust. You do not need an API key to do this or to prove it
works. Write the test against the parsing function with realistic strings.

While you are in there: `extractor.py` has a function that does the same job and
handles failure differently. Decide whether that is deliberate.

---

# DATA-02: The same bank statement is on file three times

**Area:** data / api · **Rough size:** medium · **Depends on:** nothing

Open `LF-10031` (Bashir Al-Rashid). Three documents, all bank statements, all
the same statement. Somebody's upload retried and the browser named the files
`upload.pdf`, `upload (1).pdf`, `upload (2).pdf`.

`LF-10021` has the same problem in a form you cannot spot from the filenames.

Build something that finds these. What you do once you have found them is your
call: flag, hide, merge, refuse the upload next time. The right answer depends
on assumptions you will have to state. A document that *looks* like a
duplicate is not always one.

We are more interested in how you decide what counts as a duplicate than in the
implementation.

---

# PERF-01: Classifying 42 documents opens 85 database connections

**Area:** api · **Rough size:** medium · **Depends on:** nothing

Click "Classify unclassified documents" and watch the API logs. Then read
`api/app/db.py`.

Work out how many connections that one click opened. Then decide whether it
matters, and say so either way. "This is fine at 42 documents and here is the
number where it stops being fine" is a perfectly good answer and we would rather
have it than a connection pool nobody needed.

If you do change it, show us the before and after. A performance change without
a measurement is a guess.

---

# UI-02: Half the app has no user interface

**Area:** web (+ api) · **Rough size:** medium · **Depends on:** nothing

The API extracts structured fields out of each document: employer, gross pay,
policy number, parcel number, ending balance. There are already 22 of them in
the database.

None of it is reachable from the app. There is no document detail view, no way
to see what was extracted, and no way to trigger an extraction. The endpoints
exist and nothing calls them:

```
GET  /documents/{id}          returns the document with its extracted fields
POST /documents/{id}/extract  runs extraction on one document
```

Build the missing piece. Scope, layout and interaction are yours. A reviewer
sitting at this screen is trying to answer "is this document what it claims to
be, and did we get the right numbers out of it". Build for that.

If you find the API is missing something you need, say so rather than working
around it.

---

# UI-03: The screen is showing raw database values

**Area:** web · **Rough size:** small-to-medium · **Depends on:** nothing

Look at the loan file list and the document list and read them as somebody who
has to use this all day.

The status column shows `in_review` on one row and `In Review` on another. The
confidence column shows `0.94` on one row and `88%` on another. A file with no
product shows a red `unset` pill that looks like an error, and a file with no
status shows a red `null` pill that definitely does.

Some of that is bad data, which is somebody else's ticket. Some of it is the
front end rendering whatever the API hands it, which is this one.

Make the screen readable without changing the database. Then tell us which of
the problems you could not fix from the front end, and what you would need.

While you are here: there is no loading state anywhere, and the only error
handling turns an exception into `String(e)` and prints it in a box.
