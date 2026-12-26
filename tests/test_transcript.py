"""Transcript formatting for /read and /export. No network.

Run from the repo root:  python3 -m unittest discover tests
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import graft

B64 = "iVBORw0KGgo" * 5000  # ~55 KB of fake base64

VIEW_IMAGE_TURN = [
    {"role": "assistant", "content": [
        {"type": "tool_use", "id": "t1", "name": "view_image", "input": {"path": "cat.png"}}]},
    {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": "t1", "content": [
            {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": B64}},
            {"type": "text", "text": "Viewing cat.png (54 KB base64, 800x600)"}]}]},
]


class TranscriptImageTests(unittest.TestCase):
    def test_read_elides_tool_result_images(self):
        out = graft.format_transcript(VIEW_IMAGE_TURN, include_tools=True, elide_images=True)
        self.assertNotIn(B64[:100], out)
        self.assertIn("[image: image/png, 40 KB]", out)
        self.assertIn("Viewing cat.png", out)

    def test_export_keeps_image_data(self):
        out = graft.format_transcript(VIEW_IMAGE_TURN, include_tools=True)
        self.assertIn(B64, out)

    def test_string_results_still_truncated(self):
        msgs = [{"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": "t1", "content": "x" * 500}]}]
        out = graft.format_transcript(msgs, include_tools=True, elide_images=True)
        self.assertIn("x" * 200 + "...", out)
        self.assertNotIn("x" * 201, out)


if __name__ == "__main__":
    unittest.main()
