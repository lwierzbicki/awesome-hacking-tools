import unittest

from scripts.lib import norm


class NormalizeRepoTest(unittest.TestCase):
    def test_case_and_suffix_variants_are_the_same_repository(self):
        a = norm.normalize_repo("https://github.com/OWASP/Amass/")
        b = norm.normalize_repo("http://GitHub.com/owasp/amass.git")
        self.assertEqual(a, "owasp/amass")
        self.assertEqual(a, b)

    def test_extra_path_and_query_are_stripped(self):
        self.assertEqual(
            norm.normalize_repo("https://github.com/a/B/tree/main?x=1#readme"), "a/b"
        )

    def test_non_github_and_non_repository_urls_are_rejected(self):
        for url in (
            "https://ethiack.com/",
            "https://github.com/onlyowner",
            "https://w3bscr4pp3r.github.io/SherlockRecon/",
            "not a url",
        ):
            self.assertIsNone(norm.normalize_repo(url), url)

    def test_display_name_keeps_the_repository_spelling(self):
        self.assertEqual(norm.display_name("https://github.com/OWASP/Amass/"), "Amass")
        self.assertEqual(norm.display_name("https://github.com/x/y.git"), "y")

    def test_canonical_url(self):
        self.assertEqual(
            norm.canonical_url("http://github.com/OWASP/Amass.git"),
            "https://github.com/OWASP/Amass",
        )


class DedupeTest(unittest.TestCase):
    def test_duplicates_collapse_and_keep_first_seen_with_merged_sources(self):
        records = [
            {"repo": "https://github.com/OWASP/Amass", "sources": ["offsec-tools"]},
            {"repo": "https://github.com/owasp/amass/", "sources": ["awesome-bugbounty-tools"]},
            {"repo": "https://github.com/x/y", "sources": ["bountyos"]},
        ]
        out = norm.dedupe(records)
        self.assertEqual([r["repo"] for r in out],
                         ["https://github.com/OWASP/Amass", "https://github.com/x/y"])
        self.assertEqual(out[0]["sources"], ["offsec-tools", "awesome-bugbounty-tools"])


class SlugTest(unittest.TestCase):
    def test_slug_is_lowercase_and_url_safe(self):
        self.assertEqual(norm.slug("Burp Suite++ v2"), "burp-suite-v2")
        self.assertEqual(norm.slug("___"), "tool")


if __name__ == "__main__":
    unittest.main()
