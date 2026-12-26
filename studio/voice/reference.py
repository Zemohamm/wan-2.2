"""Make the stock synthetic reference voices once (Kokoro-82M, Apache 2.0). No real person is copied."""
import sys
from pathlib import Path
import numpy as np, soundfile as sf
from kokoro import KModel, KPipeline
LINES = {
    "af_sky": "Okay, wait, you have to hear this. So I was scrolling last night, right? And I see this post, and at first I'm like, no way. That can't be real! But then I looked a little closer, and honestly? It kind of changes everything. Like, how did nobody else notice this?",
    "am_michael": "Hey, real quick, before you scroll past this. My buddy walked in there last week, didn't even have an appointment, right? And he walked out looking like a whole different guy. I'm serious! So I went the next day. And honestly? I get it now. Best decision I made all year.",
    "am_puck": "Oh, this is gonna be good. Okay, so, you start with the bread, right? And then you just keep going. And going! And I'm standing there like, there is no way that's going to fit in my mouth. But guess what? It fit! Best lunch I've had all year.",
    "am_fenrir": "All right, listen up! I know you're tired. I know it's cold outside, and your bed is really, really comfortable. But you showed up anyway, didn't you? That's the whole secret. You just keep showing up. So come on, hands up, let's go to work!",
    "af_heart": "Oh my gosh, okay, so we finally went there last night, and I have to tell you about it. The food came out, and the whole table just went quiet. You know when that happens? Every single plate was empty in, like, ten minutes. I already want to go back. I'm not even kidding!",
    "af_aoede": "Hey, come here for a second. I heard something out in the hallway, and I swear it sounded like you. But you were right here with me the whole time. So tell me, honestly, who was knocking on that door?",
    "am_santa": "Hmm? What time is it? Oh, my goodness, I must have dozed off again. I was only resting my eyes, you know. Did I miss the big countdown? You should have poked me, dear. Now, where on earth did I put my glasses?",
    "bf_emma": "Oh, nothing much, my dear. I just sat right here the whole evening, had my tea, and did a little knitting. You know me. Nothing exciting ever happens to me. Why do you ask?",
}
out = Path(__file__).parent; model = KModel(repo_id="hexgrad/Kokoro-82M").eval()
pipe = KPipeline(lang_code="a", repo_id="hexgrad/Kokoro-82M", model=model)
for voice in sys.argv[1:] or LINES:
    wav = np.concatenate([np.asarray(r.audio) for r in pipe(LINES[voice], voice=voice, speed=1.08)])
    sf.write(out / f"ref_{voice}.wav", wav, 24000); print(voice, f"{len(wav)/24000:.1f}s")
