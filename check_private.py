#!/usr/bin/env python3
"""This repository is public: look for private details in the files that are about to be saved.

    python3 check_private.py          every file git knows about, staged ones included

Finds email addresses, phone numbers, keys and tokens, private key blocks, and big or binary files.
Extra words (names, customers, streets) can be listed one per line in a file OUTSIDE this repository;
its path goes in the environment variable PRIVATE_WORDS, or in git's local setting private.words.
"""
import os, re, subprocess, sys

RULES = {
    "email address": r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+\.[A-Za-z]{2,}",
    "phone number": r"(?<![\d.])(?:\(\d{3}\)\s?|\d{3}[-.\s])\d{3}[-.\s]\d{4}(?!\d)",
    "key or token": r"(?:AKIA[0-9A-Z]{16}|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_\w{20,}|hf_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9_-]{20,}|AIza[\w-]{30,}|xox[abprs]-[\w-]{10,}|ya29\.[\w-]{20,}|eyJ[\w-]{20,}\.[\w-]{10,})",
    "private key": r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
    "password": r"(?i)\b(?:password|passwd|secret|api[_-]?key|access[_-]?token)\b\s*[:=]\s*['\"][^'\"]{6,}['\"]",
}
FINE = (".ttf",)            # fonts, each with its licence next to it
LICENCES = "LICENSE.txt"     # these name the font makers, with their public addresses
git = lambda *a: subprocess.run(["git", *a], capture_output=True, text=True).stdout.strip()
words_file = os.environ.get("PRIVATE_WORDS") or git("config", "--local", "private.words")
words = [w.strip() for w in open(words_file, encoding="utf-8")] if words_file and os.path.exists(words_file) else []
words = [w for w in words if w and not w.startswith("#")]
found = 0
for name in filter(None, git("ls-files", "--cached").split("\n")):
    if name.endswith(FINE) or not os.path.exists(name): continue
    data = open(name, "rb").read()
    if b"\0" in data[:4000] or len(data) > 400_000: print(f"{name}: big or binary file"); found += 1; continue
    for number, line in enumerate(data.decode("utf-8", "replace").split("\n"), 1):
        if not name.endswith(LICENCES) and name != "check_private.py":
            for what, rule in RULES.items():
                if re.search(rule, line): print(f"{name}:{number}: {what}"); found += 1
        for w in words:
            if re.search(rf"(?<!\w){re.escape(w)}(?!\w)", line, re.I): print(f"{name}:{number}: word from the private list"); found += 1
print(f"{found} to look at" if found else f"nothing private found ({len(words)} private words checked)")
sys.exit(1 if found else 0)
