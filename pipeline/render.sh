# render.sh <folder name>: builds scene.js, renders, makes the final file; prints DONE or FAILED
cd /home/user/wan22; n=$1; cat projects/hv/lib.js projects/hv/$n/story.js > projects/hv/$n/scene.js; rm -rf projects/hv/$n/frames
if venv/bin/python -c "import sys; sys.path[:0]=['studio/promo']; import ad; ad.movie('projects/hv/$n', fps=24)"; then echo "DONE $n"; else echo "FAILED $n"; fi
