import unittest

from paper_ancestry.core import analyze, normalize_work, reference_score, render_text
from paper_ancestry.openalex import OpenAlexError, resolve_identifier

PAPER = {"title": "Attention Is All You Need", "publication_year": 2017,
         "authors": ["Ashish Vaswani"]}
REFS = [
    {"title": "Neural Machine Translation by Jointly Learning to Align and Translate",
     "publication_year": 2015, "authors": ["Dzmitry Bahdanau", "Kyunghyun Cho"],
     "cited_by_count": 30000, "topic": "Machine Translation"},
    {"title": "Effective Approaches to Attention-based Neural Machine Translation",
     "publication_year": 2015, "authors": ["Minh-Thang Luong", "Kyunghyun Cho"],
     "cited_by_count": 20000, "topic": "Machine Translation"},
    {"title": "Long Short-Term Memory", "publication_year": 1997,
     "authors": ["Sepp Hochreiter", "Jürgen Schmidhuber"],
     "cited_by_count": 90000, "topic": "Recurrent Networks"},
    {"title": "An obscure workshop note", "publication_year": 2016,
     "authors": ["Kyunghyun Cho"], "cited_by_count": 0, "topic": "Recurrent Networks"},
]


class ScoreTests(unittest.TestCase):
    def test_score_bounds(self):
        self.assertEqual(reference_score(0), 1.0)
        self.assertEqual(reference_score(None), 1.0)
        self.assertAlmostEqual(reference_score(999), 4.0)  # 1 + log10(1000)
        self.assertEqual(reference_score(10**9), 6.0)  # capped


class AnalyzeTests(unittest.TestCase):
    def setUp(self):
        self.result = analyze(normalize_work(PAPER), [normalize_work(r) for r in REFS])

    def test_stakes_sum_to_one(self):
        self.assertAlmostEqual(
            sum(b["stake"] for b in self.result["branches"]), 1.0, places=3
        )

    def test_branch_order_and_counts(self):
        topics = [b["topic"] for b in self.result["branches"]]
        self.assertEqual(topics[0], "Machine Translation")
        self.assertEqual(self.result["reference_count"], 4)

    def test_blame_top_author_and_merge(self):
        self.assertEqual(self.result["blame"][0]["author"], "Kyunghyun Cho")
        merge_names = [m["author"] for m in self.result["merges"]]
        self.assertIn("Kyunghyun Cho", merge_names)  # spans both branches
        self.assertNotIn("Sepp Hochreiter", merge_names)

    def test_render_contains_graph(self):
        text = render_text(self.result)
        self.assertIn("Attention Is All You Need (2017)", text)
        self.assertIn("stake", text)
        self.assertIn("blame", text)

    def test_empty_references(self):
        result = analyze(normalize_work(PAPER), [])
        self.assertEqual(result["branches"], [])
        self.assertEqual(result["total_score"], 0.0)


class IdentifierTests(unittest.TestCase):
    def test_arxiv(self):
        self.assertEqual(resolve_identifier("1706.03762"), "doi:10.48550/arXiv.1706.03762")
        self.assertEqual(resolve_identifier("arXiv:1706.03762v5"), "doi:10.48550/arXiv.1706.03762")

    def test_doi_and_openalex(self):
        self.assertEqual(resolve_identifier("10.1038/nature14539"), "doi:10.1038/nature14539")
        self.assertEqual(resolve_identifier("W2626778328"), "W2626778328")

    def test_garbage_rejected(self):
        with self.assertRaises(OpenAlexError):
            resolve_identifier("some paper title")


if __name__ == "__main__":
    unittest.main()
