"""Felt keys and bowed harmonics for the Iceland episode."""
import numpy as np
from narration import RATE, STEP, write_wave


def nordic(timeline, path):
    n=sum(s["frames"] for s in timeline)*STEP
    bar=n/RATE/12
    bed=np.zeros(n)
    def play(at,key,length,level,pad=False):
        t=np.arange(int(length*RATE))/RATE
        p=2*np.pi*440*2**((key-69)/12)*t
        if pad:
            sound=(np.sin(p)+.7*np.sin(p*1.004)+.27*np.sin(2*p))*np.sin(np.pi*t/length)**2
        else:
            sound=(np.sin(p)+.36*np.sin(2.003*p)+.14*np.sin(3.008*p))*np.exp(-1.9*t)*np.minimum(1,t/.014)*np.minimum(1,(length-t)/.12)
        bed[(int(at*RATE)+np.arange(len(t)))%n]+=level*sound
    for i in range(12):
        root,mid,high=[(40,55,66),(36,52,62),(43,59,69),(38,54,64)][i%4]
        if i>=9:
            high+=2
        for key in [root,root+7,mid]:
            play((i-.45)*bar,key,bar*1.8,.085,True)
        for offset,key in [(0,mid),(.375,high),(.625,high-2),(.875,mid+7)]:
            if i%2 and offset>.4:
                continue
            play((i+offset)*bar,key,2.4,.19 if offset==0 else .115)
            play((i+offset+.19)*bar,key,2,.032)
        if i in (0,4,9,11):
            play(i*bar,high+12,3,.055)
    reveal=timeline[11]["start"]*STEP/RATE
    t=np.arange(n)/RATE
    bed*=1-.88*np.exp(-((t-reveal+.1)/.46)**2)
    write_wave(path,bed*.4/np.max(np.abs(bed)))
