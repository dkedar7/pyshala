---
title: See which students finished your Python course
description: Students download a completion record, and one command grades their work again and lists who finished what. No accounts or database.
---

# Checking results

PyShala has no accounts, so progress stays in each student's browser. When you
need to see it, students hand in a file and you check it with one command.

!!! note "New in 0.5.0"

## 1. Students download a record

Once a student has completed a lesson, the home page shows **Download record**.
They type their name and get a file such as `ada-lovelace-record.json` to send
you by email or through your usual hand-in folder.

![The dialog that asks for a name](assets/screenshots/record.png){ loading=lazy }

The file holds their name, the lessons they completed, and the answer that
passed each one. It is made on your PyShala server and isn't kept there.

## 2. You check them

Put the files in a folder and run:

```bash
pyshala results my-course records/
```

```text
Ada Lovelace  3 of 3 lessons  (ada-lovelace-record.json)
Alan Turing   1 of 3 lessons  (alan-turing-record.json)
    01_first_steps/02_functions: fails the test 'add(2, 3) is 5'
```

For a spreadsheet with a column for every lesson, add `--csv results.csv`.

## What a result means

A lesson counts only if the work in the file passes your tests **now**, on your
machine. Editing the file or the browser's saved progress to claim a lesson
earns nothing without an answer that works.

| Shown | Meaning |
|---|---|
| Counted as passed | The answer passes every test, hidden ones included |
| `fails the test ...` | The answer doesn't pass. If you changed the lesson after the student solved it, that can be why |
| `no saved work` | The lesson is marked complete, but the file has no answer for it |
| `Not in this course` | The lesson was renamed or removed, or the record is from another course |

It can't tell you **who** wrote an answer: a student can copy a classmate's work
or type another name. For exams, use a supervised setting.

!!! warning "This runs your students' code"
    `pyshala results` runs the submitted code on your computer, with the same
    time, memory and output limits as the app. Those limits are not a full
    sandbox. Only check files from people you'd let use your PyShala server; see
    [Security](deployment/security.md).

## Keep in mind

- Clearing the browser's data, or **Reset progress**, deletes the work. Ask for
  records before a course ends.
- Lessons completed before 0.5.0 use the code still saved in the editor. Quizzes
  completed before then show as `no saved work`; taking them again fixes it.
