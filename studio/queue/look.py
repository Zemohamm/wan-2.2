"""python studio/queue/look.py <project folder> <out.jpg> <columns> <seconds> ...   contact sheet; missing pictures show as cards"""
import os, sys
sys.path[:0] = [os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'promo')]
import ad
project, out, columns, *times = sys.argv[1:]
ad.sheet(project, [float(t) for t in times], out, width=300, columns=int(columns), loose=True)
