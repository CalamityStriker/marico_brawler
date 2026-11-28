# Delivery validation status — 2026-11-28

## Verified locally from the second-pass package

- `pytest -q`: **114 passed**.
- `python -m compileall -q app tests scripts`: passed.
- `node --check app/static/app.js`: passed.
- `python scripts/evaluate_nlu.py --help`: passed after fixing direct-script import-path handling.
- ZIP integrity check: passed; see the package SHA-256 recorded at delivery.

## Verified by GitHub Actions

- Run `46065711750` reconstructed the second-pass project and completed dependency installation, static checks, and the full **114-test** acceptance suite successfully; it also uploaded the JUnit test report.
- The same run failed only at the final push, because GitHub rejected an update to `.github/workflows/ci.yml` from the connected GitHub App due to missing workflow permission. The reconstructed second-pass source therefore was not committed to remote `main` by that job.
- Run `46065711646` passed the existing CPU acceptance job; its A100 job was skipped.
- Earlier run `46050316862` passed an A100 visibility check and the then-current test suite. It predates the second-pass revision and did not run the Qwen3 inference evaluation.

## Not run / not verified

- Qwen3-8B inference evaluation on A100 for the second-pass revision.
- Current-revision A100 benchmarks and GPU-hosted tests.
- Live carrier telephony, real ASR/TTS quality, live ERP/OMS order writes, stock reservation, human-agent routing, retailer conversion uplift or production-scale traffic.

## Delivery boundary

The second-pass source is supplied as a runnable ZIP and is locally reproducible. At the timestamp above, remote `main` still points to the earlier branch head (`0108239638ffc2d5665cf6c7b375cae4966ff9c3`); the GitHub push permission issue must be resolved before claiming that the second-pass files are live on `main`.
