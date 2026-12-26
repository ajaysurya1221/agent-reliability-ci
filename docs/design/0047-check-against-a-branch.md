# 0047: check a branch against `main` with one command

Design record, 26 December 2026. The maintainer asked for this command on that day.

## Why

The usual question before a merge is whether this branch made the agent worse. `arci check-change`
could answer it only with two commands and a second checkout, prepared by hand. That is easy to get
wrong without noticing: an editable install, a variable with an absolute path or a prompt outside
the package can make both commands run the same files. Two equal sides agree in every round, and the
answer is PASS.

```sh
arci check-change --against main \
  --command 'python -m pytest tests/agent --junitxml={out}' --max-rounds 20
```

ARCI makes a copy of each version, runs the command in both and gives the verdict it gave before. No
rule, default or error limit changes, and the form with two commands gives the same verdicts.

## The two versions

- **Old** is the commit where the branch left the named one (the merge base), so work that landed on
  `main` later does not count for or against the branch. ARCI prints it and stores its id. If only
  `origin/main` exists, as in a pull request job, that is used. If the local `main` is older than
  `origin/main` in a way that would move the starting point, ARCI refuses and names the fix.
- **New** is the working tree: every file that Git tracks, with edits that are not committed, and
  files added with `git add`.
- **Neither** version gets a file that Git does not track. A new file in one version only would be an
  unfair test, and a silent copy of `.env` would be a surprise. ARCI lists these files. `--copy PATH`
  gives both versions a copy of one of them.
- **Tests.** If a changed file may grade the agent, by its name or because the command names it, ARCI
  stops and asks for `--tests`. `--tests PATH` gives both versions the new one, so that they get the
  same grade. `--tests none` says it is part of the change. For a changed `grader.py`, `judge.md` or
  the like, ARCI prints a line and goes on, because such a file is often part of the agent. It does
  the same for `pyproject.toml`, `setup.cfg` and `tox.ini`, which can hold test settings such as
  reruns. A grader with any other name is only in the list of changed files.

Apart from the records in `arci-changes/`, the user's repository is only read. ARCI hashes the working
tree into an index and an object store in the temporary folder. Each copy is a repository of its own
with one commit, the same author, date and message on both sides, and no remote. So an agent that uses
Git works, has no remote to push to, and does not learn from Git which version it is in.

## What makes a verdict worth something

A PASS is only as good as the difference between the two sides, so ARCI checks it and stops with ERROR
when it cannot tell.

1. **Search path.** Before the first launch, ARCI asks the Python that the command names where it
   finds each module of the repository. Where that is the user's own folder, another checkout or an
   installed copy of a package that changed, the folder of the copy goes first on `PYTHONPATH`. Then
   it asks again, and refuses if the answer is still another place. If the command names no Python, as
   in `npm test`, ARCI asks the one on `PATH` and leaves the decision to point 3.
2. **Paths.** A variable that is a path to a file of the repository, or a list of such paths, gets the
   path of that file in the copy. If a longer text in a variable holds a path to a changed file, or if
   the command or a file given with `--copy` names a file of the repository by its full path, ARCI
   refuses. In a folder given with `--copy` it looks only at files with `.env` in their name. If a
   variable or such a file leads to any other file or folder in the repository, such as a cache, ARCI
   prints its name, because both versions share what is there.
3. **Proof.** After every launch ARCI looks at the modules that Python compiled for it. One that came
   from the user's folder, from the other copy or from another checkout is an error. After the first
   launch of each version, an installed copy of a changed file is an error too, unless it has the same
   content as the version's own file. The access times then show whether the version read at least one
   changed file. If neither shows anything, there is no verdict. ARCI names the changed files that it
   did not see read, because one file is enough for the proof and says nothing about the others.
4. **Same start.** Before every launch ARCI puts the copy back as it was: tracked files, Git's own
   settings and branches, files from `--copy`, and nothing else. An agent that finds its own work from
   the round before is not a fresh run. In a simulation the new version was worse by exactly the
   allowed loss (20 tasks, 95% against 85%, at most 20 rounds, 3,000 campaigns). Answers kept from the
   first round raised the rate of a wrong PASS from 1.2% to 27.7%. The script is not kept in this
   repository.
5. **An old version that works.** The first run of the old version decides nothing in the statistics,
   but ARCI now prints how many tasks passed. If none passed, ARCI always stops. If the old version
   passes fewer tasks than the allowed loss, losing them all would still be a PASS, so ARCI stops, unless
   `--floor` sets a limit of its own.
6. **Results of this run.** A script without `set -e` can stop early and then copy an older results file
   that is in the repository. If the first launch of a version read such a file, did not write it and
   handed in the same bytes, ARCI stops. A script that only compares its results with such a file has to
   remove the file or leave that step out. If the first launch printed a Python error and still handed in
   results, ARCI prints a line and goes on.

## Alternatives

- **`git worktree add`** writes into the user's repository, leaves the untracked files out as well, and
  shares branches, settings and hooks with it.
- **Swapping files in the user's folder** breaks when the run is stopped halfway.
- **A setup command**, such as an install in each copy, was left out. `pip install -e .` in the
  active environment points both sides at the last copy, which is the mistake that this command is there
  to prevent. A command can install what it needs in an environment of its own, with `sh -c`.
- **A default for the branch name** would be a guess, and so would a default for `--tests`.
- **The tip of `main` in place of the merge base** answers another question: is this branch as good as
  what `main` is now?

## Limits

- Packages that both sides take from the user's environment are the same on both sides. An old version
  that does not work with the new packages fails tasks for that reason, and this can hide a loss. ARCI
  prints a line about it when a file that names packages changed. A changed version in
  `pyproject.toml` or a lock file is tested only next to a change in other files, and only if the
  command installs it. ARCI refuses a branch that changes nothing else, because reading a lock file
  does not show which versions ran.
- A child process that does not get `PYTHONPATH`, such as an MCP server started with the default
  environment of its SDK, finds an editable install in the user's own folder. The command has to pass
  `PYTHONPATH` on. ARCI prints a line about this when there is such an install. It cannot see the
  mistake itself if a linter or a coverage tool also reads the changed file.
- With an editable install, Python joins a folder without an `__init__.py` with the same folder of the
  user's checkout. If the agent lists such a folder with `importlib.resources`, the old version also
  sees files that the branch added there. Read the folder by a path that starts at your code, or add an
  `__init__.py` on `main` first.
- With `--tests PATH`, a test that only the new version can pass counts as a gain and can hide a loss.
  ARCI says so when the old version fails some tasks in its first run. Leave such tests out.
- Some layouts are refused without need: a branch that moves a part of a namespace package in or out, or
  a package whose name and most of whose file names are also those of another installed package. Two
  checkouts work for them.
- ARCI keeps the compiled files of Python outside the copy. If a command deletes a folder and writes
  another module of the same size to the same path within one second, Python can run the first one.
- The copies hold no history, and tools that keep settings for each folder do not know them.
- Caches in the home folder, running servers and other state outside the copy are not reset.
- Not supported yet, and refused: submodules, Git LFS and other smudge filters, partial clones without
  the files, an unfinished merge.
- A process that is killed with SIGKILL leaves its `arci-` folder in the temporary folder, and the
  running launch goes on. A closed terminal (SIGHUP) now stops the launch of a sealed campaign, unless it
  was started with `nohup`.
- `check-change` needs Linux or macOS, as before. The GitHub Action has no input for this yet.
- `--ledger`, `--example`, `--same`, `--rule low-disagreement` and `--pause-after` cannot be combined
  with it, and `--resume` refuses such a campaign, because its copies are gone.

## Stored records

`plan.json` holds the options under `against`, and `null` for the commands of the two sides, because
neither can run again by itself. `provenance.json` holds the commit and tree ids. `arci change-report`
shows the two commits and the number of files that were not committed, and no path or branch name.

## Frozen files

None changes. The code is in `change_against.py`, `change_versions.py`, `change_imports.py` and
`change_reading.py`, which are loaded only for this option.
