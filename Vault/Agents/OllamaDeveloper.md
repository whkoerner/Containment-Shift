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

## Run 2 - 2026-12-19 02:35 PT (LOCAL, loop v1.2, base 310066f) - in progress at handoff
- qwen2.5-coder:14b: **T001 PASS again** (repeatable). T002 still FAIL: attempt 1's edit applied, but the acceptance test failed (a real attempt, past the indentation wall); then a missing anchor, an indentation error, a missing anchor.
- gemma4:26b: Ollama's llama-server **crashes while loading the model** (`exit status 0xc0000409`, STATUS_STACK_BUFFER_OVERRUN, `production/logs/ollama.err.log` 02:38:07), so the API returns HTTP 500. That is an Ollama 0.40.24 / model-runtime fault on this laptop, not the loop. The earlier empty answers were probably the same instability. Proposal: benchmark `gemma4:26b-a4b-it-qat` (MoE) instead. Report it to Ollama if it reproduces.
- Correction 02:44: the crash was a transient first load. Ollama reloaded gemma4:26b and it generates at about 60-62 tok/s (log shows a speculative draft 'gemma4-assistant'). It thinks at length: 11.8k tokens in one answer, which is likely to exhaust num_ctx 16k. v1.2 then adapts (num_ctx 32k, then think=false).
- qwen3.5:9b: pending at handoff.
