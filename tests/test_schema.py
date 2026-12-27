import copy
import unittest

from scripts.lib import norm

GOOD = {
    "name": "Amass",
    "repo": "https://github.com/owasp-amass/amass",
    "category": "recon-osint",
    "description": "In-depth attack surface mapping and asset discovery.",
    "tags": ["osint", "recon"],
    "sources": ["offsec-tools"],
    "auto": {"status": "ok", "stars": 1, "language": "Go", "pushed_at": "2026-11-30",
             "archived": False, "fork": False, "topics": ["osint"]},
}


def errors(*records):
    return norm.validate_records(list(records))


class ValidateRecordsTest(unittest.TestCase):
    def test_good_record_passes(self):
        self.assertEqual(errors(GOOD), [])

    def test_minimal_record_passes(self):
        minimal = {k: GOOD[k] for k in ("name", "repo", "category", "description")}
        self.assertEqual(errors(minimal), [])

    def test_unknown_category_fails_and_names_the_tool(self):
        bad = dict(GOOD, category="nope")
        found = errors(bad)
        self.assertEqual(len(found), 1)
        self.assertIn("Amass", found[0])
        self.assertIn("nope", found[0])

    def test_missing_required_field_fails(self):
        for field in ("name", "repo", "category", "description"):
            bad = copy.deepcopy(GOOD)
            del bad[field]
            self.assertTrue(errors(bad), field)

    def test_empty_description_fails(self):
        self.assertTrue(errors(dict(GOOD, description="")))

    def test_non_github_or_malformed_repo_fails(self):
        for repo in ("https://example.com/a/b", "github.com/a/b", "https://github.com/a"):
            self.assertTrue(errors(dict(GOOD, repo=repo)), repo)

    def test_upper_case_or_too_many_tags_fail(self):
        self.assertTrue(errors(dict(GOOD, tags=["XSS"])))
        self.assertTrue(errors(dict(GOOD, tags=[f"t{i}" for i in range(9)])))

    def test_unknown_field_fails(self):
        self.assertTrue(errors(dict(GOOD, stars=5)))

    def test_duplicate_repository_fails_case_insensitively(self):
        other = dict(GOOD, name="amass again", repo="https://github.com/OWASP-Amass/Amass")
        found = errors(GOOD, other)
        self.assertEqual(len(found), 1)
        self.assertIn("duplicate", found[0])


class CommittedDataTest(unittest.TestCase):
    def test_data_tools_yaml_is_valid(self):
        self.assertEqual(norm.validate_records(norm.load_yaml(norm.DATA / "tools.yaml")), [])

    def test_no_excluded_repository_is_listed(self):
        listed = {norm.normalize_repo(r["repo"]) for r in norm.load_yaml(norm.DATA / "tools.yaml")}
        excluded = {norm.normalize_repo(e["repo"]) for e in norm.load_yaml(norm.DATA / "excluded.yaml")}
        self.assertEqual(listed & excluded, set())


if __name__ == "__main__":
    unittest.main()
