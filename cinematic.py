"""V4 locally generated, shot-specific motion and score. No paid services."""
import math
import cv2 as cv
import numpy as np
from common import W, H, FPS


def camera(img, point, progress, direction, *, foreground=None):
    """Eased camera; preserve subject framing. True two-plane motion only with editor contour."""
    h, w = img.shape[:2]
    x, y, z = point
    kind = direction["camera"]
    s = direction["strength"]
    p = progress * progress * (3 - 2 * progress)
    base = max(W / w, H / h)
    z = min(z, max(1.0, 1.35 / base))
    if direction.get("route"):
        p, z, s = 0, 1, 0
    delta = (0.04 + 0.17 * s)
    zoom = {"push": p, "pull": 1-p, "parallax": p}.get(kind, 0.55)
    scale = base * z * (1 + delta * zoom)
    # Camera moves within available overscan, never exposes black edges.
    dx = (p-.5) * W * delta * {"pan_left": -1, "pan_right": 1, "drift": .32}.get(kind, 0)
    dy = (p-.5) * H * delta * (-.55 if kind == "rise" else 0)
    left = np.clip(x*w*scale-W/2+dx, 0, w*scale-W)
    top = np.clip(y*h*scale-H/2+dy, 0, h*scale-H)
    mat = np.float32([[scale,0,-left],[0,scale,-top]])
    def warp(source, m):
        return cv.warpAffine(source,m,(W,H),flags=cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)
    if foreground is None:
        return warp(img,mat)
    bg, alpha = foreground
    frame = warp(bg, mat)
    near = mat.copy()
    near[0,2] += (p-.5)*W*.018*s
    near[1,2] += (p-.5)*H*.012*s
    front = warp(img, near)
    weight = warp(alpha, near).astype(np.float32)/255
    return np.uint8(frame*(1-weight[:,:,None])+front*weight[:,:,None])


def prepare_foreground(img, direction):
    points = direction.get("foreground")
    if not points:
        return None
    h,w = img.shape[:2]
    poly = np.array([(round(x*(w-1)),round(y*(h-1))) for x,y in points], np.int32)
    mask = np.zeros((h,w),np.uint8)
    cv.fillPoly(mask,[poly],255)
    ratio = np.count_nonzero(mask)/mask.size
    if not .015 <= ratio <= .70:
        raise ValueError("Contour de parallaxe trop petit ou trop grand")
    # Only the narrow exposed edge is filled; the foreground remains the original.
    expanded = cv.dilate(mask, np.ones((13,13),np.uint8))
    # Inpaint at bounded resolution; the reconstructed area stays behind the subject.
    size = (max(1,w//3),max(1,h//3))
    small = cv.inpaint(cv.resize(img,size),cv.resize(expanded,size,interpolation=cv.INTER_NEAREST),5,cv.INPAINT_TELEA)
    filled = cv.resize(small,(w,h))
    background = np.where(expanded[:,:,None]>0,filled,img)
    return background, cv.GaussianBlur(mask,(7,7),0)


def ambience(frame, direction, j, n, seed):
    kind = direction["atmosphere"]
    strength = direction["strength"]
    if kind == "none":
        return
    if kind == "light":
        # Slow, smooth light change, no flashing.
        factor = 1 + .10*strength*math.sin(math.pi*j/max(1,n-1))
        cv.convertScaleAbs(frame,dst=frame,alpha=factor)
        return
    rng = np.random.default_rng(seed+171)
    count = {"rain":90,"dust":48,"bubbles":24}[kind]
    points = rng.uniform(0,1,(count,4))
    overlay = frame.copy()
    for x,y,a,b in points:
        dx = (-.003*j if kind == "rain" else .0007*j*(a-.5))
        dy = j * ({"rain":.016,"dust":.001,"bubbles":-.003}[kind])*(.6+a)
        u,v = int((x+dx)%1*W),int((y+dy)%1*H)
        if kind == "rain":
            cv.line(overlay,(u,v),(u-10,v+24+int(b*30)),(190,205,216),1,cv.LINE_AA)
        elif kind == "dust":
            cv.circle(overlay,(u,v),1+int(b*3),(180,210,220),-1,cv.LINE_AA)
        else:
            cv.circle(overlay,(u,v),2+int(b*8),(190,218,222),1,cv.LINE_AA)
    cv.addWeighted(overlay, min(.42,strength*.52),frame,1-min(.42,strength*.52),0,dst=frame)


def route(frame, direction, j, n):
    points = direction.get("route", [])
    if not points:
        return
    points = np.array([(int(x*W),int(y*H)) for x,y in points])
    lengths = np.linalg.norm(np.diff(points,axis=0),axis=1)
    target = float(lengths.sum())*min(1,(j+1)/max(1,n*.83))
    for a,b,length in zip(points[:-1],points[1:],lengths):
        if not length:
            continue
        end = a+(b-a)*min(1,target/length)
        cv.line(frame,tuple(a),tuple(end.astype(int)),(45,221,255),5,cv.LINE_AA)
        target -= length
        if target <= 0:
            cv.circle(frame,tuple(end.astype(int)),9,(45,221,255),-1,cv.LINE_AA)
            break


def score_v4(tl, path, *, lift_at=None):
    """Original restrained documentary music: warm chords, plucked motif, soft pulse."""
    from narration import RATE, STEP, write_wave
    n = sum(shot["frames"] for shot in tl) * STEP
    t = np.arange(n) / RATE
    bed = np.zeros(n, dtype=np.float64)
    beat = 60 / 92
    bar = beat * 4
    chords = [(50,57,62,65,69),(46,53,58,62,65),
              (53,60,65,69,72),(48,55,60,64,67)]
    hz = lambda note: 440 * 2 ** ((note-69)/12)
    lift = tl[lift_at]["start"] * STEP / RATE if lift_at is not None else n/RATE
    for b in range(int(np.ceil(t[-1]/bar))+1):
        notes = chords[b % len(chords)]
        start = int(b*bar*RATE)
        stop = min(n, start+int((bar+.55)*RATE))
        if stop <= start:
            continue
        x = np.arange(stop-start)/RATE
        env = np.minimum(x/.36,1)*np.clip((bar+.55-x)/.55,0,1)
        for j,note in enumerate(notes):
            f=hz(note)
            bed[start:stop] += env*(.055 if j<2 else .035)*(
                np.sin(2*np.pi*f*x+.14*np.sin(2*np.pi*.5*x+j))
                + .19*np.sin(4*np.pi*f*x))
        for k in range(8):
            pos = int((b*bar+k*beat/2)*RATE)
            end = min(n,pos+int(1.0*RATE))
            if end<=pos:
                continue
            x = np.arange(end-pos)/RATE
            note = notes[(2,3,4,3,2,4,3,4)[k]]+12
            f = hz(note)
            env = np.minimum(x/.013,1)*np.exp(-5.4*x)*np.clip((1-x)/.1,0,1)
            amp = .055 if k%2==0 else .034
            bed[pos:end] += amp*env*(np.sin(2*np.pi*f*x)+.27*np.sin(4*np.pi*f*x)*np.exp(-6*x))
            if k%2==0:
                drum = np.minimum(x/.012,1)*np.exp(-12*x)
                bed[pos:end] += .035*drum*np.sin(2*np.pi*(79*x+2*(1-np.exp(-16*x))))
    # A gentle musical rise at the narrative reversal; no abrupt sound effects.
    bed *= 1+.17*np.clip((t-lift)/1.8,0,1)
    bed *= np.minimum(1,.35+t/.35)*np.clip((t[-1]-t)/.65,0,1)
    write_wave(path,bed)


def soundtrack(tl, path, *, scenes, lift_at=None):
    """Original ambient cues, linked to real shot positions. No synthetic speech."""
    from narration import RATE, STEP, write_wave
    import wave
    score_v4(tl,path,lift_at=lift_at)
    with wave.open(str(path),"rb") as wav:
        bed=np.frombuffer(wav.readframes(wav.getnframes()),"<i2").astype(np.float32)/32768
    for i,(shot,scene) in enumerate(zip(tl,scenes,strict=True)):
        kind=scene["direction"]["sound"]
        if kind=="none":
            continue
        start=shot["start"]*STEP
        end=min(len(bed),start+shot["frames"]*STEP)
        size=end-start
        t=np.arange(size)/RATE
        edge=np.minimum(1,t/.18)*np.clip((size/RATE-t)/.22,0,1)
        if kind=="silence":
            # A dramatic pause ducks the score, not the room itself. Keep a
            # quiet original room tone so narration gaps never become dead air.
            bed[start:end]*=1-.60*edge
            rng=np.random.default_rng(i+402)
            room=np.convolve(rng.normal(size=size),np.ones(20)/20,"same")
            room*=.045/max(float(room.std()),1e-6)
            bed[start:end]+=room*edge
            continue
        rng=np.random.default_rng(i+402)
        noise=np.convolve(rng.normal(size=size),np.ones(70)/70,"same")
        if kind=="wind":
            signal=.44*noise*(.7+.3*np.sin(t*7))
        elif kind=="water":
            signal=.42*noise*(.55+.45*np.sin(t*11)**2)
        elif kind=="impact":
            signal=.24*np.sin(2*np.pi*52*t)*np.exp(-5*t)
        else:
            signal=.10*np.sin(2*np.pi*(116*t+14*t*t))*np.exp(-1.7*t)
        bed[start:end]+= signal*edge
    write_wave(path,np.clip(bed,-.95,.95))
