---
title: How to design coding exercises
description: Advice on ordering lessons, writing exercises and tests, and quiz questions that teach.
---

# Best Practices

## Module Structure

A well-structured module follows a logical progression:

```
module/
├── module.yaml
├── 01_introduction.yaml      # Concept explanation (code)
├── 02_basic_practice.yaml    # Simple exercises (code)
├── 03_intermediate.yaml      # More complex tasks (code)
├── 04_advanced.yaml          # Challenging problems (code)
└── 05_module_quiz.yaml       # Knowledge check (quiz)
```

**Recommended pattern:**

1. **Introduce** - Explain the concept with examples
2. **Practice** - 2-4 coding exercises of increasing difficulty
3. **Assess** - End with a quiz to reinforce learning

## When to Use Each Lesson Type

| Lesson Type | Best For | Example Topics |
|-------------|----------|----------------|
| **Code** | Hands-on practice, syntax, algorithms | Functions, loops, debugging |
| **Quiz** | Concept review, terminology, theory | Data types, keywords, best practices |

### Use Code Lessons When

- Learners need to practice writing code
- The skill requires hands-on repetition
- Testing problem-solving ability
- Output can be objectively verified

### Use Quiz Lessons When

- Testing recall of terminology
- Reviewing theory before practice
- Quick knowledge checks between sections
- Testing "why" not just "how"

## Designing Code Exercises

### Clear Learning Objectives

Before writing a lesson, ask:

- What specific skill should learners gain?
- What's the minimum code needed to demonstrate this skill?
- What mistakes are learners likely to make?

### Progression of Difficulty

=== "Level 1 - Guided"

    Provide most of the code, learner fills in one piece:

    ```yaml
    starter_code: |
      name = "Alice"
      # Print a greeting using the name variable
      print(_____)
    ```

=== "Level 2 - Scaffolded"

    Provide structure, learner writes the logic:

    ```yaml
    starter_code: |
      # Get a number from user

      # Calculate and print its square

    ```

=== "Level 3 - Open"

    Minimal guidance, learner designs solution:

    ```yaml
    starter_code: |
      # Your code here

    ```

### Effective Test Cases

**Cover the spectrum:**

```yaml
test_cases:
  # Basic case - what most learners try first
  - description: "Basic input"
    stdin: "5"
    expected_output: "25"

  # Edge case - boundaries and special values
  - description: "Zero input"
    stdin: "0"
    expected_output: "0"

  # Negative case - common mistake scenario
  - description: "Negative number"
    stdin: "-3"
    expected_output: "9"

  # Hidden case - prevents hardcoding
  - description: "Larger number"
    stdin: "12"
    expected_output: "144"
    hidden: true
```

**Test functions directly once students write them.** A `check` with a
clear assert message teaches more than a mismatched output:

```yaml
  - description: "Handles an empty list"
    check: |
      got = average([])
      assert got == 0, f"average([]) returned {got!r}; an empty list should give 0"
```

**Match only as strictly as the lesson needs.** Use exact output while
teaching `print`; switch to `match: contains`, `ignore_case` or
`ignore_whitespace` when formatting isn't the point.

**Avoid these mistakes:**

- :x: Testing only the "happy path"
- :x: Using inputs guessable from description
- :x: Forgetting edge cases (0, empty string, negative)
- :x: Making all tests visible (encourages hardcoding)

## Designing Quiz Questions

### MCQ Best Practices

**Good question characteristics:**

- Tests understanding, not just memorization
- One clearly correct answer (single-select)
- Distractors are plausible but clearly wrong

**Example of a good MCQ:**

```yaml
- id: "q1"
  type: "mcq"
  text: "What will print(type(3.14)) output?"
  options:
    - id: "a"
      text: "<class 'int'>"      # Common misconception
    - id: "b"
      text: "<class 'float'>"    # Correct
    - id: "c"
      text: "<class 'str'>"      # Confusion with quotes
    - id: "d"
      text: "<class 'number'>"   # Doesn't exist
  correct: ["b"]
```

**Why it's good:**

- Tests understanding of data types
- Each distractor represents a common misconception
- Clear, unambiguous wording

### Text Question Guidelines

Text questions work best for:

- Short, definitive answers (keywords, symbols, numbers)
- Answers with limited correct variations

```yaml
# Good - short answer
- id: "q1"
  type: "text"
  text: "What keyword defines a function?"
  correct: ["def"]

# Good - multiple acceptable answers
- id: "q2"
  type: "text"
  text: "What symbol is used for comments?"
  correct: ["#", "hash", "hashtag", "pound"]

# Bad - too open-ended
- id: "q3"
  type: "text"
  text: "Explain what a variable is"
  correct: ["..."]  # Can't validate free-form text
```

## Module Planning Template

Use this template when planning:

```
Module: [Topic Name]
Target Audience: [Beginner/Intermediate/Advanced]
Prerequisites: [Required knowledge]

Learning Objectives:
1. Learner will be able to...
2. Learner will be able to...
3. Learner will be able to...

Lesson Plan:
1. [Intro] - Code lesson introducing the topic
2. [Practice] - Code lesson with guided exercises
3. [Practice 2] - Code lesson with less scaffolding
4. [Challenge] - Code lesson with open-ended problem
5. [Quiz] - Quiz covering all concepts

Assessment Strategy:
- Code lessons test: [what skills]
- Quiz tests: [what knowledge]
```

## Before you share a course

Let the tools do the mechanical checks:

```bash
pyshala validate my-course --check-solutions --strict
```

That covers YAML syntax, field names, missing files, quiz answers that
aren't options, and whether every lesson's solution passes its tests. What's
left is judgment:

- [ ] Instructions end with an unambiguous "Your task", with an example of
      the exact expected output
- [ ] The starter code runs, and fails the tests
- [ ] Tests cover an edge case (0, empty input, negative numbers), and at
      least one is hidden so hard-coding doesn't pass
- [ ] Hints go from a nudge to nearly the answer
- [ ] MCQ distractors are plausible mistakes, not jokes
- [ ] Text questions accept every reasonable phrasing
