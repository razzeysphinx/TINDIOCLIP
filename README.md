# TINDIOCLIP — local editing alpha

Standalone, non-destructive desktop editor. Windows 11 / Ryzen 5600 / AMD RX 6600 / 16 GB target. Early alpha, not complete professional MVP.

## Run

Install Python 3.10+ with Tcl/Tk and FFmpeg, ffprobe, ffplay and libx264 on PATH. Run `python app.py`. Test: `python -m unittest discover -s tests -v`.

Import videos, select a clip, set trim, volume, brightness, saturation and fades, then Apply. Relink replaces all references to selected source without modifying original media. Title HTML exports a new editable HTML scene directory with JSON parameters; not an MP4. Source preview and external playback do not show effects. Export MP4 applies effects.

Six tests passed locally on Linux, and Tk startup passed. Windows/AMD, upstream runtime, multitrack editing and full UI acceptance remain pending. No paid APIs, binary distribution, publishing or deployment. Full alpha documentation and original MASTER_SPEC.md remain in the supplied archive until source import is complete.
