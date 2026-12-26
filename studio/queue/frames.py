"""Turn finished clips into picture folders the ads can draw.
  python studio/queue/frames.py <project folder> name[:cut] ...     mp4/<name>_s1.mp4 -> clips/<name>/0001.jpg ... + count.json
name:cut also cuts the character out of the background into clips/<name>_cut."""
import json, pathlib, shutil, subprocess, sys
SKIP = 5  # the video model shifts the colors during its first pictures; leaving them out avoids a visible jump
STUDIO = pathlib.Path(__file__).resolve().parents[1]
def frames(folder, name):
    src = folder / "mp4" / f"{name}_s1.mp4"; dst = folder / "clips" / name
    if dst.exists(): shutil.rmtree(dst)
    dst.mkdir(parents=True); subprocess.run(["ffmpeg", "-v", "error", "-i", str(src), "-vf", f"select='gte(n,{SKIP})'", "-fps_mode", "passthrough", "-q:v", "2", str(dst / "%04d.jpg")], check=True)
    n = len(list(dst.glob("*.jpg"))); (dst / "count.json").write_text(json.dumps(dict(count=n))); print(folder.name, name, n, "pictures", flush=True); return dst
if __name__ == "__main__":
    project = pathlib.Path(sys.argv[1]).resolve()
    for a in sys.argv[2:]:
        name, _, cut = a.partition(":"); d = frames(project, name)
        if cut: subprocess.run(["nice", "-n", "5", sys.executable, str(STUDIO / "cutout.py"), str(d), str(d.with_name(name + "_cut"))], check=True)
