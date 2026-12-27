import json
import shutil
import tempfile
import unittest
from pathlib import Path

from scripts import enrich

FIX = Path(__file__).parent / "fixtures" / "gh"


def boom(key):
    raise AssertionError(f"live fetch must not run for {key}")


class MapRepoTest(unittest.TestCase):
    def test_api_payload_maps_to_auto_fields(self):
        payload = json.loads((FIX / "owasp__amass.json").read_text())
        self.assertEqual(enrich.map_repo(payload), {
            "status": "ok",
            "stars": 13500,
            "language": "Go",
            "pushed_at": "2026-11-30",
            "archived": False,
            "fork": False,
            "license": "Apache-2.0",
            "topics": ["osint", "recon", "subdomain"],
        })

    def test_missing_repository_is_marked_gone(self):
        self.assertEqual(enrich.map_repo({"_status": 404}), {"status": "gone"})


class CleanTextTest(unittest.TestCase):
    def test_emoji_shortcodes_and_extra_spaces_are_removed(self):
        self.assertEqual(enrich.clean_text("\U0001f916 The  Modern Port Scanner \U0001f916"),
                         "The Modern Port Scanner")
        self.assertEqual(enrich.clean_text("\u300c\U0001f511\u300d Find secrets :key: fast \u2702\ufe0f"),
                         "Find secrets fast")
        self.assertEqual(enrich.clean_text(None), "")


class EnrichTest(unittest.TestCase):
    def setUp(self):
        self.cache = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.cache)
        for name in ("owasp__amass.json", "dead__gone.json"):
            shutil.copy(FIX / name, self.cache / name)

    def test_cache_hit_never_calls_the_live_fetcher(self):
        records = [
            {"name": "Amass", "repo": "https://github.com/OWASP/Amass"},
            {"name": "gone", "repo": "https://github.com/dead/gone", "description": "Curated."},
        ]
        out = enrich.enrich(records, cache_dir=self.cache, fetch=boom)
        self.assertEqual(out[0]["auto"]["stars"], 13500)
        self.assertEqual(out[1]["auto"], {"status": "gone"})
        self.assertEqual(out[1]["description"], "Curated.")

    def test_renamed_repository_follows_the_new_url_and_fills_blanks(self):
        out = enrich.enrich(
            [{"name": "Amass", "repo": "https://github.com/OWASP/Amass"}],
            cache_dir=self.cache, fetch=boom,
        )
        self.assertEqual(out[0]["repo"], "https://github.com/owasp-amass/amass")
        self.assertEqual(out[0]["description"], "In-depth attack surface mapping and asset discovery")
        self.assertEqual(out[0]["homepage"], "https://owasp.org/www-project-amass/")

    def test_curated_description_is_not_overwritten(self):
        out = enrich.enrich(
            [{"name": "Amass", "repo": "https://github.com/OWASP/Amass", "description": "Mine."}],
            cache_dir=self.cache, fetch=boom,
        )
        self.assertEqual(out[0]["description"], "Mine.")

    def test_cache_miss_fetches_once_and_stores_the_answer(self):
        calls = []

        def fetch(key):
            calls.append(key)
            return {"full_name": "x/y", "html_url": "https://github.com/x/y", "stargazers_count": 1}

        records = [{"name": "y", "repo": "https://github.com/x/y"}]
        enrich.enrich(records, cache_dir=self.cache, fetch=fetch)
        enrich.enrich(records, cache_dir=self.cache, fetch=boom)
        self.assertEqual(calls, ["x/y"])
        self.assertTrue((self.cache / "x__y.json").exists())

    def test_two_records_that_now_point_at_one_repository_collapse(self):
        shutil.copy(FIX / "owasp__amass.json", self.cache / "owasp-amass__amass.json")
        out = enrich.enrich(
            [
                {"name": "Amass", "repo": "https://github.com/OWASP/Amass", "sources": ["a"]},
                {"name": "amass", "repo": "https://github.com/owasp-amass/amass", "sources": ["b"]},
            ],
            cache_dir=self.cache, fetch=boom,
        )
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["sources"], ["a", "b"])


if __name__ == "__main__":
    unittest.main()
