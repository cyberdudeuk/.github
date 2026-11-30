"""Tests for tools/check_coc_drift.py, including negative tests proving the check fails when it should."""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import check_coc_drift as c  # noqa: E402

CANON = "<!-- coc-core:start v1.0.0 -->\n# Code\nBe kind.\n<!-- coc-core:end -->\n"


class DriftCheck(unittest.TestCase):
    def test_identical_core_with_project_section_passes(self):
        self.assertEqual(c.check(CANON, {"a": CANON + "\n## This project\n- extra\n"}), [])

    def test_missing_file_inherits_and_passes(self):
        self.assertEqual(c.check(CANON, {"a": None}), [])

    def test_crlf_line_endings_pass(self):
        self.assertEqual(c.check(CANON, {"a": CANON.replace("\n", "\r\n")}), [])

    def test_edited_core_fails(self):  # negative test
        self.assertIn("differs", c.check(CANON, {"a": CANON.replace("Be kind.", "Be nice.")})[0])

    def test_old_version_fails(self):  # negative test
        self.assertIn("v0.9.0", c.check(CANON, {"a": CANON.replace("v1.0.0", "v0.9.0")})[0])

    def test_file_without_markers_fails(self):  # negative test: an old, hand-written code
        self.assertIn("markers", c.check(CANON, {"a": "# Code of conduct\nBe kind.\n"})[0])

    def test_duplicated_end_marker_fails(self):  # negative test
        self.assertIn("markers", c.check(CANON, {"a": CANON + "<!-- coc-core:end -->\n"})[0])

    def test_broken_canonical_fails_closed(self):  # negative test
        with self.assertRaises(ValueError):
            c.check("no markers", {})

    def test_real_canonical_file_parses(self):
        text = (pathlib.Path(__file__).resolve().parent.parent / "CODE_OF_CONDUCT.md").read_text(encoding="utf-8")
        version, core = c.extract_core(text)
        self.assertRegex(version, r"^v\d+\.\d+\.\d+$")
        for required in ("Report content", "personal account", "Report a vulnerability", "public**", "999",
                         "Civil Service Code", "Contributor Covenant", "CC BY 4.0"):
            self.assertIn(required, core, required)
        for banned in ("@", "Office of the Chief Data Officer", "OCDO", "Data Management Team",
                       "Report to repository admins"):
            self.assertNotIn(banned, core, banned)


if __name__ == "__main__":
    unittest.main()
