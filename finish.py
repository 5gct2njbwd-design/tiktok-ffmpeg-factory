"""python finish.py DIRECTORY FIRST_IMAGE OUTPUT.mp4 [score.wav]
Directory contains a single film, cover.jpg and qa.json extracted from the film artifact.
Use 440 ms cover. Never overwrite the source."""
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
cover=next(folder.glob('*cover.jpg'))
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
start=q['timeline'][4]['start']+4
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
d=n/30
f=f"""[0:v]setsar=1[orig];
[1:v]scale=2160:3840,zoompan=z='1.008+0.0014*on':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d=26:s=1080x1920:fps=30,setsar=1,format=yuva420p,fade=in:s=0:n=9:alpha=1,fade=out:s=16:n=9:alpha=1,split=2[a][b];
[a]trim=end_frame=13,setpts=PTS-STARTPTS+{n-13}/30/TB[tail];
[b]trim=start_frame=13,setpts=PTS-STARTPTS[head];
[orig][head]overlay=eof_action=pass[one];
[one][tail]overlay=eof_action=pass[two];
[2:v]scale=1080:1920,setsar=1,format=yuva420p,fade=in:s=2:n=8:alpha=1,fade=out:s=17:n=5:alpha=1[cover];
[two][cover]overlay=shortest=1[clean];[4:v]setpts=PTS-STARTPTS+{start}/30/TB[cta];[clean][cta]overlay=92:330:eof_action=pass,format=yuv420p[v]"""
sp.run(['ffmpeg','-y','-loglevel','error','-i',src,'-i',still,'-loop','1','-framerate','30','-i',cover,'-f','f32le','-ar','48000','-ac','2','-i',root/'mix.raw','-framerate','30','-i',root/'cta%03d.png','-filter_complex',f,'-map','[v]','-map','3:a','-t',str(d),'-c:v','libx264','-preset','veryfast','-crf','17','-c:a','aac','-b:a','192k','-movflags','+faststart',out],check=True)
