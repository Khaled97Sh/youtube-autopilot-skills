import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "skills", "yt-script-ar"))
import ytar


class Core(unittest.TestCase):
    def test_norm(self):
        self.assertEqual(ytar.norm("الحَقِيقَة ٣٠٪"), "الحقيقه 30%")

    def test_attached_prefix(self):
        self.assertTrue(ytar.is_in("وبالفيديو", ytar.wordset("فيديو")))
        self.assertTrue(ytar.is_in("بتخسر", ytar.STAKE))

    def test_you(self):
        self.assertEqual(ytar.count_you("قناتك تخسر وأنت لا تعرف"), 2)
        self.assertEqual(ytar.count_you("هناك بنك على فيسبوك"), 0)

    def test_concrete(self):
        for t in ("٣٠ يوم", "خلال سنتين", "ثلاث ساعات"):
            self.assertTrue(ytar.CONCRETE.search(ytar.norm(t)), t)
        self.assertFalse(ytar.CONCRETE.search(ytar.norm("كلام عام بلا رقم")))


if __name__ == "__main__":
    unittest.main()
