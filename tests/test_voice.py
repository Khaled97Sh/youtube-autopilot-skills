import array, math, os, sys, unittest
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

    def test_cut_burst(self):
        r = 24000
        def tone(sec, amp):
            return [int(amp * math.sin(i * 0.3)) for i in range(int(r * sec))]
        speech = tone(1, 6000) + tone(0.2, 100)
        clean = array.array("h", speech).tobytes()
        self.assertEqual(voice.cut_burst(clean, r), (clean, 0.0))
        loud_end = array.array("h", tone(1.2, 6000)).tobytes()  # speech up to the end is not a burst
        self.assertEqual(voice.cut_burst(loud_end, r)[1], 0.0)
        out, cut = voice.cut_burst(array.array("h", speech + tone(0.08, 20000) + tone(0.03, 500) + tone(0.09, 20000)).tobytes(), r)
        self.assertAlmostEqual(cut, 0.2, delta=0.03)
        self.assertLess(max(array.array("h", out)), 6001)


if __name__ == "__main__":
    unittest.main()
