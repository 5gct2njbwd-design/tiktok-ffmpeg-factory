import numpy as np
from narration import RATE, STEP, write_wave


def hudson(timeline, path):
    n = sum(s["frames"] for s in timeline) * STEP
    t = np.arange(n) / RATE
    phase = 2*np.pi*t
    beat = t*80/(n/RATE)
    a = np.zeros(n)
    for i, chord in enumerate([(38,57,65,76),(34,53,62,69),(41,60,67,72),(36,55,64,74)]):
        pos = (beat-i*5)%20
        env = np.sin(np.minimum(pos/6,1)*np.pi)**2
        for j, k in enumerate(chord):
            f = 440*2**((k-69)/12)
            a += env*(np.sin(phase*f)+.46*np.sin(phase*f*1.003))/(j+1)
        p = pos%1
        a += (pos<5)*.49*np.sin(phase*440*2**((chord[1]-69)/12))*np.exp(-5*p)*np.minimum(1,p*22)
        a += .25*np.exp(-pos*1.2)*np.minimum(1,pos*20)*np.sin(phase*f)
    a *= np.clip(np.minimum(t,t[-1]-t)*8,0,1)
    write_wave(path, (.72*a/np.max(np.abs(a))).astype(np.float32))
