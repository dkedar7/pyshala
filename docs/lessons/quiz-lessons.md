---
title: Add quizzes to a Python course
description: Write quiz lessons with single-answer, multiple-answer and text questions, and choose whether answers show.
---

# Quiz lessons

Set `type: quiz` and list questions. Students answer, press **Submit**, and
see which answers were right. The lesson is complete when every answer is
correct; **Try again** clears the answers.

```yaml
title: "Check Your Understanding"
type: quiz
instructions: |
  # Quick check
  Answer every question, then press **Submit**.

questions:
  - id: q1
    type: mcq
    text: "What does `print(2 ** 3)` show?"
    options:
      - id: a
        text: "6"
      - id: b
        text: "8"
      - id: c
        text: "`2 ** 3`"
    correct: b

  - id: q2
    type: mcq
    text: "Which of these are **mutable**? (select all that apply)"
    multi_select: true
    options:
      - {id: a, text: "`list`"}
      - {id: b, text: "`tuple`"}
      - {id: c, text: "`dict`"}
    correct: [a, c]

  - id: q3
    type: text
    text: "Which keyword defines a function?"
    correct: [def]
```

Question and option text are Markdown, so `inline code` and **bold** work.

## Question types

### Single choice

`type: mcq` with one correct option id. Students pick one option.

### Multiple choice

`type: mcq` with a list of correct ids. Several correct ids turn on
`multi_select` (checkboxes) by themselves. The answer is correct only if the
student selects **exactly** those options. `pyshala validate` flags several
correct ids with an explicit `multi_select: false`, which no student could
answer.

### Short text

`type: text` with a list of accepted answers. Matching ignores upper/lower
case, leading and trailing spaces, and repeated spaces, so `"  Def "` matches
`def`. List every phrasing you accept:

```yaml
    correct: ["for loop", "for", "for-loop"]
```

## Short form

Ids, the type and option ids can be left out. This quiz is the same as one
written in full:

```yaml
type: quiz
title: "Quick check"
instructions: "Answer both questions."
questions:
  - text: "What does `print(2 + 3)` show?"
    options: ["2 + 3", "5", "23"]   # ids a, b, c
    correct: "5"                    # an option's text, or its id: b
  - text: "Which keyword sends a value back from a function?"
    correct: return                 # no options, so a text question
```

- A question without `id` gets `q1`, `q2`... by its position. Give explicit
  ids if you might reorder questions later.
- Options may be plain text; they get the ids `a`, `b`, `c`...
- `correct` may give an option's exact text instead of its id.
- Without `type`, a question with options is `mcq` and one without is
  `text`. `multiple_choice`, `choice` and `short_answer` are accepted too.

## Fields

| Field | Required | Description |
|---|---|---|
| `id` | no | Unique within the lesson. Default: `q1`, `q2`... by position |
| `type` | no | `mcq` or `text`. Default: `mcq` if there are options, else `text` |
| `text` | yes | The question (Markdown) |
| `options` | mcq | At least two items: `{id, text}` or plain text (ids `a`, `b`, ...) |
| `multi_select` | no | `true` lets students pick several options. Default: true when several are correct |
| `correct` | yes | Option id(s) or exact option text for mcq; accepted answers for text. A single value or a list |

## Showing answers

After submitting, students see which questions they got wrong and the correct
answers. With `show_solutions: never` in `config.yaml`, they only see right or
wrong. Either way, quizzes are good for checking understanding, not for
graded exams: answers are checked in the browser session, with no record kept.
