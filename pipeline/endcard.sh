# endcard.sh <name>: adds the subscribe line to projects/hv/<name>/<name>.mp4, writes <name>-final.mp4
cd /home/user/wan22; n=$1; d=projects/hv/$n; v=$d/$n.mp4
D=$(ffprobe -v error -show_entries format=duration -of csv=p=0 $v)
next=""; [ -f $d/next.txt ] && next=",drawtext=fontfile=./studio_old/fonts/anton.ttf:textfile=$d/next.txt:fontsize=80:fontcolor=white:box=1:boxcolor=0xd6121f:boxborderw=24:x=(w-tw)/2:y=1220"
ffmpeg -v error -y -sseof -0.1 -i $v -frames:v 1 $d/last.png
ffmpeg -v error -y -loop 1 -framerate 24 -t 2.9 -i $d/last.png -ss 0.3 -t 3.45 -i projects/hv/cta/takes/cta_s21.wav -filter_complex "[0:v]scale=1080:1920,eq=brightness=-0.35,drawtext=fontfile=./studio_old/fonts/anton.ttf:text='SUBSCRIBE':fontsize=190:fontcolor=0xffd23f:borderw=10:bordercolor=black:x=(w-tw)/2:y=760,drawtext=fontfile=./studio_old/fonts/anton.ttf:text='+ FOLLOW':fontsize=150:fontcolor=white:borderw=10:bordercolor=black:x=(w-tw)/2:y=990${next},format=yuv420p,setsar=1[v];[1:a]atempo=1.2,aresample=48000,pan=stereo|c0=c0|c1=c0,apad,atrim=0:2.9[a]" -map "[v]" -map "[a]" -c:v libx264 -crf 19 -c:a aac -b:a 192k $d/end.mp4
ffmpeg -v error -y -i $v -i $d/end.mp4 -filter_complex "[0:v]fps=24,format=yuv420p,setsar=1[v0];[0:a]aresample=48000,aformat=channel_layouts=stereo[a0];[v0][a0][1:v][1:a]concat=n=2:v=1:a=1[v][a]" -map "[v]" -map "[a]" -c:v libx264 -preset medium -crf 20 -c:a aac -b:a 192k -movflags +faststart $d/$n-final.mp4 && rm $d/end.mp4 $d/last.png
ffprobe -v error -show_entries format=duration,size -of csv=p=0 $d/$n-final.mp4
