"""Which tools are offered for each /tools and /shell setting. No network.

Run from the repo root:  python3 -m unittest discover tests
"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import graft


def names(tools):
    return [t["name"] for t in tools or []]


class ToolsListTests(unittest.TestCase):
    def setUp(self):
        self.s = graft.GraftSession(dict(graft.DEFAULT_CONFIG))
        self.s.tool_executor = graft.ToolExecutor(tempfile.gettempdir())

    def test_file_tools_only(self):
        self.s.tools_enabled = True
        self.assertEqual(names(self.s._build_tools_list()),
                         ["list_dir", "read_file", "write_file", "view_image"])

    def test_shell_hides_redundant_file_tools(self):
        self.s.tools_enabled = True
        self.s.shell_enabled = True
        self.assertEqual(names(self.s._build_tools_list()),
                         ["write_file", "view_image", "shell_exec"])

    def test_shell_description_states_preference(self):
        self.assertIn("prefers it", graft.SHELL_TOOL["description"])


if __name__ == "__main__":
    unittest.main()
