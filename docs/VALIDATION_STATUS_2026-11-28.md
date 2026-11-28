# Delivery validation status — 2026-11-28

## Verified locally from the second-pass package

- `pytest -q`: **114 passed**.
- `python -m compileall -q app tests scripts`: passed.
- `node --check app/static/app.js`: passed.
- `python scripts/evaluate_nlu.py --help`: passed after fixing direct-script import-path handling.
- Live local HTTP smoke test: `/health` returned `200` with dataset loaded; `/api/model-status` returned the safe disabled/not-loaded state; homepage returned HTTP `200`.
- The final runnable ZIP passed its integrity check. Its SHA-256 is recorded in the delivery message.

## Verified by GitHub Actions

- Run [46065711750](https://github.com/CalamityStriker/marico_brawler/actions/runs/46065711750) reconstructed the second-pass project and completed dependency installation, static checks, Python compilation, JavaScript syntax validation and the full **114-test** acceptance suite successfully; it also uploaded the JUnit report.
- The same run failed only at the final push because GitHub rejected an update to `.github/workflows/ci.yml` from the connected GitHub App due to missing workflow permission. The reconstructed second-pass source was therefore not committed to remote `main` by that job.
- Run [46065711646](https://github.com/CalamityStriker/marico_brawler/actions/runs/46065711646) passed the existing CPU acceptance job; its A100 job was skipped.
- Fresh run [46160943708](https://github.com/CalamityStriker/marico_brawler/actions/runs/46160943708) completed successfully: the CPU job passed, and the A100 job passed both device visibility and the complete application test suite. This run used the earlier remote baseline after a status-document update; it did not execute the second-pass ZIP or Qwen3 inference evaluation.

## Not run / not verified

- Qwen3-8B inference evaluation on A100 for the second-pass revision.
- Current-revision A100 benchmarks and GPU-hosted tests.
- Live carrier telephony, real ASR/TTS quality, live ERP/OMS order writes, stock reservation, human-agent routing, retailer conversion uplift or production-scale traffic.

## Delivery boundary

The second-pass source is supplied as a runnable ZIP and is locally reproducible. Remote `main` contains this status note but still does not contain the second-pass application source. The GitHub push permission issue must be resolved before claiming that the second-pass files are live on `main`.
