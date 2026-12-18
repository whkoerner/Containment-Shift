# Supervisor instructions (Claude, hourly at most)

Claude is an occasional supervisor. The worker runs without you; never bypass usage limits. If unavailable, production continues unchanged.

Every ~60 min (or when asked):
1. Read `production\supervisor\latest\summary.md` (counts, GPU/RAM, per-task state/errors).
2. Look at 1-3 representative `production\awaiting_review\<ID>_rNNN\*_three_quarter.png` next to the concept's reference images; read `asset_record.json` (`reference_comparison` is a *preliminary* local-model opinion).
3. Look for recurring failures in `logs\worker.log` and `output\<ID>\rev-NNN\production_history.json`.
4. Fix systemic issues in trusted generators (`blender\gen.py`) or `config.json` - not per-asset hacks. Do not rebuild for subjective minor differences.
5. Recommend per asset: Ready for owner review / Requires minor corrections / Requires substantial revision / Technically invalid / Beyond current worker capabilities, with numeric correction instructions the worker can execute (these become a new concept revision, which needs a fresh owner approval).
6. Record decisions in `Vault/CurrentStatus.md`. Final creative approval and Unity integration belong to the owner. Claude never writes `approval.json`.

Controls: `Start-Workforce.ps1`, `Stop-Workforce.ps1` (safe stop) / `-Pause` / `-Resume` / `-Emergency`.
