# Objectives and roadmap

PyShala should be the easiest way to run your own interactive Python course.

## Objectives

1. **Trustworthy.** Grading is correct, limits on student code hold, and no
   lesson that worked before stops working after an upgrade.
2. **Useful in ten minutes.** A teacher goes from `pip install pyshala` to a
   student solving a lesson in ten minutes, using only the README.
3. **Used for real courses.** People find it, teach with it, and get an answer
   within a day when they write to us. This is how we judge the other two.

It is for teachers, trainers and team leads who want to host their own course.

What it won't do: require accounts, a database or a cloud service; teach
languages other than Python; or become a full learning management system with
enrolment, deadlines and gradebooks. New dependencies are optional extras.

## Roadmap

What would most help someone choose PyShala and run a real course with it, in
order. Ideas and corrections are welcome in the
[issues](https://github.com/dkedar7/pyshala/issues).

1. **Bring the exercises you already have.** `pyshala import` turns Jupyter and
   nbgrader notebooks into lessons. *(Done, in the next release.)*
2. **See it before installing it.** A short recording at the top of the README:
   from a notebook to a student solving a lesson. *(Done. The docs build
   records it from the running app.)*
3. **Know how the class is doing.** Students download a record of the work that
   passed, and `pyshala results` checks it again for the teacher, with no
   accounts or database. *(Done, in the next release.)*
4. **Work without the internet.** PyShala serves the code editor itself instead
   of loading it from a CDN, so classrooms with poor or blocked internet can
   use it. *(Done, in the next release. The tests run with no internet.)*
5. **An honest comparison.** A docs page on when to use PyShala, nbgrader,
   JupyterHub, or a hosted platform, including when PyShala is the wrong choice.
6. **A complete course to teach from.** A free beginner course of about 20
   lessons, not only examples of features.
7. **Ready for a term.** Test and document `--env prod` for long-running
   servers, and limit processes on Linux without Docker.
8. **Check a course on every push.** A ready-made GitHub Actions workflow in
   `pyshala new` that runs `pyshala validate --check-solutions --strict`.
