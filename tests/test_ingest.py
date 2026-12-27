import unittest
from pathlib import Path

from scripts import ingest

FIX = Path(__file__).parent / "fixtures"


class IngestTest(unittest.TestCase):
    def setUp(self):
        self.records, self.rejected = ingest.ingest(
            FIX / "tools-sample.md", FIX / "registry-sample.md"
        )
        self.by_repo = {r["repo"].lower(): r for r in self.records}

    def test_kitploit_section_is_never_ingested(self):
        for record in self.records:
            self.assertNotIn("kitploit", record["repo"].lower())
            self.assertNotIn("cve-2024-0001", record["repo"].lower())
        self.assertEqual(len(self.records), 4)

    def test_duplicate_across_sections_appears_once_with_both_sources(self):
        amass = self.by_repo["https://github.com/owasp/amass"]
        self.assertEqual(amass["repo"], "https://github.com/OWASP/Amass")
        self.assertEqual(amass["sources"], ["offsec-tools", "awesome-bugbounty-tools"])
        self.assertEqual(amass["name"], "Amass")

    def test_non_github_urls_are_reported_not_ingested(self):
        self.assertEqual(self.rejected, ["https://ethiack.com/"])

    def test_registry_description_is_attached_without_loc(self):
        smbmap = self.by_repo["https://github.com/smbuser/smbmap"]
        self.assertEqual(
            smbmap["description"],
            "SMB share enumeration with Pass-the-Hash, remote execution, file operations",
        )

    def test_registry_description_drops_cve_and_business_claims(self):
        getjs = self.by_repo["https://github.com/003random/getjs"]
        self.assertEqual(getjs["description"], "Extract JavaScript sources from URLs.")

    def test_unmatched_candidate_has_no_description(self):
        self.assertNotIn("description", self.by_repo["https://github.com/bounty/os-tool"])


class CleanDescriptionTest(unittest.TestCase):
    def test_sentences_with_money_or_discovery_claims_are_removed(self):
        self.assertEqual(
            ingest.clean_description("Fast scanner. $341.3M Y5 ARR. 34 NEW CVEs found"),
            "Fast scanner.",
        )
        self.assertEqual(ingest.clean_description("$8.16B exit valuation"), "")


if __name__ == "__main__":
    unittest.main()
