"""python finish.py DIRECTORY FIRST_IMAGE OUTPUT.mp4 [score.wav]
Use the reported videoCoverMilliseconds in Metricool. FIRST_IMAGE is retained
for compatibility; frames come exclusively from the moving film."""
from pathlib import Path
import subprocess as sp,numpy as np,json,sys,tempfile
from PIL import Image,ImageDraw,ImageFont
from scipy.signal import butter,sosfiltfilt

folder,still,out=map(Path,sys.argv[1:4])
tmp=tempfile.TemporaryDirectory()
root=Path(tmp.name)
q=json.loads(next(folder.glob('*qa.json')).read_text())
n=q['quality']['frames']
src=next(folder.glob('*.mp4'))
m=q["manifest"]
tl=q["timeline"]
if out.exists():
    raise FileExistsError(out)
if tl[0]['focus']!=tl[-1]['focus'] or q['shots'][0]['id']!=q['shots'][-1]['id']:
    raise ValueError("Use the same framing and source for the opening and closing")
if [t['direction']['camera'] for t in (tl[0],tl[-1])]!=['push','pull']:
    raise ValueError("Use push at opening and pull at closing")
if any(t['direction']['atmosphere']!='none' for t in (tl[0],tl[-1])):
    raise ValueError("No animated atmosphere at the seam")
# Keep the hook and last seven seconds completely clear.
start=min(round(.81*n),n-300)
if start < 180:
    raise ValueError('Video too short')
eligible=[t for t in tl[1:6] if t['start']>=72 and t['frames']>=44 and t["start"]+44<start]
if not eligible:
    raise ValueError('Allow a 1.5 s title shot after the opening')
shot=eligible[0]
title_start=shot['start']+min(8,(shot['frames']-44)//2)
cover_ms=round((title_start+22)*1000/30)
assert src.resolve()!=out.resolve() and q['quality']['fps']==30
def audio(path,ch):
    return np.frombuffer(sp.check_output(['ffmpeg','-loglevel','error','-i',path,'-f','f32le','-ar','48000','-ac',str(ch),'-']),'<f4').reshape(-1,ch)[:n*1600].copy()
a=audio(src,2)
if len(sys.argv)>4:
    b=audio(sys.argv[4],1).astype(float)
    gain=np.dot(a.mean(axis=1),b[:,0])/np.dot(b[:,0],b[:,0])
    if gain>0:
        a-=((1-10**(-3.2/20))*gain*b)
a[-480:]*=np.linspace(1,0,480)[:,None]
l=48000
t=np.arange(-l,l)/l
x=sosfiltfilt(butter(2,[80,460],fs=l,btype='bandpass',output='sos'),np.random.default_rng(312).normal(size=len(t)))
x=x/x.std()*.007*np.exp(-((t-.04)/.28)**2)
a[-l:]+=x[:l,None]
a[:l]+=x[l:,None]

t=np.arange(3600)/48000
click=.037*np.sin(2*np.pi*880*t)*np.exp(-85*t)
idx=(start+47)*1600
a[idx:idx+len(t)]+=click[:,None]
a.astype('<f4').tofile(root/'mix.raw')
def font(size):
    return ImageFont.truetype('DejaVuSans-Bold.ttf',size)
for j in range(90):
    im=Image.new('RGBA',(840,232))
    dr=ImageDraw.Draw(im)
    v=min(1,j/9,(89-j)/9)
    h=int(88-28*(1-v)**3)
    dr.rounded_rectangle((24,h-64,792,h+64),35,fill=(10,15,23,232),outline=(255,255,255,85),width=2)
    dr.rounded_rectangle((50,h-32,57,h+32),3,fill='#ffdc29')
    for dy,txt in [(-20,'Pour d’autres'),(20,'histoires vraies')]:
        dr.text((80,h+dy),txt,font=font(33),anchor='lm',fill='white')
    r=max(0,1-abs(j-47)/4)
    w=153-int(12*r)
    dr.rounded_rectangle((610-w,h-43+int(5*r),610+w,h+43-int(5*r)),44,fill='#ffdb26' if j<48 else 'white')
    dr.text((610,h),'S’abonner' if j<48 else 'Abonné ✓',font=font(38-int(3*r)),anchor='mm',fill='#131820')
    if 25<j<69:
        k=min(1,(j-25)/20,(69-j)/15)
        u,y=680+119*(1-k)**2,h+14+125*(1-k)**2
        if 47<=j<59:
            z=9+(j-47)*4
            dr.ellipse((u-z,y-z,u+z,y+z),outline='#ffdd38',width=3)
        dr.polygon([(u+dx,y+dy) for dx,dy in [(0,0),(4,53),(17,40),(31,65),(44,58),(30,34),(50,31)]],fill='white',outline='black',width=3)
    im.putalpha(im.getchannel('A').point(lambda a:int(a*v)))
    im.save(root/f'cta{j:03}.png')
# Type only, animated over continuous footage. Never insert a still cover.
title=Image.new("RGBA",(940,370))
draw=ImageDraw.Draw(title)
def heading(value, y, limit, impact=False):
    for size in range(limit,31,-2):
        face=ImageFont.truetype("DejaVuSansCondensed-BoldOblique.ttf",size)
        if face.getlength(value)<805:
            break
    if face.getlength(value)>810:
        raise ValueError("Shorten the cover text")
    if impact:
        x=face.getlength(value)/2+34
        draw.polygon([(470-x+15,y-68),(470+x,y-68),(470+x-15,y+68),(470-x,y+68)],fill='#ffdc21')
    draw.text((470,y-4),value,font=face,anchor="mm",fill="#10151b" if impact else "white",
              stroke_width=0 if impact else 5,stroke_fill="#10151b")
heading(" ".join(filter(None,[m["cover_title"],m.get("cover_bridge")])),86,88)
heading(m["cover_impact"],225,106,True)
title.save(root/"heading.png")
d=n/30
f=f"""[0:v]setsar=1[orig];
[1:v]format=rgba,trim=end_frame=44,fade=in:s=0:n=8:alpha=1,fade=out:s=34:n=9:alpha=1,setpts=PTS-STARTPTS+{title_start}/30/TB[caption];
[orig][caption]overlay=55:'575+28*pow(max(0,1-(t-{title_start}/30)*4),2)':eof_action=pass[clean];
[3:v]setpts=PTS-STARTPTS+{start}/30/TB[cta];
[clean][cta]overlay=92:330:eof_action=pass,format=yuv420p[v]"""
sp.run(['ffmpeg','-n','-loglevel','error','-i',src,'-loop','1','-framerate','30','-i',root/'heading.png',
        '-f','f32le','-ar','48000','-ac','2','-i',root/'mix.raw','-framerate','30','-i',root/'cta%03d.png',
        '-filter_complex',f,'-map','[v]','-map','2:a','-t',str(d),'-c:v','libx264','-preset','fast',
        '-crf','15','-c:a','aac','-b:a','192k','-movflags','+faststart',out],check=True)
receipt=dict(videoCoverMilliseconds=cover_ms,ctaStartSeconds=round(start/30,2),
             ctaEndSeconds=round((start+90)/30,2),duration=d)
out.with_suffix('.timing.json').write_text(json.dumps(receipt,indent=2))
print(json.dumps(receipt))
