"""python studio/small.py in.mp4 out.mp4 [megabytes=7.2] [codec=x264|x265]
Makes a copy that fits a size limit (two passes, full 1080x1920) and measures how close it stays to the original (SSIM, 1.0 = the same)."""
import json, os, re, subprocess, sys, tempfile
src, dst = sys.argv[1:3]; mb = float(sys.argv[3]) if len(sys.argv) > 3 else 7.2; codec = sys.argv[4] if len(sys.argv) > 4 else 'x264'
run = lambda c: subprocess.run(['nice', '-n', '4', 'ffmpeg', '-hide_banner', '-y'] + c, capture_output=True, text=True)
sec = float(json.loads(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'json', src], capture_output=True, text=True).stdout)['format']['duration'])
audio = 160; video = int(mb * 8e6 / sec / 1000 - audio - 12); log = tempfile.mkdtemp() + '/p'
if codec == 'x265':
    base = ['-i', src, '-c:v', 'libx265', '-preset', 'medium', '-tag:v', 'hvc1', '-b:v', f'{video}k', '-pix_fmt', 'yuv420p']
    p1, p2 = ['-x265-params', f'pass=1:stats={log}:log-level=error', '-an', '-f', 'null', '/dev/null'], ['-x265-params', f'pass=2:stats={log}:log-level=error']
else:
    base = ['-i', src, '-c:v', 'libx264', '-preset', 'slow', '-b:v', f'{video}k', '-maxrate', f'{video * 3}k', '-bufsize', f'{video * 6}k', '-pix_fmt', 'yuv420p', '-passlogfile', log]
    p1, p2 = ['-pass', '1', '-an', '-f', 'null', '/dev/null'], ['-pass', '2']
r = run(base + p1); assert r.returncode == 0, r.stderr[-800:]
r = run(base + p2 + ['-c:a', 'aac', '-b:a', f'{audio}k', '-movflags', '+faststart', dst]); assert r.returncode == 0, r.stderr[-800:]
q = run(['-i', dst, '-i', src, '-lavfi', '[0:v][1:v]ssim', '-an', '-f', 'null', '-']); m = re.findall(r'All:([\d.]+)', q.stderr)
print(f'{os.path.basename(dst)}: {sec:.1f} s, {os.path.getsize(dst) / 1e6:.2f} MB, video {video} kbit/s, {codec}, SSIM {m[-1] if m else "?"}')
