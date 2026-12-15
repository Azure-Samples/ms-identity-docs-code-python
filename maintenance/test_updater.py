from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import updater as u


class PlannerTests(unittest.TestCase):
    sample = "cli-access-protected-api"

    def setUp(self):
        self.data = {
            "releases": {"1.2.0": [{"yanked": False}], "1.3.0": [{"yanked": True}],
                         "2.0.0rc1": [{"yanked": False}]},
            "info": {"version": "1.2.0", "name": "msal", "requires_python": ">=3.7",
                     "project_urls": {"source": "https://github.com/" + u.MSAL[1]}},
        }
        self.lookup = Mock(return_value={"ref": "refs/tags/v1.2.0", "object": {"sha": "a" * 40}})

    def decide(self, pin="1.1.0"):
        return u.decide(self.sample, "msal==" + pin, None, lambda _: self.data, self.lookup)

    def test_selects_stable_non_yanked_release_with_source_evidence(self):
        self.assertEqual(self.decide()["version"], "1.2.0")
        self.assertEqual(self.decide("1.2.0")["status"], "skip")
        self.lookup.assert_called_with("repos/" + u.MSAL[1] + "/git/ref/tags/v1.2.0")

    def test_overlap_checks_changed_paths_not_titles(self):
        path = u.manifest(self.sample)
        with patch.object(u, "pages", side_effect=[[{"number": 7, "html_url": "pr"}],
                                                    [{"filename": path}]]), \
                patch.object(u, "api", return_value={"changed_files": 1}):
            overlap = u.overlaps("owner/repo", "main", self.sample)
        self.assertEqual(u.decide(self.sample, "", overlap)["overlap"], "pr")

    def test_missing_source_and_runtime_drop_block(self):
        self.data["info"]["requires_python"] = ">=3.9"
        with self.assertRaisesRegex(u.Blocked, "migration"):
            self.decide()
        self.data["info"]["project_urls"].clear()
        with self.assertRaisesRegex(u.Blocked, "source"):
            self.decide()

    def test_archive_duplicate_pin_and_non_upgrade_block(self):
        for document in ("msal @ https://example.invalid/main.zip", "msal==1.0\nmsal==1.1"):
            with self.assertRaises(u.Blocked):
                u.pin(document, "msal")
        for value in ("1.0", "1.3rc1", "2.0\nother==1"):
            with self.assertRaises(u.Blocked):
                u.expected("msal==1.1", "msal", value)

    def test_edit_preserves_every_other_byte(self):
        doc = "# MSAL\r\nmsal==1.1\r\nrequests==2.27.1\r\n"
        self.assertEqual(u.expected(doc, "msal", "1.2"), doc.replace("==1.1", "==1.2"))

    def test_validation_rejects_unrelated_edit_and_wrong_target(self):
        original = b"msal==1.1\nrequests==2.0\n"
        changed = original.replace(b"1.1", b"1.2")
        u.validate_change(original, changed, "msal", "1.2")
        for invalid in (changed.replace(b"2.0", b"2.1"), changed.replace(b"1.2", b"1.3"),
                        changed + b"other==1\n"):
            with self.assertRaises(u.Blocked):
                u.validate_change(original, invalid, "msal", "1.2")

    def test_publisher_verifies_staged_candidate_against_base(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(u, "ROOT", Path(temp)):
            u.git("init", "--quiet")
            u.git("config", "core.autocrlf", "false")
            path = u.ROOT / u.manifest(self.sample)
            path.parent.mkdir()
            path.write_bytes(b"msal==1.1\n")
            u.git("add", ".")
            u.git("-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                  "-c", "commit.gpgsign=false", "commit", "--quiet", "-m", "baseline")
            base = u.git("rev-parse", "HEAD").decode().strip()
            path.write_bytes(b"msal==1.2\n")
            u.git("add", ".")
            u.verify(self.sample, base, "1.2")
            (u.ROOT / "unexpected.txt").write_text("extra")
            with self.assertRaisesRegex(u.Blocked, "unexpected paths"):
                u.verify(self.sample, base, "1.2")
