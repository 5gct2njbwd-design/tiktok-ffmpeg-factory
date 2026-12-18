import base64
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("cloud_voice", Path(__file__).parents[1] / "audition/cloud_voice.py")
v = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v)

class CloudVoiceTests(unittest.TestCase):
    def test_gemini_request_continuous(self):
        wav = b"RIFF1234WAVE"
        reply = json.dumps({"steps": [{"type":"model_output","content":[
            {"type":"audio","data": base64.b64encode(wav).decode()}]}]}).encode()
        with patch.object(v, "request", return_value=reply) as req:
            self.assertEqual(v.gemini("Premier. Deuxième.", "Charon", "dummy"), wav)
            payload = req.call_args.args[2]
            self.assertEqual(payload["input"][0]["content"][0]["text"], "Premier. Deuxième.")
            self.assertEqual(payload["generation_config"]["speech_config"], [{"voice":"Charon"}])
    def test_gemini_rejects_bad_response(self):
        with patch.object(v, "request", return_value=b'{"steps":[]}'):
            with self.assertRaises(ValueError):
                v.gemini("Test", "Orus", "dummy")
    def test_eleven_models(self):
        with patch.object(v, "request", return_value=b"audio") as req:
            v.eleven("Texte", "eleven_v4", "0123456789ABCDEFGHIJ", "dummy")
            self.assertEqual(req.call_args.args[2]["text"], "Texte")
            self.assertEqual(req.call_args.args[2]["language_code"], "fr")
    def test_no_secret_in_dry_run(self):
        with patch.object(v, "request", side_effect=AssertionError("API call")), patch("sys.argv", ["cloud_voice"]):
            v.main()
    def test_bad_voice_id(self):
        with patch.object(v, "request", side_effect=AssertionError("API call")):
            with self.assertRaises(ValueError):
                v.eleven("Texte", "eleven_v4", "invalid/voice", "dummy")
if __name__ == "__main__":
    unittest.main()
