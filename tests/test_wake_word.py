import sys, os, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from silica_assistant.core.voice.streaming_listener import StreamingListener

class TestWakeWord(unittest.TestCase):
    def setUp(self):
        self.listener = StreamingListener(wake_word="Yami")

    def test_variants_yami(self):
        v = self.listener._get_wake_variants()
        self.assertIn("yami", v)
        self.assertIn("kami", v)
        self.assertIn("yummy", v)

    def test_variants_silica(self):
        self.listener._wake_word = "silica"
        v = self.listener._get_wake_variants()
        self.assertIn("silica", v)
        self.assertIn("silika", v)

    def test_exact_match(self):
        r = self.listener._check_wake_text("Yami")
        self.assertTrue(r)

    def test_match_with_command(self):
        self.listener._on_command = lambda cmd, raw: setattr(self, '_got', cmd)
        r = self.listener._check_wake_text("yami buka chrome")
        self.assertTrue(r)

    def test_ignore_other(self):
        r = self.listener._check_wake_text("buka chrome")
        self.assertFalse(r)

    def test_listen_mode_forward(self):
        self.listener._listen_mode = True
        self.listener._listen_mode_timeout = 9999999999.0
        self.listener._on_command = lambda cmd, raw: setattr(self, '_got_cmd', cmd)
        r = self.listener._check_wake_text("buka chrome")
        self.assertTrue(r)

    def test_listen_mode_expired(self):
        self.listener._listen_mode = True
        self.listener._listen_mode_timeout = 0.0  # expired
        r = self.listener._check_wake_text("buka chrome")
        self.assertFalse(r)

    def test_kami_match(self):
        r = self.listener._check_wake_text("kami")
        self.assertTrue(r)

    def test_yummy_match(self):
        r = self.listener._check_wake_text("yummy")
        self.assertTrue(r)

    def test_command_extraction_yami(self):
        text_lower = "yami buka chrome"
        for wv in self.listener._get_wake_variants():
            if wv in text_lower:
                cmd = text_lower.replace(wv, "", 1).strip()
                self.assertEqual(cmd, "buka chrome")
                return
        self.fail("No variant matched")


if __name__ == "__main__":
    unittest.main()
