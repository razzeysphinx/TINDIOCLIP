# Test plan

Run python -m unittest discover -s tests -v. Six tests passed locally, including real mixed-source render, source hash preservation, persistence, undo/redo, overwrite refusal, pre-cancel, legacy loading, fade/color decoded-frame checks, relink rejection and escaping. Tk startup with new controls and a one-second 1080p CPU encode/decode passed. Chromium screenshot timed out. Full manual editing, multitrack, upstream runtimes, target Windows/AMD and hosted CI remain unverified. Never count missing tests as passing.
