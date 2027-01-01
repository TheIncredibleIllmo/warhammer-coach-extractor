import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import related

RULES = """CONTENTS
▪ LAMP POLISHING 01.01
LAMP POLISHING 01.01
Polish the lamp once a turn.
2
DOOR CLOSING 01.02 1CP
Close the door behind you.
"""

NOTES = ('{"abilities": {"Bright Lamp": "Your lamp is clean."},'
         ' "stratagems": [{"name": "Slam", "does": "Shut it.", "moment": "When leaving"}]}')


def embed(texts):
    """Stands in for the model: a text is about lamps, doors, or neither."""
    return [[float("lamp" in t.lower()), float("door" in t.lower() or "shut" in t.lower()), 0.1] for t in texts]


def library(folder, files):
    for name, text in files.items():
        path = Path(folder) / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return Path(folder)


class RelatedTest(unittest.TestCase):
    def test_reads_sections_without_contents_lines_and_page_numbers(self):
        with TemporaryDirectory() as tmp:
            found = related.sections(library(tmp, {"core-rules/1.txt": RULES}))

        self.assertEqual(sorted(found), ["01.01", "01.02"])
        self.assertIn("LAMP POLISHING", found["01.01"])
        self.assertIn("Polish the lamp", found["01.01"])
        self.assertNotIn("\n2", found["01.01"])
        self.assertNotIn("Close the door", found["01.01"])

    def test_reads_a_heading_that_ends_in_a_control_character(self):
        with TemporaryDirectory() as tmp:
            found = related.sections(library(tmp, {"core-rules/1.txt": "[BRIGHT] 24.03 \x08\nPolish the lamp.\n"}))

        self.assertEqual(list(found), ["24.03"])
        self.assertIn("Polish the lamp", found["24.03"])

    def test_keeps_the_longest_text_of_a_section(self):
        with TemporaryDirectory() as tmp:
            found = related.sections(library(tmp, {
                "core-rules/1.txt": RULES,
                "core-rules/2.txt": "LAMP POLISHING 01.01\nPolish.\n",
            }))

        self.assertIn("once a turn", found["01.01"])

    def test_reads_abilities_and_stratagems_of_the_notes(self):
        with TemporaryDirectory() as tmp:
            found = related.explanations(library(tmp, {"army-notes.json": NOTES}))

        self.assertEqual(sorted(found), ["Bright Lamp", "Slam"])
        self.assertIn("Your lamp is clean.", found["Bright Lamp"])
        self.assertIn("Shut it.", found["Slam"])

    def test_links_the_closest_sections_and_drops_weak_ones(self):
        links = related.relate(
            {"Bright Lamp": "Your lamp is clean.", "Nothing": "Tea."},
            {"01.01": "lamp", "01.02": "door"},
            related.Matcher(embed, minimum=0.5),
        )

        self.assertEqual(links, {"Bright Lamp": ["01.01"]})

    def test_links_at_most_three_sections_best_first(self):
        links = related.relate(
            {"Bright Lamp": "lamp"},
            {"01.01": "lamp door", "01.02": "lamp", "01.03": "lamp door", "01.04": "lamp door"},
            related.Matcher(embed, minimum=0.5),
        )

        self.assertEqual(len(links["Bright Lamp"]), 3)
        self.assertEqual(links["Bright Lamp"][0], "01.02")

    def test_links_nothing_without_sections_or_explanations(self):
        matcher = related.Matcher(embed, minimum=0.5)

        self.assertEqual(related.relate({}, {"01.01": "lamp"}, matcher), {})
        self.assertEqual(related.relate({"Slam": "door"}, {}, matcher), {})

    def test_counts_the_pairs_that_were_found(self):
        pairs = [["Bright Lamp", "01.01"], ["Bright Lamp", "01.02"], ["Missing", "01.01"]]

        self.assertEqual(related.hits({"Bright Lamp": ["01.01"]}, pairs), 1)


if __name__ == "__main__":
    unittest.main()
