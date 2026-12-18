"""One-off cloud voice audition; no production hooks or automatic retries."""
import argparse
import base64
import json
import os
from pathlib import Path
import re
import subprocess
import urllib.error
import urllib.request

TEXT = Path(__file__).with_name("cloud_excerpt.txt")
STYLE = (
    "Narrateur masculin de documentaire historique, français de France, voix chaleureuse, "
    "grave sans être forcée, diction fluide, débit autour de 180 mots par minute. "
    "Tension contenue, accentuation des révélations, brèves pauses naturelles, "
    "émotion sobre sur la mort et le dénouement. Sans voix publicitaire ni chuchotement."
)
CINEMATIC_STYLE = (
    "Narrateur masculin français, proche et chaleureux, comme quelqu’un qui raconte une histoire vraie "
    "à une personne qui lui est chère. Parle dès le premier mot, enchaîne les propositions dans une même "
    "respiration, porte les phrases jusqu’à leur résolution. Débit naturel autour de 178 mots/minute, "
    "stable mais vivant. Fais entendre l’étonnement, le doute, puis l’émotion contenue par la mélodie "
    "et la ponctuation. Une pause brève seulement si elle donne du sens à la révélation. "
    "N'accélère pas artificiellement, ne débite pas une liste, pas d’emphase publicitaire, "
    "pas de chuchotement ni de voix caricaturale. Lis uniquement le texte."
)
GEMINI_MODEL = "gemini-3.8-flash-tts"
ELEVEN_MODELS = ("eleven_v4", "eleven_flash_v2_5")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise urllib.error.HTTPError(req.full_url, code, "Redirection API interdite", headers, fp)


def request(url, headers, payload):
    req = urllib.request.Request(
        url, data=json.dumps(payload, ensure_ascii=False).encode(), headers={
            "Content-Type": "application/json", **headers
        }, method="POST"
    )
    try:
        with urllib.request.build_opener(NoRedirect()).open(req, timeout=180) as resp:
            # Do not log request headers, response body or key.
            data = resp.read(32_000_001)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"API HTTP {e.code}; aucun nouvel essai automatique") from None
    except (urllib.error.URLError, TimeoutError):
        raise RuntimeError("API inaccessible; aucun nouvel essai automatique") from None
    if not data or len(data) > 32_000_000:
        raise ValueError("Réponse audio vide ou trop volumineuse")
    return data


def gemini(text, voice, key, *, style=STYLE):
    payload = {
        "model": GEMINI_MODEL,
        "input": [{"type": "user_input", "content": [{
            "type": "text", "text": text,
            "annotations": [{"type": "speech_metadata", "style": style}]
        }]}],
        "response_format": {"type": "audio"},
        "generation_config": {"speech_config": [{"voice": voice}]}
    }
    raw = request("https://generativelanguage.googleapis.com/v1beta/interactions",
                  {"x-goog-api-key": key}, payload)
    result = json.loads(raw)
    blocks = [p for s in result.get("steps", []) if s.get("type") == "model_output"
              for p in s.get("content", []) if p.get("type") == "audio"]
    if len(blocks) != 1:
        raise ValueError("Une seule prise audio complète attendue")
    wav = base64.b64decode(blocks[0]["data"], validate=True)
    if wav[:4] != b"RIFF" or wav[8:12] != b"WAVE":
        raise ValueError("Réponse Gemini non WAV")
    return wav


def eleven(text, model, voice, key):
    if not re.fullmatch(r"[a-zA-Z0-9]{10,64}", voice):
        raise ValueError("ELEVENLABS_VOICE_ID invalide")
    return request(f"https://api.elevenlabs.io/v1/text-to-speech/{voice}?output_format=mp3_44100_128",
                   {"xi-api-key": key, "Accept": "audio/mpeg"}, {
                       "text": text, "model_id": model, "language_code": "fr"
                   })


def normalize(src, dst):
    # Identical levels for fair listening. No speed or pitch adjustment.
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(src),
                    "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
                    "-ac", "1", "-ar", "48000", str(dst)],
                   check=True, timeout=120)
    duration = float(subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(dst)], text=True))
    if not 35 <= duration <= 110:
        dst.unlink(missing_ok=True)
        raise ValueError(f"Durée anormale: {duration:.1f} s")
    return duration


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--provider", choices=("gemini", "elevenlabs"), default="gemini")
    parser.add_argument("--execute", action="store_true", help="Autorise deux appels API maximum")
    parser.add_argument("--out", type=Path, default=Path("output/voice-cloud"))
    args = parser.parse_args()
    text = TEXT.read_text(encoding="utf-8").strip()
    if not 1 <= len(text) <= 1500:
        raise ValueError("Extrait d'audition hors limite")
    variants = ("Charon", "Orus") if args.provider == "gemini" else ELEVEN_MODELS
    print(f"{args.provider}: {len(text)} caractères, 2 prises maximum; {', '.join(variants)}")
    if not args.execute:
        print("Prévol uniquement : aucun appel API.")
        return
    key_name = "GEMINI_API_KEY" if args.provider == "gemini" else "ELEVENLABS_API_KEY"
    key = os.environ.get(key_name)
    if not key:
        raise RuntimeError(f"Secret {key_name} absent")
    voice = os.environ.get("ELEVENLABS_VOICE_ID", "")
    if args.provider == "elevenlabs" and not re.fullmatch(r"[a-zA-Z0-9]{10,64}", voice):
        raise ValueError("Variable ELEVENLABS_VOICE_ID absente ou invalide")
    args.out.mkdir(parents=True, exist_ok=True)
    rows = []
    for index, variant in enumerate(variants, 1):
        output = args.out / f"prise-{index}.wav"
        if output.exists():
            raise FileExistsError("Prise existante; aucun nouvel appel")
        ext = "wav" if args.provider == "gemini" else "mp3"
        src = args.out / f".source-{index}.{ext}"
        try:
            audio = gemini(text, variant, key) if args.provider == "gemini" else eleven(text, variant, voice, key)
            src.write_bytes(audio)
            secs = normalize(src, output)
        finally:
            src.unlink(missing_ok=True)
        rows.append({"file": output.name, "provider": args.provider, "variant": variant,
                     "seconds": round(secs, 2), "wpm": round(len(text.split()) * 60 / secs, 1)})
    (args.out / "rapport.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2))
    print("Deux prises à écouter; aucune publication.")


if __name__ == "__main__":
    main()
