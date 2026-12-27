import unittest

from scripts import categorize
from scripts.lib import norm

IDS = {c["id"] for c in norm.load_categories()}


def rec(name, description="", topics=()):
    return {"name": name, "repo": f"https://github.com/x/{name}",
            "description": description, "auto": {"status": "ok", "topics": list(topics)}}


class TaxonomyTest(unittest.TestCase):
    def test_every_rule_targets_a_known_category(self):
        self.assertEqual(len(IDS), 19)
        self.assertLessEqual(set(categorize.RULES), IDS)
        self.assertIn("misc", IDS)


class CategoryTest(unittest.TestCase):
    def test_sql_injection_tool_is_web_app(self):
        r = rec("sqlmap", "Automatic SQL injection and database takeover tool", ["sqlmap", "sql-injection"])
        self.assertEqual(categorize.pick_category(r), "web-app")

    def test_topic_decides_active_directory(self):
        r = rec("hound", "Six degrees of domain admin", ["active-directory"])
        self.assertEqual(categorize.pick_category(r), "active-directory")

    def test_topic_outweighs_a_description_word(self):
        r = rec("thing", "Scanner for web servers", ["subdomain-enumeration", "dns"])
        self.assertEqual(categorize.pick_category(r), "subdomain-dns")

    def test_keywords_match_whole_words_only(self):
        r = rec("strategy", "A strategic planner")
        self.assertEqual(categorize.pick_category(r), "misc")

    def test_unknown_record_falls_to_misc(self):
        self.assertEqual(categorize.pick_category(rec("zzz", "Does things")), "misc")


class TagsTest(unittest.TestCase):
    def test_tags_are_lowercase_unique_sorted_and_normalized(self):
        r = rec("x", "Finds XSS", ["Bug-Bounty", "bugbounty", "XSS", "reconnaissance", "recon"])
        self.assertEqual(categorize.pick_tags(r), ["bugbounty", "recon", "xss"])

    def test_noise_topics_and_languages_are_dropped(self):
        r = rec("x", "", ["python", "security", "hacktoberfest", "golang", "ssrf"])
        self.assertEqual(categorize.pick_tags(r), ["ssrf"])

    def test_keyword_tags_cover_repositories_without_topics(self):
        r = rec("corsy", "CORS misconfiguration scanner")
        self.assertEqual(categorize.pick_tags(r), ["cors", "scanner"])

    def test_at_most_eight_tags(self):
        r = rec("x", "", [f"topic{i}" for i in range(20)])
        self.assertEqual(len(categorize.pick_tags(r)), 8)


class MergeTest(unittest.TestCase):
    def test_curated_fields_of_an_existing_record_win(self):
        existing = [{"name": "SQLMap", "repo": "https://github.com/x/sqlmap",
                     "category": "exploitation", "tags": ["mine"], "description": "Curated."}]
        candidate = rec("sqlmap", "Automatic SQL injection tool", ["sql-injection"])
        candidate["auto"]["stars"] = 5
        merged, review = categorize.merge(existing, [candidate, rec("zzz", "Does things")])
        by_name = {r["name"]: r for r in merged}
        self.assertEqual(by_name["SQLMap"]["category"], "exploitation")
        self.assertEqual(by_name["SQLMap"]["tags"], ["mine"])
        self.assertEqual(by_name["SQLMap"]["description"], "Curated.")
        self.assertEqual(by_name["SQLMap"]["auto"]["stars"], 5)
        self.assertEqual(by_name["zzz"]["category"], "misc")
        self.assertEqual(review, ["zzz"])

    def test_gone_repositories_are_not_added(self):
        gone = {"name": "dead", "repo": "https://github.com/x/dead", "auto": {"status": "gone"}}
        merged, _ = categorize.merge([], [gone])
        self.assertEqual(merged, [])

    def test_excluded_repositories_are_neither_added_nor_kept(self):
        existing = [{"name": "old", "repo": "https://github.com/x/Old", "category": "misc",
                     "description": "Old."}]
        merged, _ = categorize.merge(
            existing, [rec("junk", "XSS scanner")],
            excluded=[{"repo": "https://github.com/X/junk", "reason": "not a tool"},
                      {"repo": "https://github.com/x/old", "reason": "retired"}],
        )
        self.assertEqual(merged, [])


if __name__ == "__main__":
    unittest.main()
