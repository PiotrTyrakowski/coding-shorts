"""Original breakbeats and transition sounds. All instruments are synthesized."""

import numpy as np

RATE = 24000
TAU = np.pi * 2


def time(seconds):
    return np.arange(round(seconds * RATE)) / RATE


def hz(note):
    return 440 * 2 ** ((note - 69) / 12)


def envelope(t, attack, release):
    return np.clip(np.minimum(t / attack, (t[-1] - t) / release), 0, 1)


def noise(rng, t, width=1):
    raw = rng.standard_normal(len(t))
    return np.convolve(raw, np.ones(width) / np.sqrt(width), "same")


def kick():
    t = time(.47)
    body = np.sin(TAU * (51*t + 2.4*(1-np.exp(-58*t)) + .33*(1-np.exp(-700*t))))
    return np.tanh(2.1 * body * np.exp(-10*t)) * envelope(t, .0005, .08)


def snare(rng):
    t = time(.34)
    skin = np.sin(TAU * (187*t + .67*(1-np.exp(-117*t))))
    wire = noise(rng,t,4) - .56*noise(rng,t,16)
    clap = noise(rng,t,3)*np.exp(-58*t)
    body = skin * np.exp(-25*t) + .37*clap + .4*wire * np.exp(-15*t) + .18*noise(rng,t)*np.exp(-13*t)
    return np.tanh(body * 1.18) * envelope(t,.0009,.025)


def strings(notes, length, rng):
    t = time(length)
    section = np.zeros_like(t)
    for note in notes:
        for _ in range(3):
            f = hz(note)*rng.uniform(.995,1.005)
            vibrato = np.sin(TAU*t*rng.uniform(4.5,6.1)+rng.uniform(0,TAU))
            phase = TAU*f*(t-.0014*(1-np.exp(-65*t))) + .34*vibrato + rng.uniform(0,TAU)
            for n in range(1,11):
                section += np.sin(phase*n) * n**(-.94) * np.exp(-.08*t*n)
    return np.tanh(.155*section) * envelope(t,.075,.105) * (.9+.1*np.cos(23*t))


def bass(note, length, bend):
    t = time(length)
    a = TAU * hz(note) * (t + .005*(1-np.exp(-91*t)) + bend*t**4 / (4*length**3))
    tone = np.sin(a) + .52*np.sin(2*a) + .21*np.sin(3*a) + .11*np.sin(5.01*a)
    return np.tanh(1.28*tone + .42*np.sin(a*4.02)*np.exp(-t*13)) * envelope(t,.013,.047) * np.exp(-1.7*t)


def stab(notes, length, bright):
    t = time(length)
    signal = np.zeros_like(t)
    for i, note in enumerate(notes):
        phase = TAU * hz(note) * (t - .0017*(1-np.exp(-50*t)))
        for j in range(1, 8):
            color = np.exp(-t*j*(.7 if bright else 2.5)) / j
            signal += color * (np.sin(j*phase*.997+i) + np.sin(j*phase*1.004+i))
    return np.tanh(signal*.19) * envelope(t, .023, .079) * np.exp(-1.9*t)


def accent(kind, rng):
    if kind == "impact":
        t = time(.57)
        pitch = TAU * (46*t + 4*(1-np.exp(-24*t)))
        hit = np.sin(pitch) + .42*np.sin(2*pitch)
        return (.65*np.tanh(hit*2)*np.exp(-6*t) + .38*noise(rng,t,6)*np.exp(-56*t))*envelope(t,.001,.04)
    if kind == "rise":
        t = time(.35)
        air = noise(rng,t,8) + .4*noise(rng,t,2)
        return (.36*air + .46*np.sin(TAU*(110*t+295*t*t))) * (t/.35)**2 * envelope(t,.02,.025)
    raise ValueError(f"Unknown sound {kind}")


def launch(size, cuts=(), loop=False, pulse=False):
    rng = np.random.default_rng(413)
    out = np.zeros(size)
    drum, backbeat = kick(), snare(rng)
    chords = ((30, (57,61,64,68)), (33, (56,59,61,64)), (26, (54,57,61,64)), (28, (56,59,62,66)))

    def put(at, wave, gain):
        start = round(at * RATE)
        if loop and start+len(wave) > size:
            np.add.at(out, np.arange(start, start+len(wave)) % size, gain*wave)
        elif 0 <= start < size:
            part = out[start:start+len(wave)]
            part += gain*wave[:len(part)]

    duration = size / RATE
    step = .5 if pulse else .6
    count = max(1, round(duration / (4*step))) if loop else int(np.ceil(duration / (4*step)))
    if loop:
        step = duration / (4*count)

    for bar in range(count):
        start = bar * 4 * step
        root, chord = chords[bar % len(chords)]
        if pulse:
            root += 2
            chord = tuple(n+2 for n in chord)
        rhythm = (0, 1.5, 2.5) if bar % 2 == 0 else (0, 2, 2.75)
        for j, pos in enumerate(rhythm):
            put(start+pos*step, drum, 1.1 if j == 0 else .78)
            pitch = root + (7 if j == 2 and bar % 2 == 0 else 0)
            put(start+pos*step+.037, bass(pitch,step*(1.34 if j == 0 else .72), -.035), .61)
        pad = strings([chord[0]+12, chord[1]+12, chord[3]], step*4.48, rng)
        put(start, pad, .32 if bar % 2 else .24)
        for pos in (1, 3):
            put(start+pos*step+.009, backbeat, .67)
        for pos in (.52, 1.53, 2.53, 3.53):
            t = time(.19)
            air = np.diff(noise(rng,t),prepend=0) * np.exp(-t*29)
            put(start+step*pos, air, .054)
        for pos in (0,2.03):
            hit = stab(chord,step*1.9,bar%2)
            put(start+step*pos,hit,.46)
            put(start+step*(pos+.73),hit,.084)
        motif = (chord[2]+12, chord[1]+12, chord[0]+12)
        for pos, pitch in zip((.51, 1.76, 2.54) if pulse else (.52, 2.52), motif):
            t = time(.82)
            phase = TAU*hz(pitch)*t
            key = np.sin(phase)+.25*np.sin(phase*2.003)*np.exp(-9*t)
            key *= envelope(t,.013,.21)*np.exp(-4.3*t)
            put(start+pos*step,key,.24 if pulse else .18)
            put(start+(pos+.75)*step,key,.056)
    for cut in cuts:
        put(cut, accent("impact",rng), .25)
    if not loop:
        put(duration-.48, stab((56,63,66,71) if pulse else (54,61,64,69), .47, True), .61)
    return np.tanh(out*.89)
