"""Record every spoken line that is still missing (two takes each), then listen back with a speech recognizer.

    python studio/quick/voices.py <project> [name ...]
"""
import json, os, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); here = os.path.join(os.path.abspath(sys.argv[1]), 'quick'); J = json.load(open(f'{here}/quick.json')); names = sys.argv[2:] or list(J)
env = dict(os.environ, HF_HOME=f'{ROOT}/hf', HF_HUB_OFFLINE='1', HF_HUB_DISABLE_PROGRESS_BARS='1'); py = f'{ROOT}/voice-venv/bin/python'
todo = [n for n in names if not os.path.exists(f'{here}/{n}/takes/report.json')]
if todo:
    lines, where = [], []
    for n in todo:
        for i, t in enumerate(J[n]['say']): lines.append(t); where.append((n, i, J[n]['voice']))
    pool = f'{here}/pool'; os.makedirs(pool, exist_ok=True)
    for f in os.listdir(pool): os.remove(f'{pool}/{f}')
    json.dump(lines, open(f'{here}/pool.json', 'w'))
    for v in sorted({w[2] for w in where}): subprocess.run(['nice', '-n', '5', py, f'{ROOT}/studio/voice/say.py', f'{here}/pool.json', pool, '--voice', v, '--takes', '2', '--only', *[str(k) for k, w in enumerate(where) if w[2] == v]], env=env, check=True)
    subprocess.run(['nice', '-n', '5', py, f'{ROOT}/studio/voice/check.py', f'{here}/pool.json', pool], env=env, check=True)
    R = json.load(open(f'{pool}/report.json'))
    for n in todo:
        os.makedirs(f'{here}/{n}/takes', exist_ok=True); json.dump(J[n]['say'], open(f'{here}/{n}/lines.json', 'w')); mine = {}
        for k, (m, i, _) in enumerate(where):
            if m != n: continue
            for t in range(2):
                if f'{k:02d}_{t}' in R: os.replace(f'{pool}/{k:02d}_{t}.wav', f'{here}/{n}/takes/{i:02d}_{t}.wav'); mine[f'{i:02d}_{t}'] = dict(R[f'{k:02d}_{t}'], line=i)
        json.dump(mine, open(f'{here}/{n}/takes/report.json', 'w'), indent=1)
print('voices ready:', ', '.join(names))
