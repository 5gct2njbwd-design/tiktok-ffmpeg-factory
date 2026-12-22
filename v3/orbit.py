"""Orbital pulse, episode 015."""
import numpy as np
from narration import RATE, STEP, write_wave

def orbit(timeline, path):
    n=sum(s["frames"] for s in timeline)*STEP
    bar=n/RATE/16
    bed=np.zeros(n)
    def play(at,key,length,level,pad=False):
        t=np.arange(int(length*RATE))/RATE
        p=2*np.pi*440*2**((key-69)/12)*t
        if pad:
            sound=(np.sin(p)+.7*np.sin(p*1.005)+.27*np.sin(2*p))*np.sin(np.pi*t/length)**2
        else:
            sound=np.sin(p+.9*np.exp(-7*t)*np.sin(2*p))*np.exp(-5*t)*np.minimum(1,t/.016)*np.minimum(1,(length-t)/.12)
        bed[(int(at*RATE)+np.arange(len(t)))%n]+=level*sound
    for i in range(16):
        root,mid,high=[(38,53,64),(34,53,60),(41,57,67),(36,55,62)][i%4]
        for key in [root,mid,high]:
            play((i-.55)*bar,key,bar*2,.065,True)
        for j,key in enumerate([root,mid,high,mid+4,root+12,mid,high,mid+7]):
            if i<4 and j%2: continue
            play((i+j/8)*bar,key,1,.19 if j%4==0 else .09)
            play((i+j/8+.1875)*bar,key,1,.023)
    hit=timeline[8]["start"]*STEP/RATE
    t=np.arange(n)/RATE
    bed*=1-.98*np.exp(-((t-hit-.23)/.53)**4)
    write_wave(path,bed*.4/np.max(np.abs(bed)))
