import numpy as np
from narration import RATE, STEP, write_wave

def frost(timeline,path):
    n=sum(s["frames"] for s in timeline)*STEP
    t=np.arange(n)/RATE
    a=np.zeros(n)
    beat=t*72/(n/RATE)
    for i,k in enumerate([50,57,65,64,60,55,62,69,67,65,53,60,64,69,72,48,55,62]):
        u=(beat-i)%18
        f=440*2**((k-69)/12)
        p=2*np.pi*f*u*n/(72*RATE)
        a+=(np.sin(p)+.23*np.sin(2.003*p)+.09*np.sin(3.96*p))*np.exp(-1.6*u)*np.minimum(1,u*19)
        if i in (0,5,10,15):
            a+=.7*np.sin(.5*p)*np.sin(np.pi*np.minimum(1,u/6))**2
    a*=np.minimum(1,np.minimum(t,t[-1]-t)*6)
    write_wave(path,(a*.7/np.max(abs(a))).astype(np.float32))
