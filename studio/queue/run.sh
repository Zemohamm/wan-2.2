#!/bin/bash
# Runs the lines of a jobs file one after another, from the repository folder.
#   studio/queue/run.sh projects/ads/_queue/jobs.txt >> queue.log 2>&1 &
# Lines added later are picked up. A line "stop" ends it. One heavy model runs at a time, so 16 GB of memory is enough.
jobs=$(realpath "$1"); cd "$(dirname "$0")/../.." || exit 1; n=0
while true; do
  n=$((n+1)); while [ "$(wc -l < "$jobs")" -lt "$n" ]; do sleep 3; done
  line=$(sed -n "${n}p" "$jobs"); [ -z "$line" ] && continue; [ "$line" = stop ] && break
  echo "== $(date +%H:%M:%S) start $n: $line"; bash -c "$line" 2>&1 | grep --line-buffered -v -i "warn\|config attributes\|There are modules\|^$"; echo "== $(date +%H:%M:%S) end $n"
done
