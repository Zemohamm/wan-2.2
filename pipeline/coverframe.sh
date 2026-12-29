#!/bin/bash
# Put the hook cover on the first frames: coverframe.sh NAME  -> NAME/NAME-cover.mp4
set -e
cd "$(dirname "$0")/$1"
fps=$(ffprobe -v error -select_streams v:0 -show_entries stream=r_frame_rate -of csv=p=0 "$1-final.mp4")
rate=$(ffprobe -v error -select_streams a:0 -show_entries stream=sample_rate -of csv=p=0 "$1-final.mp4")
ffmpeg -v error -y -loop 1 -framerate "$fps" -t 0.35 -i cover.jpg -f lavfi -t 0.35 -i "anullsrc=r=$rate:cl=stereo" -i "$1-final.mp4" \
  -filter_complex "[0:v]scale=1080:1920,setsar=1,format=yuv420p[c];[2:v]scale=1080:1920,setsar=1,format=yuv420p[v];[2:a]aformat=sample_rates=$rate:channel_layouts=stereo[a];[c][1:a][v][a]concat=n=2:v=1:a=1[ov][oa]" \
  -map "[ov]" -map "[oa]" -c:v libx264 -preset veryfast -crf 20 -c:a aac -b:a 192k -movflags +faststart "$1-cover.mp4"
