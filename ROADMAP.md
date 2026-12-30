# Roadmap

What would most help someone choose PyShala and run a real course with it, in
order. Ideas and corrections are welcome in the
[issues](https://github.com/dkedar7/pyshala/issues).

1. **Bring the exercises you already have.** `pyshala import` turns Jupyter and
   nbgrader notebooks into lessons. *(Done, in the next release.)*
2. **See it before installing it.** A short recording at the top of the README:
   from a notebook to a student solving a lesson.
3. **Know how the class is doing.** Progress lives only in each student's
   browser today. Let a student download a completion record that the teacher
   can check, with no accounts or database.
4. **Work without the internet.** The code editor loads from a CDN. Serve it
   from PyShala, so classrooms with poor or blocked internet can use it.
5. **An honest comparison.** A docs page on when to use PyShala, nbgrader,
   JupyterHub, or a hosted platform, including when PyShala is the wrong choice.
6. **A complete course to teach from.** A free beginner course of about 20
   lessons, not only examples of features.
7. **Ready for a term.** Test and document `--env prod` for long-running
   servers, and limit processes on Linux without Docker.
8. **Check a course on every push.** A ready-made GitHub Actions workflow in
   `pyshala new` that runs `pyshala validate --check-solutions --strict`.
