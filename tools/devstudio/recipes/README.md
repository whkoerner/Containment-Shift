# Technical recipes

One file per recipe: YAML-style front matter (machine-readable, every field required; `none` when empty), then a short human description.
Documentation lives here. The executable implementation lives in version-controlled source, referenced by `tool`; it is never copied into a recipe.
`status` is one of: discovered, researched, experimental, implemented, automatically_tested, production_validated, deprecated, rejected.
Research findings never become production rules on their own. Promotion requires the evidence named in `validation`. Failed approaches stay recorded under `limitations` / `incompatible`.
Retrieval: `knowledge.py` indexes this folder with FTS5 and boosts recipes.

Fields: id, name, purpose, categories, triggers, inputs, outputs, prerequisites, versions, dependencies, licensing, tool, parameters, defaults, limitations, incompatible, performance, validation, regression_tests, sources, status, history.
