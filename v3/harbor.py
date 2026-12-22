import numpy as np
from narration import RATE, STEP, write_wave

def harbor(timeline,path):
    n=sum(s["frames"] for s in timeline)*STEP
    t=np.arange(n)/RATE
    a=np.zeros(n)
    beat=t*90/(n/RATE)
    for i,k in enumerate([38,45,50,53,52,45,38,41,48,50,45,43,36,43,48,51,50,43]):
        u=(beat-i)%18
        f=440*2**((k-69)/12)
        p=2*np.pi*f*u*n/(90*RATE)
        a+=(np.sin(p)+.23*np.sin(2.003*p)+.09*np.sin(3.96*p))*np.exp(-2.7*u)*np.minimum(1,u*19)
        if i in (0,5,10,15):
            a+=.7*np.sin(.5*p)*np.sin(np.pi*np.minimum(1,u/6))**2
    r=beat%2
    a+=.48*np.sin(2*np.pi*(44*t+1.5*(1-np.exp(-19*r))))*np.exp(-7*r)*np.minimum(1,80*r)
    a*=np.minimum(1,np.minimum(t,t[-1]-t)*6)
    write_wave(path,(a*.7/np.max(abs(a))).astype(np.float32))
