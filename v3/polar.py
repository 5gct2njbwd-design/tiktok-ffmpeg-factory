"""Original score for episode 013, rendered at the narration sample rate."""
import numpy as np
from narration import RATE, STEP, write_wave


def polar(timeline, path):
    n = sum(s["frames"] for s in timeline) * STEP
    sec = n / RATE
    beat = sec / (4 * round(sec / 2.64))
    bed = np.zeros(n)
    rng = np.random.default_rng(1306)
    tau = 2 * np.pi

    def add(at, length, note, level, kind):
        t = np.arange(round(length * RATE)) / RATE
        hz = 440 * 2 ** ((note - 69) / 12)
        p = tau * hz * t
        if kind == "brush":
            sig = np.convolve(rng.normal(size=len(t)), np.ones(8)/8, "same")
            sig *= np.exp(-48*t)
        elif kind == "kick":
            sig = np.sin(tau*(54*t + 1.5*(1-np.exp(-42*t))))*np.exp(-13*t)
        elif kind == "felt":
            sig = (np.sin(p) + .32*np.sin(p*2.004) + .15*np.sin(p*3.01))*np.exp(-3.2*t)
        elif kind == "bass":
            sig = (np.sin(p)+.46*np.sin(2*p)+.19*np.sin(3*p))*np.exp(-4.3*t)
        else:
            sig = (np.sin(p)+np.sin(p*1.003))*.5*np.sin(np.pi*t/length)**2
        sig *= np.minimum(1,t/.009)*np.clip((length-t)/.04,0,1)
        idx = (round(at*RATE)+np.arange(len(t)))%n
        bed[idx] += level*sig

    for bar in range(round(sec/(4*beat))):
        root, third, top = [(38,53,64),(34,50,57),(31,46,57),(33,49,58)][bar%4]
        def cue(pos, *args):
            add((bar*4+pos)*beat,*args)
        for pos, pitch, amp in [(0,root,.39),(1.5,root+12,.18),(2.75,root+7,.22)]:
            cue(pos,.85,pitch,amp,"bass")
        cue(0,.35,0,.24,"kick")
        cue(2,.35,0,.13,"kick")
        for pos in [.5,1,1.52,2.5,3,3.54]:
            cue(pos,.14,0,.21 if pos in (1,3) else .09,"brush")
        for pitch in [third,top-5]:
            cue(-.5,beat*5,pitch,.082,"pad")
        for pos,pitch in [(0.5,top),(2,top-2),(3.5,third)]:
            if bar%2 and pos==2:
                continue
            cue(pos,1.6,pitch,.105,"felt")
            cue(pos+.75,1.3,pitch,.027,"felt")
    t=np.arange(n)/RATE
    hit=timeline[7]["start"]*STEP/RATE
    bed *= 1-.97*np.clip((t-hit+.8)/.34,0,1)*np.clip((hit+.63-t)/.44,0,1)
    write_wave(path, (bed*.35/np.max(np.abs(bed))).astype(np.float32))
