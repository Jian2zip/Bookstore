import sys, json, numpy as np, soundfile as sf
from scipy.signal import butter, sosfilt, fftconvolve, resample_poly

D = sys.argv[1]
SR = 44100
tl = json.load(open(D + '/timeline.json'))
DUR = tl['duration']
N = int(DUR * SR) + SR
rng = np.random.default_rng(7)
L = np.zeros(N); R = np.zeros(N)          # dry music bus
RV = np.zeros(N)                          # reverb send (mono)
SFX = np.zeros(N)

S = {}
for i, l in enumerate(tl['lines']):
    nx = tl['lines'][i + 1]['start'] if i + 1 < len(tl['lines']) else DUR
    S[l['scene']] = (l['start'], nx - l['start'])
def P(t, s): a, d = S[s]; return min(1, max(0, (t - a) / d))

def mtof(m): return 440 * 2 ** ((m - 69) / 12)
def bp(x, lo, hi, o=2): return sosfilt(butter(o, [lo, hi], 'bandpass', fs=SR, output='sos'), x)
def lp(x, f, o=2): return sosfilt(butter(o, f, 'lowpass', fs=SR, output='sos'), x)
def hp(x, f, o=2): return sosfilt(butter(o, f, 'highpass', fs=SR, output='sos'), x)

def put(buf, t, x, g=1.0):
    i = int(t * SR)
    if i < 0: x = x[-i:]; i = 0
    n = min(len(x), len(buf) - i)
    if n > 0: buf[i:i + n] += g * x[:n]
def place(t, x, g=1.0, pan=0.0, rev=0.2):
    put(L, t, x, g * np.sqrt(0.5 * (1 - pan))); put(R, t, x, g * np.sqrt(0.5 * (1 + pan))); put(RV, t, x, g * rev)

# ---------- instruments ----------
_ks = {}
def lute(freq, dur, bright=0.6, decay=0.9965):
    k = (round(freq, 2), round(dur, 2), bright)
    if k in _ks: return _ks[k]
    Nd = max(2, int(round(SR / freq - 0.5)))
    n = int(dur * SR)
    exc = rng.uniform(-1, 1, Nd)
    exc = bright * exc + (1 - bright) * np.convolve(exc, np.ones(4) / 4, 'same')
    pp = max(1, int(Nd * 0.13)); exc = exc - np.roll(exc, pp) * 0.8     # pluck near bridge
    out = np.zeros(n + 2 * Nd); out[:Nd] = exc
    for s in range(Nd, len(out), Nd):
        e = min(s + Nd, len(out))
        a = out[s - Nd:e - Nd]; b = out[s - Nd - 1:e - Nd - 1] if s - Nd - 1 >= 0 else np.concatenate(([0], out[s - Nd:e - Nd - 1]))
        out[s:e] = decay * 0.5 * (a + b)
    real = SR / (Nd + 0.5); ratio = freq / real
    idx = np.arange(n) * ratio
    y = np.interp(idx, np.arange(len(out)), out)
    y = y + 0.35 * bp(y, 180, 420) + 0.2 * bp(y, 900, 1600)            # body resonances
    y *= np.minimum(1, np.linspace(0, dur, n) * 400)
    fade = int(0.03 * SR); y[-fade:] *= np.linspace(1, 0, fade)
    y /= (np.max(np.abs(y)) + 1e-9)
    _ks[k] = y; return y

def drive(x, g=3.0): return np.tanh(g * x) / np.tanh(g)

def xiao(m, dur, vib=1.0):
    f0 = mtof(m); n = int(dur * SR); t = np.arange(n) / SR
    scoop = 1 - 0.02 * np.exp(-t / 0.06)
    vibr = 1 + 0.007 * vib * np.sin(2 * np.pi * 5.2 * t) * np.clip((t - 0.25) / 0.4, 0, 1)
    ph = 2 * np.pi * np.cumsum(f0 * scoop * vibr) / SR
    tone = np.sin(ph) + 0.22 * np.sin(2 * ph) + 0.1 * np.sin(3 * ph) + 0.03 * np.sin(4 * ph)
    breath = bp(rng.standard_normal(n), 1200, 5000) * 0.06 + lp(rng.standard_normal(n), 900) * np.sin(ph) * 0.12
    env = np.clip(t / 0.09, 0, 1) * np.clip((dur - t) / 0.16, 0, 1) * (0.85 + 0.15 * np.sin(np.pi * np.clip(t / dur, 0, 1)))
    return (tone * 0.8 + breath) * env

def kick():
    t = np.arange(int(0.45 * SR)) / SR
    ph = 2 * np.pi * np.cumsum(48 + 110 * np.exp(-t * 32)) / SR
    return np.sin(ph) * np.exp(-t * 8) + hp(rng.standard_normal(len(t)), 2000) * np.exp(-t * 300) * 0.3
def snare():
    t = np.arange(int(0.3 * SR)) / SR
    return 0.55 * np.sin(2 * np.pi * 185 * t) * np.exp(-t * 28) + bp(rng.standard_normal(len(t)), 1200, 8000) * np.exp(-t * 15) * 0.9
def hat(open_=False):
    t = np.arange(int((0.35 if open_ else 0.09) * SR)) / SR
    return hp(rng.standard_normal(len(t)), 7000, 4) * np.exp(-t * (9 if open_ else 50)) * 0.5
def crash():
    t = np.arange(int(2.8 * SR)) / SR
    return hp(rng.standard_normal(len(t)), 3500, 2) * np.exp(-t * 1.6) * 0.55
def bass(m, dur):
    f = mtof(m); n = int(dur * SR); t = np.arange(n) / SR
    ph = (f * t) % 1; saw = 2 * ph - 1
    y = lp(saw + 0.6 * np.sin(2 * np.pi * f * t), 700)
    return drive(y * np.clip(t / 0.005, 0, 1) * np.exp(-t * 2.2) * np.clip((dur - t) / 0.02, 0, 1), 1.8)

K, SN, HC, HO, CR = kick(), snare(), hat(), hat(True), crash()

# ---------- arrangement ----------
BPM = 110; B = 60 / BPM; BAR = 4 * B
T0 = S['title'][0] - 0.2                       # drums enter on the title cut
def bt(bar, beat=0): return T0 + bar * BAR + beat * B
CH = {'Em': 40, 'C': 36, 'G': 43, 'D': 38}      # bass roots (E2...)
PROG = ['Em', 'C', 'G', 'D']
SCALE = [64, 67, 69, 71, 74, 76, 79, 81, 83]

# intro: lute arpeggio + xiao call
for i, m in enumerate([52, 59, 64, 67, 71, 67, 64, 59, 52, 59, 64, 69]):
    place(0.35 + i * B, lute(mtof(m), 2.0, 0.5), 0.15, -0.35, 0.5)
for (b0, d, m) in [(0, 3, 71), (3, 1, 69), (4, 2, 67), (6, 0.75, 69), (6.75, 3.5, 64)]:
    place(0.5 + b0 * B, xiao(m, d * B + 0.1), 0.17, 0.25, 0.55)
place(T0 - 1.2, hp(rng.standard_normal(int(1.2 * SR)), 2000) * np.linspace(0, 1, int(1.2 * SR)) ** 3 * 0.25, 1, 0, 0.3)

M1 = [(0, 1.5, 76), (1.5, .5, 74), (2, 2, 71), (4, 1, 69), (5, 1, 71), (6, 2, 67), (8, 1.5, 67), (9.5, .5, 69), (10, 2, 71), (12, 1, 74), (13, 1, 71), (14, 2, 69)]
M2 = [(0, 2, 79), (2, 1, 76), (3, 1, 74), (4, 2, 76), (6, 2, 71), (8, 1, 74), (9, 1, 76), (10, 2, 74), (12, 3, 69), (15, 1, 71)]
RIFF = [0, 0, 7, 0, 10, 0, 7, 12]                 # semitone offsets, eighths

def bar_section(b):
    t = bt(b)
    if b < 3: return 'A'
    if t >= S['end'][0] - 0.3: return 'C'
    if t >= S['uv'][0] - 0.4: return 'BUILD'
    return 'MAIN'

NBARS = int((DUR - T0) / BAR) + 1
for b in range(NBARS):
    t = bt(b)
    if t > DUR - 1.4: break
    sec = bar_section(b); ch = PROG[b % 4] if sec != 'A' else ['Em', 'Em', 'C'][b]; root = CH[ch]
    # drums
    if sec == 'A':
        for e in (0, 3): place(bt(b, e / 2), K, 0.9, 0, 0.05)
        place(bt(b, 2), SN, 0.6, 0, 0.25)
        for e in range(8): place(bt(b, e / 2), HC, 0.3 if e % 2 else 0.38, 0.3, 0.05)
        if b == 0: place(t, CR, 0.5, -0.2, 0.3)
    elif sec in ('MAIN', 'C'):
        for e in (0, 3, 4): place(bt(b, e / 2), K, 0.9, 0, 0.05)
        if sec == 'C': place(bt(b, 3.5), K, 0.7, 0, 0.05)
        for e in (2, 6): place(bt(b, e / 2), SN, 0.62, 0, 0.25)
        for e in range(8): place(bt(b, e / 2), HO if (sec == 'C' and e % 2 == 0) else HC, 0.32 if e % 2 else 0.4, 0.3, 0.05)
        if b % 4 == 0 or sec == 'C' and b % 2 == 0: place(t, CR, 0.5, -0.2, 0.3)
    else:  # BUILD: driving quarters, snare roll accelerating
        for q in range(4): place(bt(b, q), K, 0.85, 0, 0.05)
        sub = 2 if (b - int((S['uv'][0] - T0) / BAR)) < 1 else 4
        for k in range(4 * sub): place(bt(b, k / sub), SN, 0.25 + 0.4 * k / (4 * sub), 0, 0.2)
    # bass
    for e in range(8):
        m = root + (12 if e in (3, 7) and sec != 'A' else 0)
        place(bt(b, e / 2), bass(m, B / 2 * (2 if sec == 'A' else 1) * 0.95), 0.42, 0, 0.0)
    # lute rock riff (overdriven, palm-muted eighths) + power chord stabs
    lr = root + 12
    for e, off in enumerate(RIFF):
        n = lute(mtof(lr + off), B * 0.9, 0.75, 0.990)
        place(bt(b, e / 2) + 0.004 * (e % 2), drive(n * 0.9, 2.5), 0.17, -0.4, 0.15)
    if True:
        for j, iv in enumerate([0, 7, 12]):
            place(t + j * 0.012, drive(lute(mtof(lr + iv), BAR * 0.95, 0.6, 0.997), 3.0), 0.12, -0.25, 0.3)

# xiao melody in MAIN (alternating groups) and climax
for b in range(3, NBARS, 4):
    sec = bar_section(b); g = (b - 3) // 4
    if sec == 'MAIN' and g % 2 == 0:
        for (b0, d, m) in (M1 if g % 4 == 0 else M2): place(bt(b, b0), xiao(m, d * B + 0.05), 0.24, 0.25, 0.45)
# build: xiao long rising notes
ub = int((S['uv'][0] - T0) / BAR) + 1
for i, m in enumerate([71, 74, 76, 79]):
    place(bt(ub, i * 2), xiao(m, 2 * B + 0.1), 0.24, 0.25, 0.45)
# climax: xiao M2 + lute tremolo (pipa-style) doubling
cb = int(np.ceil((S['end'][0] - 0.3 - T0) / BAR))
for (b0, d, m) in M2:
    tt = bt(cb, b0)
    if tt + d * B > DUR - 1.6: continue
    place(tt, xiao(m + 0 if m < 80 else m, d * B + 0.05), 0.3, 0.25, 0.5)
    for k in range(int(d * 4)):
        place(tt + k * B / 4, lute(mtof(m - 12), B / 4 * 1.1, 0.8, 0.993), 0.09, -0.35, 0.3)
# final hit
tf = DUR - 1.55
place(tf, K, 1.0, 0, 0.1); place(tf, CR, 0.7, 0, 0.5)
for j, iv in enumerate([0, 7, 12, 19]):
    place(tf + j * 0.015, drive(lute(mtof(40 + 12 + iv), 1.6, 0.6, 0.998), 2.5), 0.16, -0.2, 0.6)
place(tf, xiao(76, 1.5), 0.28, 0.25, 0.6)

# ---------- reverb ----------
irn = int(2.4 * SR); ti = np.arange(irn) / SR
ir = lp(rng.standard_normal(irn), 6000) * np.exp(-ti * 2.6)
irL, irR = ir, np.roll(lp(rng.standard_normal(irn), 6000) * np.exp(-ti * 2.6), 0)
wetL = fftconvolve(RV, irL)[:N] * 0.06; wetR = fftconvolve(RV, irR)[:N] * 0.06
mL = L + wetL; mR = R + wetR

# ---------- SFX ----------
def whoosh(t, g=1.0):
    n = int(0.9 * SR); tt = np.arange(n) / SR
    env = np.exp(-((tt - 0.6) / 0.22) ** 2)
    x = bp(rng.standard_normal(n), 300, 4000) * env * 0.5
    boom = np.sin(2 * np.pi * np.cumsum(40 + 50 * np.exp(-np.clip(tt - 0.6, 0, None) * 20)) / SR) * np.exp(-np.clip(tt - 0.6, 0, None) * 5) * (tt > 0.6) * 0.6
    put(SFX, t - 0.6, (x + boom) * g)
def tink(t, g=1.0):
    n = int(0.8 * SR); tt = np.arange(n) / SR
    x = sum(np.sin(2 * np.pi * f * tt) * np.exp(-tt * d) * a for f, d, a in [(2350, 6, .3), (3710, 9, .18), (5120, 14, .1)])
    th = np.sin(2 * np.pi * 62 * tt) * np.exp(-tt * 14) * 0.6
    put(SFX, t, (x + th) * g)
for sc in ['title', 's1', 'uv', 'end']: whoosh(S[sc][0] - 0.2, 0.8)
whoosh(S['end'][0] - 0.2 + 0.56 * S['end'][1], 0.7)
for sc in ['s23', 's4', 's5', 's6', 's7', 's8']: whoosh(S[sc][0] - 0.2, 0.3)
for v in [0.30, 0.46, 0.65, 0.86]: tink(S['s23'][0] + v * S['s23'][1], 0.6)
for k in range(50):  # tower layers tick
    v = (0.03 + k * 0.016 + 0.05) * 0.56
    if k % 2 == 0: tink(S['end'][0] + v * S['end'][1], 0.12)
tt = np.arange(N) / SR
pv = np.array([P(x, 's5') for x in tt[::441]]); uvenv = np.interp(tt, tt[::441], np.clip((pv - 0.22) / 0.1, 0, 1) * np.clip((1 - pv) / 0.12, 0, 1))
SFX += (np.sin(2 * np.pi * 120 * tt) * 0.5 + np.sin(2 * np.pi * 240 * tt) * 0.25 + bp(rng.standard_normal(N), 2000, 6000) * 0.15) * uvenv * 0.18
def bellv(v): return np.sin(np.pi * np.clip(v, 0, 1))
p7 = np.array([P(x, 's7') for x in tt[::441]]); p8 = np.array([P(x, 's8') for x in tt[::441]])
plenv = np.interp(tt, tt[::441], np.maximum(bellv((p7 - 0.02) / 0.53), bellv(p8 / 0.75)))
crack = (rng.random(N) < 0.0015) * rng.standard_normal(N)
SFX += (bp(rng.standard_normal(N), 800, 7000) * 0.12 + hp(crack, 1500) * 0.8) * plenv * 0.3
p4 = np.array([P(x, 's4') for x in tt[::441]]); p6 = np.array([P(x, 's6') for x in tt[::441]])
heatenv = np.interp(tt, tt[::441], np.maximum(bellv((p4 - 0.58) / 0.42), bellv((p6 - 0.58) / 0.42)))
SFX += lp(rng.standard_normal(N), 500) * heatenv * 0.15

# ---------- mix with voice + ducking ----------
v, vsr = sf.read(D + '/voice.wav')
v = resample_poly(v, 147, 80)[:N]; v = np.pad(v, (0, N - len(v)))
hop = 441; frames = len(v) // hop
rms = np.sqrt(np.array([np.mean(v[i * hop:(i + 1) * hop] ** 2) for i in range(frames)]) + 1e-12)
act = np.clip(rms / 0.03, 0, 1)
g = np.zeros(frames); cur = 0
for i in range(frames):
    tgt = act[i]; c = 0.5 if tgt > cur else 0.025
    cur += (tgt - cur) * c; g[i] = cur
duck = 1 - 0.55 * np.interp(np.arange(N), np.arange(frames) * hop, g)
vr = np.sqrt(np.mean(v[np.abs(v) > 0.01] ** 2))
mr = np.sqrt(np.mean(((mL + mR) / 2) ** 2) + 1e-12)
mg = 0.55 * vr / mr
outL = v + (mL * mg + SFX * 0.5 * mg * 1.2) * duck
outR = v + (mR * mg + SFX * 0.5 * mg * 1.2) * duck
out = np.stack([outL, outR], 1)[:int(DUR * SR)]
fo = int(0.5 * SR); out[-fo:] *= np.linspace(1, 0, fo)[:, None]
pk = np.max(np.abs(out)); out = out / pk * 0.89
sf.write(D + '/mix.wav', out.astype(np.float32), SR)
m = np.stack([mL * mg, mR * mg], 1)[:int(DUR * SR)]; sf.write(D + '/music_only.wav', (m / np.max(np.abs(m)) * 0.89).astype(np.float32), SR)
print('ok', DUR, 'music/voice rms ratio', mg)
