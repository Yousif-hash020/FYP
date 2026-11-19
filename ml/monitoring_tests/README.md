# Isolated monitoring checks

These tests require the optional monitoring runtime plus application observation
contracts. They are separate from the core `ml/tests` suite so normal bounded
training checks do not acquire OpenCV/LiveKit/Ultralytics dependencies.

From the repository root, set `PYTHONPATH` to `ml;apps/api/src` on Windows and run
the staged runtime's Python with `-m pytest ml/monitoring_tests`.
Fixtures exercise software boundaries and are not independent model evaluation.
See `docs/ai/AI_INTEGRATION_COMMANDS.md` for the actual environment and results.
