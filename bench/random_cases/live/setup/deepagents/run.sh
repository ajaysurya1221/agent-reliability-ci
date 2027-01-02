#!/bin/bash
# One run for ARCI:  run.sh MODEL VERSION OUT.xml [more pytest options]
#   MODEL     claude-haiku-5-5, claude-sonnet-5-6, openai:gpt-6-luna or openai:gpt-6.1-terra (the list is in cost.py)
#   VERSION   a folder under versions/ (trim-old, trim-new, sentence-old, sentence-new, head, head-short)
#   OUT.xml   the JUnit file, one testcase per task. ARCI puts its path in for {out}
# Without ARCI_CHANGE_CASE it runs all tasks of cases.txt. With it, ARCI's own pytest plugin (it comes in
# through PYTEST_PLUGINS and PYTHONPATH, so both are kept) leaves only the drawn one.
#   LIVE_FAKE         http://127.0.0.1:PORT of the fake server. Without it the run goes to the company and is paid
#   LIVE_APPROVED=yes needed for a paid run, so nothing is paid by mistake
#   LIVE_BUDGET_USD   needed for a paid run: no new run and no new call starts when usage.jsonl has reached it
#   LIVE_LOG_DIR      folder for usage.jsonl, runs.jsonl, net.jsonl (default logs/ here, live/ if it is paid)
#   LIVE_CASES        another list of tasks (default cases.txt)
# Exit: 5 wrong model or version, 6 not approved, 7 money limit, 8 the first run is not complete
set -u
here=$(cd "$(dirname "$0")" && pwd); py=$here/venv/bin/python
[ $# -ge 3 ] || { echo "run.sh MODEL VERSION OUT.xml" >&2; exit 5; }
model=$1; version=$2; out=$(realpath -m "$3"); shift 3
company=$("$py" -I "$here/cost.py" --company "$model") || exit 5
[ -d "$here/versions/$version/deepagents" ] || { echo "no version $version" >&2; exit 5; }
export LIVE_MODEL=$model LIVE_COMPANY=$company LIVE_VERSION=$version LIVE_HERE=$here
own=$here/live; [ -n "${LIVE_FAKE:-}" ] && own=$here/logs  # answers of the fake server never count as money
export LIVE_LOG_DIR=${LIVE_LOG_DIR:-$own} LIVE_CASES=${LIVE_CASES:-$here/cases.txt}
mkdir -p "$LIVE_LOG_DIR" "$here/home"
unset ANTHROPIC_BASE_URL OPENAI_BASE_URL LIVE_LOCAL  # so a paid run goes to the company's own address
oracle=()
if [ -n "${LIVE_FAKE:-}" ]; then
  [[ $LIVE_FAKE =~ ^http://127\.0\.0\.1:[0-9]+$ ]] || { echo "LIVE_FAKE must be http://127.0.0.1:PORT" >&2; exit 6; }
  export LIVE_LOCAL=1 LIVE_FAKE_RUN=$LIVE_FAKE/t/$version-$$ LIVE_BUDGET_USD=${LIVE_BUDGET_USD:-1000}
  export ANTHROPIC_API_KEY=not-a-key OPENAI_API_KEY=not-a-key  # no real key even gets into the process
  export ANTHROPIC_BASE_URL=$LIVE_FAKE_RUN OPENAI_BASE_URL=$LIVE_FAKE_RUN/v1
  oracle=(-p live317_fake_oracle)
else
  key=ANTHROPIC_API_KEY; [ "$company" = openai ] && key=OPENAI_API_KEY
  [ "${LIVE_APPROVED:-}" = yes ] || { echo "a paid run needs LIVE_APPROVED=yes" >&2; exit 6; }
  [ -n "${LIVE_BUDGET_USD:-}" ] || { echo "a paid run needs LIVE_BUDGET_USD" >&2; exit 6; }
  [ -n "${!key:-}" ] || { echo "$key is not set" >&2; exit 6; }
fi
export LIVE_BUDGET_USD
"$py" -I "$here/cost.py" --stop-at "$LIVE_BUDGET_USD" "$LIVE_LOG_DIR/usage.jsonl" || exit 7
# LangSmith: the project's conftest.py wants one of four variables to be "true". The library reads
# LANGSMITH_TRACING_V2 first and LANGSMITH_TRACING only if that is missing. So the second one satisfies the
# check, and the first one keeps tracing off: no account, nothing is sent.
export LANGSMITH_TRACING=true LANGSMITH_TRACING_V2=false LANGSMITH_TEST_TRACKING=false
export LANGSMITH_ENDPOINT=http://127.0.0.1:9
export PATH=/usr/bin:/bin HOME=$here/home LANG=C.UTF-8
v=$here/versions/$version
export PYTHONPATH="$here/plugin:$v/deepagents:$v/partners/quickjs${PYTHONPATH:+:$PYTHONPATH}"
cd "$here/evals" || exit 5
# The project's pytest settings turn every warning into an error. The async tasks leave connections open, and
# Python reports those later, inside a task that has nothing to do with it, which then fails. So this one
# kind of warning is ignored, for both versions.
command=("$py" -I "$here/clean_start.py" "$py" -m pytest -p live317_plugin "${oracle[@]}" -p no:cacheprovider
  tests/evals/test_external_benchmarks.py tests/evals/test_file_operations.py tests/evals/test_memory.py
  tests/evals/test_memory_multiturn.py tests/evals/test_skills.py tests/evals/test_subagents.py
  tests/evals/test_system_prompt.py tests/evals/test_todos.py tests/evals/test_tool_selection.py
  tests/evals/test_tool_usage_incident_graph.py tests/evals/test_tool_usage_relational.py
  -W ignore::pytest.PytestUnraisableExceptionWarning -q --tb=short --model "$model" --junitxml="$out" "$@")
if [ -n "${ARCI_CHANGE_CASE:-}" ] || [ $# -gt 0 ]; then exec "${command[@]}"; fi
# All tasks: this is ARCI's first run of the old version. A task that has no result here would be missing in the
# whole campaign. So the file is taken away, and ARCI ends with ERROR before the first pair.
"${command[@]}"; code=$?
"$py" -I "$here/first_run.py" "$out" "$LIVE_CASES" > "$LIVE_LOG_DIR/first-run.txt"; complete=$?
cat "$LIVE_LOG_DIR/first-run.txt" >&2
[ $complete = 0 ] || { [ -f "$out" ] && mv "$out" "$LIVE_LOG_DIR/first-run-incomplete.xml"; exit 8; }
exit $code
