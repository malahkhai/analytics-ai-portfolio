import os
import unittest
from unittest.mock import patch

from src.flavie_mode import current_mode, uses_live_gemini


class FlavieModeTests(unittest.TestCase):

    def test_defaults_to_demo(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(current_mode(), "demo")
            self.assertFalse(uses_live_gemini())

    def test_explicit_demo_mode(self):
        with patch.dict(os.environ, {"FLAVIE_MODE": "demo"}):
            self.assertEqual(current_mode(), "demo")
            self.assertFalse(uses_live_gemini())

    def test_live_mode(self):
        with patch.dict(os.environ, {"FLAVIE_MODE": "live"}):
            self.assertEqual(current_mode(), "live")
            self.assertTrue(uses_live_gemini())

    def test_invalid_mode_is_rejected(self):
        with patch.dict(os.environ, {"FLAVIE_MODE": "production"}):
            with self.assertRaises(ValueError):
                current_mode()


if __name__ == "__main__":
    unittest.main()