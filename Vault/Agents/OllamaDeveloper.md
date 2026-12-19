# Ollama local developer - working memory (results are evidence, not decisions)

Code: `tools/devstudio` (devloop.py, knowledge.py, run_tests.py, backlog.json, tasks/*/test_*.py, recipes/). Installed on the laptop at `Desktop\ContainmentShift-Workforce2\devstudio`. Launchers: `47 - Start local developer.cmd` and `48 - Stop local developer.cmd`. Work happens in `devstudio-work\` (its own clone + worktrees). Morning report: `reports\devstudio-morning.md`.

## Run 1 - 2026-12-19 02:21 PT (LOCAL, laptop, private Ollama 0.40.24 on :11435, base 3395d57, loop v1.0)
| Task | Model | Result | Notes |
|---|---|---|---|
| T001 opt_profiles file-handle leak | qwen2.5-coder:14b | **PASS** attempt 1 (9.5 s, 20.9 tok/s) | committed on `localdev/T001-qwen2-5-coder-14b-20261219-022327` in the isolated clone. Not reviewed, not pushed. |
| T002 compound feet+inches (real bug) | qwen2.5-coder:14b | FAIL, 4 attempts | correct diagnosis every time; the same indentation error 4x (rejected by the syntax check before tests). Led to loop v1.1. |
| T002 | gemma4:26b | attempt 1: EMPTY answer after 7.5 min (v1.0 logged only JSONDecodeError) | led to loop v1.2 diagnostics/adaptation; run 1 stopped by Claude (STOP) to rerun with v1.2 |

Prompt about 3.6-3.9k tokens (rules + 5 FTS5 knowledge chunks + file + acceptance test). qwen2.5-coder:14b about 19-21 tok/s.

## Loop changes driven by run 1 (all sandbox-tested, deployed before run 2)
- v1.1: a syntax rejection shows the model the resulting broken region with line numbers. Proposals are stored per attempt. An identical rejection escalates the instruction on the 2nd repeat and stops on the 3rd.
- v1.2: every model answer records done_reason, thinking/content sizes and tok/s. An unusable answer adapts the model's options: num_ctx x2 (up to 32k) on context exhaustion, otherwise think=false (Ollama `think` field, docs.ollama.com/capabilities/thinking).
