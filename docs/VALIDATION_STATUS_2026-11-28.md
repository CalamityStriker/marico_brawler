# Delivery validation status — 2026-11-28

## Second-pass source is now on main

- The protected-workflow-safe materializer completed successfully in [run 46161329808](https://github.com/CalamityStriker/marico_brawler/actions/runs/46161329808).
- It reconstructed the complete second-pass archive, installed application/evaluation dependencies, passed static and syntax checks, passed the complete acceptance/adversarial/scenario suite, uploaded the JUnit report, preserved protected workflow files, and committed the second-pass source.
- The second-pass application source is present on `main` at commit `496ac40b5e46d18eb1124aa90ebf1742db991576`. The NLU evaluator is included.
- A clean extraction of the delivered ZIP independently passed **114 tests**, Python compileall, JavaScript syntax validation, and the evaluator CLI help check. ZIP SHA-256: `92ca4186a3f43555fea306411bb8185016d3dec612f60ba167a51fbe1544701a`.

## A100 evidence

- Earlier baseline A100 run [46160943708](https://github.com/CalamityStriker/marico_brawler/actions/runs/46160943708) passed A100 hardware visibility and the existing application suite.
- The materialization run above executed the full second-pass acceptance suite on hosted CI (114 tests).
- A fresh CI/A100 run is being triggered against the newly committed second-pass `main`; its result will be recorded separately. The Qwen3-8B inference benchmark has **not** yet been run on A100.

## Not run / not verified

- Qwen3-8B inference evaluation on A100 for the second-pass revision.
- Live carrier telephony, real ASR/TTS quality, live ERP/OMS order writes, stock reservation, human-agent routing, retailer conversion uplift, or production-scale traffic.

## Delivery boundary

The second-pass project is implemented, test-validated, packaged, and now synced to GitHub `main`. It remains a simulation/demo boundary, not a live telephony/OMS deployment. No claim is made that model inference or fine-tuning was completed on the A100.
