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

`type: mcq` with `multi_select: true` and a list of correct ids. The answer
is correct only if the student selects **exactly** those options.
`pyshala validate` flags a question with several correct ids but no
`multi_select: true`, which no student could answer.

### Short text

`type: text` with a list of accepted answers. Matching ignores upper/lower
case, leading and trailing spaces, and repeated spaces, so `"  Def "` matches
`def`. List every phrasing you accept:

```yaml
    correct: ["for loop", "for", "for-loop"]
```

## Fields

| Field | Required | Description |
|---|---|---|
| `id` | yes | Unique within the lesson |
| `type` | no | `mcq` (default) or `text` |
| `text` | yes | The question (Markdown) |
| `options` | mcq | At least two `{id, text}` items |
| `multi_select` | no | `true` lets students pick several options |
| `correct` | yes | Option id(s) for mcq; accepted answers for text. A single value or a list |

## Showing answers

After submitting, students see which questions they got wrong and the correct
answers. With `show_solutions: never` in `config.yaml`, they only see right or
wrong. Either way, quizzes are good for checking understanding, not for
graded exams: answers are checked in the browser session, with no record kept.
