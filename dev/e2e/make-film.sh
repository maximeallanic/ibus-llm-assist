#!/usr/bin/env bash
# The README film from a `run.sh ... --record` run: the recorded frames at the times they were taken, except that a
# stretch where nothing changes on screen (the model thinking) is held for at most HOLD seconds, and the whole is
# played SPEED times faster so that it lasts about 13 s. Nothing is drawn or retouched.
#
#   dev/e2e/make-film.sh OUT DEST.gif [SPEED=1.9] [HOLD=0.7]
set -euo pipefail
OUT=$(realpath "${1:?run output}")
DEST=${2:?destination .gif}
SPEED=${3:-1.9}
HOLD=${4:-0.7}
command -v ffmpeg >/dev/null || { echo "ffmpeg is needed" >&2; exit 1; }
python3 -I - "$OUT" "$HOLD" >"$OUT/film.ffconcat" <<'PY'
import hashlib
import sys
from pathlib import Path

out, hold = Path(sys.argv[1]), float(sys.argv[2])
times = [float(t) for t in (out / 'frames.txt').read_text().split()]
frame = lambda i: out / 'frames' / f'{i + 1:04d}.png'
digest = [hashlib.md5(frame(i).read_bytes()).hexdigest() for i in range(len(times))]
print('ffconcat version 1.0')
start = 0
for i in range(1, len(times) + 1):
    if i == len(times) or digest[i] != digest[start]:
        last = i == len(times)
        duration = 2.2 if last else min(times[i] - times[start], hold)   # the last picture stays on screen
        print(f"file '{frame(start)}'\nduration {duration:.3f}")
        start = i
print(f"file '{frame(len(times) - 1)}'")
PY
width=$(python3 -I -c 'import json,sys; print(json.load(open(sys.argv[1]))["frame"][2] * 5 // 6 // 2 * 2)' "$OUT/geometry.json")
ffmpeg -loglevel error -y -f concat -safe 0 -i "$OUT/film.ffconcat" \
    -vf "setpts=PTS/$SPEED,fps=15,scale=$width:-2:flags=lanczos,split[a][b];[a]palettegen=max_colors=96:stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=5" \
    -loop 0 "$DEST"
ls -l "$DEST"
