# 汪喵回家 — 協尋 Reel 配樂產生器（真鋼琴取樣＋柔和弦樂鋪底＋殘響）
# 鋼琴：Salamander Grand Piano V3（Alexander Holm，CC BY 3.0），取自 npm @audio-samples/piano-mp3-velocity4/6/8
# 用法：python3 make_music.py <取樣資料夾 node_modules/@audio-samples> <輸出資料夾>
# 每首約 36 秒，慢、溫柔、不吵（找狗是嚴肅的事），結尾自然收掉，可以配 30~35 秒的 Reel。
import os, random, subprocess, sys
import numpy as np
from scipy.signal import fftconvolve, butter, sosfilt

SR = 44100
NOTE = {'C': 0, 'C#': 1, 'D': 2, 'D#': 3, 'E': 4, 'F': 5, 'F#': 6, 'G': 7, 'G#': 8, 'A': 9, 'A#': 10, 'B': 11}
ROOTS = ['C', 'D#', 'F#', 'A']   # 取樣只有每隔小三度一個音，其他音用最近的取樣微調音高

def load(path):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-f', 'f32le', '-ac', '2', '-ar', str(SR), '-'], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2).copy()

class Piano:
    def __init__(self, base):
        self.s = {}
        for v in (4, 6, 8):
            d = f'{base}/piano-mp3-velocity{v}/audio'
            for f in os.listdir(d):
                name = f[:-len(f'v{v}.mp3')]; n, o = name[:-1], int(name[-1])
                self.s[(v, 12 * (o + 1) + NOTE[n])] = load(f'{d}/{f}')
        self.keys = sorted({k for _, k in self.s})
    def note(self, midi, vel, dur):
        layer = 4 if vel < .42 else 6 if vel < .7 else 8
        root = min(self.keys, key=lambda k: abs(k - midi))
        smp = self.s[(layer, root)]; ratio = 2 ** ((midi - root) / 12)
        n = int(min(len(smp) / ratio, (dur + 1.2) * SR))
        idx = np.arange(n) * ratio; i0 = idx.astype(int); fr = (idx - i0)[:, None]
        out = smp[i0] * (1 - fr) + smp[np.minimum(i0 + 1, len(smp) - 1)] * fr
        rel = int(.9 * SR); end = min(n, int(dur * SR))   # 放開後 0.9 秒自然消失
        env = np.ones(n); tail = np.linspace(1, 0, rel) ** 2
        env[end:end + rel] = tail[:max(0, min(rel, n - end))]; env[end + rel:] = 0
        return out * env[:, None] * (0.35 + 0.65 * vel)

def pad(freqs, dur, amp=.05):
    """很淡的弦樂鋪底：幾個微微走音的正弦泛音，慢慢進來、慢慢出去"""
    t = np.arange(int(dur * SR)) / SR; sig = np.zeros((len(t), 2))
    for f in freqs:
        for det, pan in ((-.0025, .3), (.0025, .7)):
            w = np.zeros_like(t)
            for h, a in ((1, 1), (2, .35), (3, .12)):
                w += a * np.sin(2 * np.pi * f * h * (1 + det) * t + random.random() * 6)
            sig[:, 0] += w * (1 - pan); sig[:, 1] += w * pan
    a = min(1.2, dur / 3); env = np.minimum(1, np.minimum(t / a, (dur - t) / a)).clip(0) ** 1.5
    sos = butter(2, 1800, 'low', fs=SR, output='sos')
    return sosfilt(sos, sig * env[:, None], axis=0) * amp / max(1, len(freqs))

def reverb(x, seconds=2.6, wet=.28):
    n = int(seconds * SR); t = np.arange(n) / SR
    ir = np.random.default_rng(1).standard_normal((n, 2)) * np.exp(-t / (seconds / 6.5))[:, None]
    ir = sosfilt(butter(1, 5000, 'low', fs=SR, output='sos'), ir, axis=0); ir[:int(.012 * SR)] = 0; ir /= np.abs(ir).sum(0) ** .5 * 3
    w = np.stack([fftconvolve(x[:, c], ir[:, c])[:len(x)] for c in (0, 1)], 1)
    return x * (1 - wet) + w * wet

def mtof(m): return 440 * 2 ** ((m - 69) / 12)

# 和弦用調內級數表示；每首不同調、速度、伴奏型態
MAJ = [0, 2, 4, 5, 7, 9, 11]
def chord(key, deg, kind='triad'):
    sc = [key + x for x in MAJ]; r = deg - 1
    tones = [sc[r % 7] + 12 * (r // 7), sc[(r + 2) % 7] + 12 * ((r + 2) // 7), sc[(r + 4) % 7] + 12 * ((r + 4) // 7)]
    if kind == '7': tones.append(sc[(r + 6) % 7] + 12 * ((r + 6) // 7))
    if kind == 'add9': tones.append(sc[(r + 1) % 7] + 12 * ((r + 1) // 7) + 12)
    return tones

PIECES = [
    dict(id='m_dawn',  key=60, bpm=66, prog=[(1, 'add9'), (5, 'triad'), (6, '7'), (4, 'add9')], style='arp'),
    dict(id='m_home',  key=65, bpm=70, prog=[(6, '7'), (4, 'add9'), (1, 'add9'), (5, 'triad')], style='broken'),
    dict(id='m_light', key=62, bpm=64, prog=[(1, 'add9'), (3, '7'), (4, 'add9'), (5, 'triad')], style='arp'),
    dict(id='m_rain',  key=57, bpm=60, prog=[(4, 'add9'), (5, 'triad'), (3, '7'), (6, '7')], style='block'),
    dict(id='m_path',  key=63, bpm=72, prog=[(1, 'triad'), (6, '7'), (2, '7'), (5, 'triad')], style='broken'),
    dict(id='m_wait',  key=58, bpm=62, prog=[(6, '7'), (5, 'triad'), (4, 'add9'), (1, 'add9')], style='arp'),
    dict(id='m_sky',   key=67, bpm=68, prog=[(1, 'add9'), (4, 'add9'), (6, '7'), (5, 'triad')], style='block'),
    dict(id='m_street', key=61, bpm=66, prog=[(4, 'add9'), (1, 'add9'), (5, 'triad'), (6, '7')], style='broken'),
]

def compose(P, piano, total=41.0, seed=0):
    rnd = random.Random(seed); beat = 60 / P['bpm']; bar = beat * 4
    out = np.zeros((int((total + 3) * SR), 2))
    def put(sig, t, gain=1.):
        i = max(0, int(t * SR)); j = min(len(out), i + len(sig))
        if j > i: out[i:j] += sig[:j - i] * gain
    nbars = int((total - 2.5) / bar)
    key = P['key'] - 12   # 伴奏低八度
    prev_top = None; phrase = {}
    for b in range(nbars + 1):
        deg, kind = P['prog'][b % len(P['prog'])]; last = b == nbars
        if last: deg, kind = 1, 'add9'
        tones = chord(key, deg, kind); t0 = b * bar + rnd.uniform(0, .015)
        bass = tones[0] - 12
        put(piano.note(bass, .34 + rnd.uniform(-.04, .04), bar * (1.6 if last else 1.0)), t0, .6)
        put(pad([mtof(x + 12) for x in tones[:3]], bar + .8), t0)
        if last:   # 最後一個和弦慢慢琶音、留長音
            for i, m in enumerate(tones + [tones[0] + 12, tones[1] + 12]): put(piano.note(m + 12, .3, 4.5), t0 + i * .18)
            break
        hi = [m + 12 for m in tones]
        if P['style'] == 'arp':
            seq = [hi[0], hi[1], hi[2], hi[-1] + (12 if kind == 'triad' else 0), hi[2], hi[1], hi[2], hi[-1]]
            for i, m in enumerate(seq): put(piano.note(m, .28 + .08 * (i % 4 == 0) + rnd.uniform(-.03, .03), beat * 1.2), t0 + i * beat / 2 + rnd.uniform(-.01, .01))
        elif P['style'] == 'broken':
            for i, m in enumerate([hi[0], hi[2], hi[1], hi[2]]): put(piano.note(m, .3 + rnd.uniform(-.03, .03), beat * 1.6), t0 + i * beat)
        else:
            for m in hi[:3]: put(piano.note(m, .3 + rnd.uniform(-.03, .03), bar * .9), t0 + rnd.uniform(0, .03))
            for m in hi[1:3]: put(piano.note(m, .24, beat * 1.4), t0 + beat * 2.5)
        # 旋律：從第 2 小節開始，每小節 2~3 個音，以和弦內音為主、級進移動，聽起來安穩
        if b >= 2:
            k4 = (b - 2) % len(P['prog'])
            if k4 not in phrase:   # 第一次：依和弦內音、級進產生一句旋律；之後同一句重複（音樂才有「旋律感」）
                pool = sorted({m + 24 for m in tones} | {m + 12 for m in tones if m + 12 >= P['key'] + 2})
                pool = [m for m in pool if P['key'] + 2 <= m <= P['key'] + 19] or [tones[0] + 24]
                top = min(pool, key=lambda m: abs(m - (prev_top or pool[len(pool) // 2])) + rnd.random() * 2)
                rhythm = rnd.choice([[0, 2.5], [0, 2, 3], [0, 3], [1, 3]])
                notes = []
                for k, pos in enumerate(rhythm):
                    m = top if k == 0 else min(pool, key=lambda x: abs(x - top + rnd.choice([-3, -2, 2, 3])))
                    ln = (rhythm[k + 1] - pos) * beat if k + 1 < len(rhythm) else (4 - pos) * beat
                    notes.append((m, pos, ln))
                phrase[k4] = notes; prev_top = top
            again = b - 2 >= len(P['prog'])
            for m, pos, ln in phrase[k4]:
                put(piano.note(m + (12 if again and rnd.random() < 0 else 0), .44 + (.04 if again else 0) + rnd.uniform(-.04, .04), ln * 1.1), t0 + pos * beat + rnd.uniform(0, .02), .95)
    end = int((total + 2.5) * SR); out = out[:end]
    out = sosfilt(butter(2, 45, 'high', fs=SR, output='sos'), out, axis=0)
    out = reverb(out)
    fade = int(2.0 * SR); out[-fade:] *= np.linspace(1, 0, fade)[:, None] ** 1.5
    out /= max(1e-6, np.abs(out).max()) / .8
    return out.astype(np.float32)

def main():
    base, dst = sys.argv[1], sys.argv[2]; os.makedirs(dst, exist_ok=True)
    piano = Piano(base)
    only = sys.argv[3:] or [p['id'] for p in PIECES]
    for i, P in enumerate(PIECES):
        if P['id'] not in only: continue
        x = compose(P, piano, seed=i + 7)
        wav = f'{dst}/{P["id"]}.wav'; m4a = f'{dst}/{P["id"]}.m4a'
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '2', '-i', '-', wav], input=x.tobytes(), check=True)
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', wav, '-af', 'loudnorm=I=-20:TP=-2:LRA=11', '-ar', str(SR), '-c:a', 'aac', '-b:a', '160k', m4a], check=True)
        os.remove(wav); print(P['id'], 'ok')

if __name__ == '__main__':
    main()
