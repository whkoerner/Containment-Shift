# Supervisor package (2026-12-18 00:10:23)

Counts: {"awaiting_review": 3, "blocked": 1}
GPU: {"temp_c": 60, "vram_used_mib": 8713, "vram_total_mib": 12227}  RAM free MB: 16950

| task | concept | rev | state | repairs | error/result |
|---|---|---|---|---|---|
| 1 | TEST-PUMP-001 | 2 | awaiting_review | 0 | {"dir": "C:\\Users\\whkoe\\Desktop\\ContainmentShift-Workforce2\\production\\awaiting_review\\TEST-PUMP-001_r002"} |
| 2 | TEST-PUMP-IMG-001 | 1 | awaiting_review | 0 | {"dir": "C:\\Users\\whkoe\\Desktop\\ContainmentShift-Workforce2\\production\\awaiting_review\\TEST-PUMP-IMG-001_r001"} |
| 3 | TEST-UNAUTHORIZED-001 | 1 | blocked | 0 | rejected: no approval.json (preliminary creative feedback is not production approval) |
| 4 | TEST-WALL-001 | 1 | awaiting_review | 0 | {"dir": "C:\\Users\\whkoe\\Desktop\\ContainmentShift-Workforce2\\production\\awaiting_review\\TEST-WALL-001_r001"} |

Review items (state=awaiting_review) are in `awaiting_review/<ID>_rNNN/` with previews, asset_record.json, validation.json.
Supervisor actions: accept (leave) / request changes (edit concept -> new revision) / adjust config. Recurring failures: see logs/worker.log.