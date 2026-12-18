"""Offline smoke tests: no cloud narration, no API credentials."""
import json
from pathlib import Path
import tempfile
import unittest
import wave
import subprocess

import cv2 as cv
import numpy as np
from cinematic import camera, ambience, prepare_foreground, route, soundtrack
from v3.manifest import Episode, Direction
from v3.renderer import synchronize_continuous
from narration import RATE, STEP, write_wave
from montage import render

class Cinematic(unittest.TestCase):
    def manifest(self, short=False):
        raw = json.loads(Path("episodes/005-harrison-okene-60-heures.json").read_text())
        if short:
            raw.update(format="short", paragraphs=[dict(text="Voici neuf mots pour tester ce plan de cinéma. "*2) for _ in range(6)],
                shots=[dict(start=[i,j],asset=next(iter(raw["assets"])),accent="cinéma") for i in range(6) for j in (0,9)],
                cover_shot=0,music_lift=None)
            raw["editorial"]["beats"]=[2,4,6,9]
        raw["version"]=4
        for shot in raw["shots"]:
            shot["direction"]=dict(camera="push",reason="Approcher le sujet")
        return raw

    def test_manifest_bounds_and_short_sync(self):
        raw=self.manifest(True)
        ep=Episode.model_validate_json(json.dumps(raw))
        audio=np.sin(np.arange(37*RATE)*.1).astype("float32")
        starts=[int(i*len(audio)/108) for i in range(108)]
        with tempfile.TemporaryDirectory() as td:
            edit,tl,stats=synchronize_continuous(ep,audio,starts,Path(td))
        self.assertTrue(edit["cinematic"])
        self.assertEqual(len(tl),12)
        self.assertEqual(stats["format"],"short")
        raw["version"]=3
        with self.assertRaises(ValueError):
            Episode.model_validate_json(json.dumps(raw))
        with self.assertRaises(ValueError):
            Direction(camera="parallax",reason="test")
        with self.assertRaises(ValueError):
            Direction(camera="drift",route=[(.1,.2),(.99,.4)],reason="test")

    def test_camera_and_ambience(self):
        y,x=np.indices((720,480))
        img=np.uint8(np.stack([x%256,y%256,(x+y)%256],axis=2))
        d=Direction(camera="parallax",foreground=[(.3,.3),(.7,.3),(.7,.7),(.3,.7)],reason="Deux plans").model_dump()
        fg=prepare_foreground(img,d)
        a=camera(img,(.5,.5,1),0,d,foreground=fg)
        b=camera(img,(.5,.5,1),1,d,foreground=fg)
        self.assertEqual(a.shape,(1920,1080,3))
        self.assertGreater(cv.absdiff(a,b).mean(),1)
        for atmosphere in ("rain","dust","bubbles","light"):
            f=a.copy()
            ambience(f,{**d,"atmosphere":atmosphere},23,90,8)
            self.assertGreater(cv.absdiff(a,f).mean(),0)
        r=a.copy()
        route(r,{"route":[(.2,.3),(.5,.4),(.7,.5)]},50,90)
        self.assertGreater(cv.absdiff(a,r).mean(),0)

    def test_sound_and_full_resolution_render(self):
        with tempfile.TemporaryDirectory() as td:
            work=Path(td)
            raw=self.manifest()
            ep=Episode.model_validate_json(json.dumps(raw))
            shots=ep.shots[:2]
            paths=[ep.assets[s.asset].path() for s in shots]
            scene=[dict(focus=(.5,.5,1),accent="cinéma",direction=Direction(camera="push",atmosphere="bubbles" if i==0 else "none",sound="water" if i==0 else "silence",reason="Test hors ligne").model_dump()) for i in range(2)]
            tl=[dict(start=i*60,frames=60,words=["Le","cinéma"],offsets=[0,STEP*30]) for i in range(2)]
            soundtrack(tl,work/"music.wav",scenes=scene)
            with wave.open(str(work/"music.wav"),"rb") as wav:
                self.assertEqual(wav.getnframes(),120*STEP)
                pcm=np.frombuffer(wav.readframes(wav.getnframes()),"<i2").astype(float)/32768
                # During the intentionally ducked final shot the score stays
                # quiet, but does not collapse into silence.
                self.assertGreater(np.std(pcm[75*STEP:105*STEP]),.01)
            subprocess.run(["ffmpeg","-v","error","-y","-i",str(work/"music.wav"),"-ar","48000",str(work/"mix.wav")],check=True)
            sources=[(p,dict(kind="illustration",media="image",provider="Reconstitution IA",credit="Test",query="V4")) for p in paths]
            render(dict(scenes=scene,cinematic=True),tl,sources,work)
            info=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-of","json",str(work/"film.mp4")]))
            v,a=info["streams"]
            self.assertEqual((v["width"],v["height"],v["codec_name"],v["nb_frames"]),(1080,1920,"h264","120"))
            self.assertEqual(a["codec_name"],"aac")
            self.assertEqual(tl[0]["direction"]["atmosphere"],"bubbles")

if __name__=="__main__":
    unittest.main()
