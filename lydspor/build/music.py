"""Original vuggevise (egen komposition, syntetiseret): intro, outro og en svag musik-bund i loop."""
import sys, wave, numpy as np
from pathlib import Path
SR = 24000
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(3)
hz = lambda m: 440 * 2 ** ((m - 69) / 12)

def bell(m, dur, vel):
    t = np.arange(int(SR * dur)) / SR; f = hz(m)
    y = (np.sin(2*np.pi*f*t)*np.exp(-t*2.0) + .32*np.sin(2*np.pi*f*2*t)*np.exp(-t*4.2)
         + .1*np.sin(2*np.pi*f*3.01*t)*np.exp(-t*7) + .04*np.sin(2*np.pi*f*4.2*t)*np.exp(-t*11))
    return y * np.minimum(1, t/.004) * vel

def soft(m, dur, vel):  # blød "celeste/harpe" til akkordbrydninger
    t = np.arange(int(SR * dur)) / SR; f = hz(m)
    y = np.sin(2*np.pi*f*t) * np.exp(-t*1.4) + .15*np.sin(2*np.pi*f*2*t)*np.exp(-t*3)
    return y * np.minimum(1, t/.02) * vel

def pad(ms, dur, vel):
    t = np.arange(int(SR * dur)) / SR
    env = np.minimum(1, t/1.5) * np.clip((dur - t)/1.8, 0, 1)
    y = sum(np.sin(2*np.pi*hz(m)*t + .25*np.sin(2*np.pi*.17*t + m)) + .2*np.sin(2*np.pi*hz(m)*1.003*t) for m in ms)
    return y * env * vel / len(ms)

# Akkorder i F-dur, én pr. takt (3/4): grundtone, kvint, ters ...
CH = {'F':[41,48,53,57,60], 'Dm':[38,45,50,53,57], 'Bb':[46,53,58,62,65], 'C':[48,55,60,64,67],
      'Am':[45,52,57,60,64], 'Gm':[43,50,55,58,62], 'C7':[48,55,58,64,67]}
# Melodi: (takt, slag, midi, varighed i slag). Egen melodi.
A = [(0,0,72,1),(0,1,77,1),(0,2,76,1),(1,0,77,2),(1,2,79,1),(2,0,81,1),(2,1,79,1),(2,2,77,1),(3,0,76,3),
     (4,0,74,1),(4,1,77,1),(4,2,81,1),(5,0,79,2),(5,2,77,1),(6,0,76,1),(6,1,74,1),(6,2,76,1),(7,0,77,3)]
B = [(0,0,81,2),(0,2,84,1),(1,0,82,2),(1,2,79,1),(2,0,81,1),(2,1,77,1),(2,2,74,1),(3,0,76,3),
     (4,0,74,1),(4,1,72,1),(4,2,74,1),(5,0,77,2),(5,2,76,1),(6,0,74,1),(6,1,72,1),(6,2,70,1),(7,0,72,3)]
PA = ['F','Dm','Bb','C','Dm','Bb','C7','F']
PB = ['F','Bb','Dm','Am','Bb','Gm','C7','F']

def section(mel, prog, bar0, vel, octave=0):
    notes = [((bar0+b)*3+s, m+octave, d, vel) for b, s, m, d in mel]
    chords = [((bar0+i)*3, CH[c], 3) for i, c in enumerate(prog)]
    return notes, chords

def arps(prog, bar0, vel):
    out = []
    for i, c in enumerate(prog):
        ms = CH[c]
        for s, k in enumerate([0, 2, 3]):
            out.append(((bar0+i)*3+s, ms[k]+12, 2.5, vel))
    return out

def render(notes, arp, chords, beat, length, fade_in=0.0, fade_out=2.0, loop=False):
    n = int(SR*length); y = np.zeros(n + SR*5)
    for st, m, d, v in notes:
        s = int(st*beat*SR); b = bell(m, d*beat + 2.8, v); y[s:s+len(b)] += b
    for st, m, d, v in arp:
        s = int(st*beat*SR); b = soft(m, d, v); y[s:s+len(b)] += b
    for st, ms, d in chords:
        s = int(st*beat*SR); p = pad(ms, d*beat + 1.2, .09); y[s:s+len(p)] += p
    k = int(SR*2.6); ir = rng.standard_normal(k)*np.exp(-np.arange(k)/SR*2.8); ir[0] = 0; ir /= np.abs(ir).sum()/7
    F = 1 << int(np.ceil(np.log2(len(y)+k)))
    y = y + .4*np.fft.irfft(np.fft.rfft(y, F)*np.fft.rfft(ir, F), F)[:len(y)]
    if loop:  # hal'en lægges ind over starten, så loopet er sømløst
        tail = y[n:n+SR*4]; y = y[:n].copy(); y[:len(tail)] += tail
    else:
        y = y[:n]
    if fade_in: f = int(SR*fade_in); y[:f] *= np.linspace(0, 1, f)
    if fade_out: f = int(SR*fade_out); y[-f:] *= np.linspace(1, 0, f)
    return y / np.abs(y).max() * .5

def save(name, y):
    with wave.open(str(OUT/name), 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((y*32767).astype('<i2').tobytes())

beat = .55
# Intro: A-delen (8 takter) + afrundende akkord, ~16-20 sek.
n1, c1 = section(A, PA, 0, .8)
save('intro.wav', render(n1 + [(24, 65, 3, .5), (24, 72, 3, .4)], arps(PA, 0, .18), c1 + [(24, CH['F'], 3)],
                         beat, 27*beat + 2.5, fade_out=2.5))
# Outro: A, B, A i roligt tempo, langsomt udtonende (~40 sek.)
ob = beat*1.15
nA, cA = section(A, PA, 0, .7); nB, cB = section(B, PB, 8, .6); nA2, cA2 = section(A, PA, 16, .5, -12)
save('outro.wav', render(nA+nB+nA2+[(72, 53, 4, .35)], arps(PA, 0, .14)+arps(PB, 8, .12)+arps(PA, 16, .1),
                         cA+cB+cA2+[(72, CH['F'], 4)], ob, 76*ob + 3, fade_out=8))
# Musik-bund: meget blød version (kun brydninger, pad og enkelte toner), sømløst loop
bb = beat*1.25
seq = [(PA, 0), (PB, 8), (PA, 16), (PB, 24)]
arp = sum((arps(p, b0, .2) for p, b0 in seq), [])
ch = sum(([((b0+i)*3, CH[c], 3) for i, c in enumerate(p)] for p, b0 in seq), [])
mel = [(t, m-12, d, .25) for t, m, d, v in section(A, PA, 0, 1)[0][::2]] + \
      [(t, m-12, d, .2) for t, m, d, v in section(B, PB, 8, 1)[0][::3]]
save('bed.wav', render(mel, arp, ch, bb, 32*3*bb, fade_out=0, loop=True))
print('ok')
