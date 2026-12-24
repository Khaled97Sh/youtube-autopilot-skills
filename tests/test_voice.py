import io, os, struct, sys, unittest, wave
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "skills", "yt-voice-ar"))
import voice


class Voice(unittest.TestCase):
    def test_payload(self):
        b = voice.payload(" مرحبًا ", "Charon", "calmly")
        self.assertEqual(b["contents"][0]["parts"][0]["text"], "[calmly] مرحبًا")
        self.assertIn("Charon", str(b["generationConfig"]))

    def test_refuses_ayah_and_empty(self):
        for t in ("قال تعالى ﴿نص﴾", "  "):
            with self.assertRaises(ValueError):
                voice.payload(t, "Charon")

    def test_wav_reply_has_no_click_or_hiss(self):
        sound = struct.pack("<4h", 1, -2, 3, -4)
        bare = voice.as_wav(sound, "audio/L16;codec=pcm;rate=16000")
        mark = b"C2PA" + struct.pack("<I", 6) + b"\x7f\x7f" * 3  # Google puts this chunk after the sound
        whole = bare[:4] + struct.pack("<I", len(bare) - 8 + len(mark)) + bare[8:] + mark
        self.assertEqual(voice.as_wav(whole, "audio/wav"), whole)
        for data in (bare, whole):
            with wave.open(io.BytesIO(data)) as w:
                self.assertEqual((w.getframerate(), w.readframes(99)), (16000, sound))


if __name__ == "__main__":
    unittest.main()
