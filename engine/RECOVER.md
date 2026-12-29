# Rebuilding the engine on a new machine
1. Copy engine/ into the work folder (next to the projects, hf and voice-venv folders from setup.sh).
2. Sign each channel in again: `python3 engine/ytpush.py login CLIENT.json NAME`, then `finish`. Tokens stay in ~/.ytpush and are never committed.
3. Rules, measurements and the job list are private and are not stored here.
4. Check: `python3 engine/scorecard.py test`, then `python3 engine/schedule.py check`.
