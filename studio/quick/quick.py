"""A 6 to 8 second vertical video from one poster: headline, moving picture, then the name and number.

    python studio/quick/quick.py <project> name ... [--sound | --final]

<project> holds:
  posters.json          texts and colors, shared with studio/posters/poster.js
  quick/quick.json      for each name: the two spoken lines, voice, mood, sound effects
  quick/<name>/takes/   recorded by voices.py
  art/<name>.png        the still picture, and clips/<name>/ if it was animated (see studio/queue/frames.py)
--sound builds only the sound. --final makes the version without the sample line, for a customer who has paid.
"""
import json, os, subprocess, sys, shutil
STUDIO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [f'{STUDIO}/promo', STUDIO]
import beats as b, foley as f, sound as s
from ad import Ad
import ad as maker
project, names = os.path.abspath(sys.argv[1]), [a for a in sys.argv[2:] if not a.startswith('--')]
here = f'{project}/quick'; J = json.load(open(f'{here}/quick.json')); P = json.load(open(f'{project}/posters.json'))
MOOD = dict(pop=(112, "X...x...X...x...", "....X.......X...", "..x...x...x...x."), party=(122, "X...X...X...X...", "....X.......X..x", "..x...x...x...x."), soft=(96, "X.......x.......", "........x.......", "x...x...x...x..."), epic=(100, "X..x..X.X..x..X.", "....X.......X...", "x.x.x.x.x.x.x.x."))
BARS = dict(pop=[("C2", ("E4", "G4", "B4", "D5")), ("A1", ("C4", "E4", "G4", "B4"))], party=[("F1", ("A3", "C4", "E4", "G4")), ("G1", ("B3", "D4", "F4", "A4"))], soft=[("C2", ("E4", "G4", "B4", "D5")), ("F1", ("A3", "C4", "E4", "G4"))], epic=[("D2", ("D4", "F4", "A4", "C5")), ("A#1", ("D4", "F4", "A4", "C5"))])
FX = dict(shutter=lambda: (s.shutter(), .30), whoosh=lambda: (s.whoosh(.4), .22), slide=lambda: (s.slide(.6), .24), scratch=lambda: (f.scratch(), .26), ding=lambda: (f.ding(), .26), sob=lambda: (s.fade(f.wind(2.4, 2), .3, .6), .10), pop=lambda: (s.pop(), .30), sparkle=lambda: (f.sparkle("G5", (0, 4, 7, 12, 16)), .16), wind=lambda: (s.fade(f.wind(3.0, 2), .3, .6), .12), snap=lambda: (b.snap(), .5), boing=lambda: (f.boing(), .34), punch=lambda: (f.punch(), .40), thunder=lambda: (s.thunder(2.4), .22))
def best(folder, i):
    R = json.load(open(f'{folder}/report.json')); return max((k for k in R if R[k]['line'] == i), key=lambda k: (R[k]['match'], -R[k]['longest_gap']))
for n in names:
    q, p, home = J[n], P[n], f'{here}/{n}'
    if '--final' in sys.argv:  # paid: same video without the sample line
        paid = f'{home}/{n}_final'; os.makedirs(paid, exist_ok=True)
        for x in ('scene.js', 'mix.wav', 'words.json', 'still.png', 'clips'): os.path.lexists(f'{paid}/{x}') or os.symlink(f'{home}/{x}', f'{paid}/{x}')
        maker.movie(paid); continue
    ad = Ad(home, [dict(take=best(f'{home}/takes', i), gap=.42 if i == 0 else .25, longest=.42) for i in range(len(q['say']))], lead=.22, tail=2.1)
    bpm, kick, clap, hat = MOOD[q['mood']]; song = b.Song(ad.length, bpm, swing=.08); beat, name = song.beat, ad.line(1)
    song.drums(.05, ad.length - .9, [{"kick": kick, "clap": clap, "hat": hat, "shaker": "xoxoxoxoxoxoxoxo"}]); k = 0
    while .05 + k * 4 * beat < ad.length - 1.0:
        at, (low, chord) = .05 + k * 4 * beat, BARS[q['mood']][k % 2]
        for w in (.5, 1.5, 2.5, 3.5): song.play(b.keys(chord, .34, .8) if q['mood'] != 'epic' else b.brass(chord, .3, 2600, k), at + w * beat, .26)
        for w in (0, .75, 2, 2.75, 3.5): song.play(b.bass(low, .22, "pop"), at + w * beat, .40)
        k += 1
    song.play(b.crash(2), name - .02, .22); ad.hit(b.kick("deep"), name - .02, .34); ad.hit(s.whoosh(.35), name - .32, .18)
    for what, word, off in q['fx']: snd, gain = FX[what](); ad.hit(snd, max(0, ad.at(word) + off), gain)
    ad.cues = dict(a=ad.at(q['hit'][0]), b=ad.at(q['hit'][1]), name=name); ad.finish(song.finish(.7), music_lufs=-20.5, duck=6.5)
    clip = f'{project}/clips/{n}'; os.makedirs(f'{home}/clips', exist_ok=True); art = f"{project}/{p.get('art') or f'art/{n}.png'}"
    if os.path.isdir(clip) and not os.path.lexists(f'{home}/clips/main'): os.symlink(os.path.realpath(clip), f'{home}/clips/main')
    shutil.copy(art, f'{home}/still.png'); keep = {k: p.get(k) for k in ('top', 'hi', 'ex', 'bar', 'name', 'phone', 'tag', 'shade')}
    keep['top'] = p.get('vtop') or p['top']; keep['dy'] = q.get('dy', 0)
    open(f'{home}/scene.js', 'w').write(f'const J = {json.dumps(keep)};\n' + open(f'{STUDIO}/quick/scene_quick.js').read())
    if '--sound' not in sys.argv: maker.movie(home)
