# TechForTalk website repo

Backups of the techfortalk.co.uk WordPress site: CSS, HTML pages and plugin zips.
The main recurring task is writing new questions for the Daily C++ Challenge.

## Daily C++ Challenge questions

The questions are public and carry the author's name, so a single wrong answer,
inaccurate claim or sloppy sentence is unacceptable. Accuracy beats speed and
volume every time. When unsure about a fact, test it or leave the question out.

### Where things are

- `plugins/techfortalk-daily-cpp-stepped-v*.zip`: the stepped quiz plugin. Its
  `data/questions.json` holds tft-0001 to tft-0120 and its PHP `validate()`
  defines the accepted format.
- `plugins/questions/cpp-questions-tft-XXXX-YYYY.json`: upload files, one per
  batch, containing only that batch's questions.
- `tools/cpp-questions/`: the QA harness (`verify.py`, `build.py`,
  `validate.sh`). Put batch sources in `tools/cpp-questions/batches/<range>/`.

The site publishes 5 questions a day, in bank order. Before writing, check the
highest existing ID (scan every bank file and the zip) and continue from the
next one. Read the existing prompts too, so that no topic is repeated.

### What a question must be

- A realistic, professional engineering scenario: a production bug, a code
  review finding, a design decision, a portability or performance problem.
  Frame it the way an engineer would meet it, for example "this service
  occasionally crashes inside std::sort" or "the release build skips
  hardware init".
- No compiler trivia or puzzles (operator chains like `5 > 3 > 1`, literal type
  rules, `&arr + 1`, rules about writing out redundant `const`, oddities nobody hits at work).
- Exactly one defensible correct option, and three plausible wrong options that
  reflect real misconceptions. Never use filler options that don't compile or
  that nobody would believe.
- Keep options short. Put the explanation in the solution, not in the correct
  option. Option lengths must not give the answer away (build.py warns).
- The prompt must state every assumption that changes the answer: platform
  (for example x86-64 Linux), type sizes, where data lives (a member array or a
  separate heap buffer), whether a call is retried, and so on.
- The solution explains why the answer is correct, why the main wrong options
  fail, what happens in practice, and the fix. Three to six sentences, with no
  padding.
- `standard` must be the minimum version that every piece of code needs
  (`std::make_unique` is C++14, `std::bit_cast` is C++20). Use `POSIX` or
  `Linux` for system questions, and keep Linux-only behavior out of POSIX
  claims.
- `difficulty` is one of `Beginner`, `Intermediate` or `Advanced`.
- Plain ASCII only: no em or en dashes, curly quotes, ellipsis characters or
  arrows. Write plain British/US-neutral technical English.

### Facts that need extra care

These were real mistakes caught in earlier reviews:

- Platform behavior varies. x86 and AArch64 shifts take the count modulo the
  width, while 32-bit ARM uses the low byte of the count. Plain char is signed
  on x86-64 Linux and unsigned on ARM/AArch64 Linux.
- Reading an indeterminate value is undefined behavior up to C++23 and
  erroneous behavior from C++26. Say so when a question covers C++26.
- Name the actual compiler flag, and say whether -Wall, -Wextra or the default
  enables it. Check with GCC before claiming it.
- Name paper numbers, such as P2718 or P2415, only when you are sure of them.
- Where a subexpression overflows, say which one (for example `width * height`
  already overflows, before `* 4`).
- Behavior that is "usual" or implementation-specific (libstdc++ starting a
  thread for the default std::async policy, NTP stepping the clock) must be
  worded as such.

### Workflow (do every step, every time)

1. **Plan** the batch (a multiple of 20 questions) and check it against
   existing topics. Mix the categories, and use Beginner, Intermediate and
   Advanced at roughly 15%, 55% and 30%.
2. **Author** in `tools/cpp-questions/batches/<range>/qs*.py`, one
   `q(category, difficulty, standard, prompt, code, correct, [wrong x3], solution, test)`
   call per question (raw strings for code). `test` is a tuple, or a list of
   tuples, `(mode, source, expected[, "-std=c++NN"])`. The modes are listed at
   the top of `verify.py`.
3. **Test** everything a compiler can check: the correct answer, every wrong
   option that is code (for example that it fails to compile, or that a
   sanitizer flags it), and every warning flag a solution mentions. Use `None`
   only when behavior cannot be observed (races that may not show, layout
   rules, durability after a crash), and then check the claim against the
   standard or the official docs.
   `python3 -I tools/cpp-questions/verify.py tools/cpp-questions/batches/<range>`
   must print ALL PASS.
4. **Build**:
   `python3 -I tools/cpp-questions/build.py <batch> <first_id> plugins/questions/cpp-questions-tft-XXXX-YYYY.json`.
   It balances the answer letters, mixes each day's five questions and checks
   the format. Fix every error, and every length warning.
5. **Blind review** with two independent subagents, each taking half the batch.
   Each one first answers from the `.blind.json` file without keys, then
   checks the full file: key matches, a single correct option, prompt
   ambiguity, every factual claim, flag names, the standard field, solution
   consistency with the option wording, and realism. Give them the files only,
   not your own reasoning.
6. **Fix** each valid finding (verify it yourself first), then re-run verify
   and build.
7. **Validate** with the plugin's own PHP validator:
   `tools/cpp-questions/validate.sh plugins/questions/<file>.json` (needs Docker).
   It also rejects duplicate IDs and content across all banks.
8. **Report** to the user: the file path, which checks passed, the questions
   that were reasoned rather than tested, and anything the reviewers changed.
   Delete the `.blind.json` file before committing. Commit only when asked.

### Uploading

The user uploads the batch JSON on the "C++ Challenge" admin page of the
original plugin; its total question count should rise by the batch size.
Alternatively, add the batch to `data/questions.json` in the stepped plugin,
bump the version in both the plugin header and `VERSION`, zip the
`techfortalk-daily-cpp-stepped/` folder as
`plugins/techfortalk-daily-cpp-stepped-vX.Y.Z.zip`, and have the user upload it
with "Replace current with uploaded". The plugin then merges new questions on
the next admin page load and skips ones it already has.

## Learn by Practice (book chapter question sets)

Topic-based practice sets built from the author's book chapters (`chapters/`),
served by the `techfortalk-learn-by-practice` plugin (source in
`plugins/src/techfortalk-learn-by-practice/`, zip in `plugins/`).

- One topic per chapter; the topic title is the chapter title. Sources live in
  `tools/cpp-questions/batches/practice-<name>/` with a `topic.json` (slug,
  title, source, description, id_prefix, sections in chapter order) and
  `qs*.py` files using the same `q(...)` call, with difficulty `Easy`,
  `Medium` or `Hard`.
- Interview style: every question must be answerable by someone who has read
  the chapter. Test the concept, not the chapter's exact example, and do not
  rely on material from later chapters. Mix code and concept questions.
- Published content must not mention the book or chapters: no chapter
  numbers in `source` (leave it empty), prompts or solutions. Each set is
  presented simply as a topic.
- Some chapter examples are deliberately wrong to make a point. Do not report
  those as mistakes; report only genuine slips to the author, separately.
- Use British spelling to match the book. All other rules above (accuracy,
  testing, ASCII, option lengths, blind review) apply unchanged.
- Build with
  `python3 -I tools/cpp-questions/build.py --practice <batch_dir> plugins/practice/<slug>.json`
  (needs a multiple of 4 questions), then run the same verify and blind
  review steps. Delete the `.blind.json` afterwards. The build rejects any
  mention of a chapter, the book, a figure or an example number, and a
  non-empty `source`.
- Coverage: before writing, list every concept the chapter teaches in
  `<batch_dir>/coverage.md`, grouped by section, and after writing map each
  concept to the question(s) that test it. Every concept needs at least one
  question, and no two questions in a topic may test the same point; check
  this against earlier batches of the topic too.
- Threads and timing: run verify with `--repeat 5` (for example
  `python3 -I tools/cpp-questions/verify.py --repeat 5 <batch_dir>`); a test
  that fails even once must be made deterministic, never retried away.
  Tests must never be able to hang (no deadlock or lost wake-up demos).
- Validate with the plugin's own importer:
  `tools/cpp-questions/validate-practice.sh plugins/practice/<slug>.json`
  (needs Docker). It must print OK: no import errors, no ID or content
  clash with other topics, and every committed question byte-identical.
- Adding questions to a published topic: never edit the published batch,
  because that renumbers IDs and reshuffles keys. Create a new batch folder
  whose `topic.json` is `{"extends": "../<earlier batch>"}` and build it; the
  earlier questions stay byte-identical and the new ones are numbered after
  them. Check this against the committed topic file before uploading.
- Upload on the plugin's "Learn by Practice" admin page. Use "Add and update"
  to correct existing questions and "Add new only" for extra questions.

## Stability (applies to every change)

What is live and working must not break. The Learn by Practice free preview
and subscribe gate (5 free Easy questions, then "Next question" opens the
quota box with the Jetpack form) is confirmed working as of v1.2.5.

- Make incremental, minimal changes: only what the request needs. No
  refactors, renames, restyling or "improvements" that were not asked for.
  If something else looks wrong, report it and ask before touching it.
- Change only the exact thing requested, nothing else: no reformatting,
  no wording tweaks elsewhere, no extra files. The version bump needed for a
  release is the only addition.
- Before handing over, prove it: show the diff against the last commit and,
  for a plugin zip, a file-by-file comparison with the previous zip. Both
  must contain only the requested change and the version bump.
- Before changing plugin code, state what will change and what must stay the
  same. Keep published question IDs, answer keys and texts byte-identical.
- After any change, re-run the existing tests (the local WordPress test site
  and the browser checks) and confirm the working behaviour still holds
  before handing over. Say plainly what was tested and what was not.
- Bump the plugin version for every release and keep earlier zips, so the
  user can roll back to the last working version.

## Commits

Never commit in Claude's name, and never add a Co-Authored-By line or any
other AI attribution to commit messages or pull requests.
