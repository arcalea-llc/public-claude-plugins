"""Unit tests for model classification and pricing lookup in worker.py.

Run with:  python3 -m unittest discover -s plugins/token-tracker/tests
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import worker  # noqa: E402


class NormalizeModelTests(unittest.TestCase):
    def test_plain_ids_pass_through(self):
        self.assertEqual(worker.normalize_model("claude-opus-4-8"), "claude-opus-4-8")
        self.assertEqual(worker.normalize_model("claude-fable-5-1"), "claude-fable-5-1")

    def test_strips_date_suffix(self):
        self.assertEqual(worker.normalize_model("claude-haiku-4-5-20251001"), "claude-haiku-4-5")

    def test_strips_provider_prefixes_and_suffixes(self):
        self.assertEqual(worker.normalize_model("us.anthropic.claude-opus-4-6-v1:0"), "claude-opus-4-6")
        self.assertEqual(worker.normalize_model("anthropic.claude-sonnet-4-6"), "claude-sonnet-4-6")
        self.assertEqual(worker.normalize_model("claude-opus-4-5@20251101"), "claude-opus-4-5")
        self.assertEqual(worker.normalize_model("claude-sonnet-4-6[1m]"), "claude-sonnet-4-6")

    def test_case_and_whitespace(self):
        self.assertEqual(worker.normalize_model("  Claude-Opus-5 "), "claude-opus-5")

    def test_empty(self):
        self.assertEqual(worker.normalize_model(None), "")
        self.assertEqual(worker.normalize_model(""), "")


class ModelInfoTests(unittest.TestCase):
    def test_fable_is_recognised_with_version(self):
        info = worker.model_info("claude-fable-5-1")
        self.assertEqual(info["key"], "claude-fable-5-1")
        self.assertEqual(info["family"], "fable")
        self.assertEqual(info["label"], "Fable 5.1")
        self.assertEqual(info["version"], [5, 1])

    def test_opus_versions_get_distinct_labels(self):
        self.assertEqual(worker.model_info("claude-opus-4-8")["label"], "Opus 4.8")
        self.assertEqual(worker.model_info("claude-opus-5")["label"], "Opus 5")

    def test_dated_haiku_collapses_to_version(self):
        info = worker.model_info("claude-haiku-4-5-20251001")
        self.assertEqual(info["key"], "claude-haiku-4-5")
        self.assertEqual(info["label"], "Haiku 4.5")

    def test_legacy_ordering_of_family_and_version(self):
        self.assertEqual(worker.model_info("claude-3-5-sonnet-20241022")["label"], "Sonnet 3.5")
        self.assertEqual(worker.model_info("claude-3-5-sonnet-20241022")["family"], "sonnet")

    def test_bare_family_string(self):
        info = worker.model_info("opus")
        self.assertEqual(info["family"], "opus")
        self.assertEqual(info["label"], "Opus")

    def test_non_claude_model(self):
        info = worker.model_info("qwen3.6-35b-a3b-turboquant-mlx")
        self.assertEqual(info["family"], "other")
        self.assertEqual(info["label"], "qwen3.6-35b-a3b-turboquant-mlx")

    def test_missing_model(self):
        info = worker.model_info(None)
        self.assertEqual(info["key"], "unknown")
        self.assertEqual(info["family"], "unknown")
        self.assertEqual(info["label"], "Unknown")


class PricingLookupTests(unittest.TestCase):
    def test_exact_version_pricing(self):
        p = worker.pricing_for_model("claude-fable-5-1")
        self.assertEqual(p["input"], 10.0)
        self.assertEqual(p["output"], 50.0)
        self.assertEqual(p["cache_read"], 0.25)

    def test_opus_5_uses_current_price_not_legacy(self):
        p = worker.pricing_for_model("claude-opus-5")
        self.assertEqual((p["input"], p["output"]), (5.0, 25.0))

    def test_legacy_opus_keeps_old_price(self):
        p = worker.pricing_for_model("claude-opus-4-1")
        self.assertEqual((p["input"], p["output"]), (15.0, 75.0))

    def test_dated_id_matches_versioned_entry(self):
        p = worker.pricing_for_model("claude-haiku-4-5-20251001")
        self.assertEqual((p["input"], p["output"]), (1.0, 5.0))

    def test_prefix_match_respects_segment_boundary(self):
        # "claude-opus-4" must not swallow "claude-opus-4-8"
        p4 = worker.pricing_for_model("claude-opus-4")
        p48 = worker.pricing_for_model("claude-opus-4-8")
        self.assertEqual(p4["input"], 15.0)
        self.assertEqual(p48["input"], 5.0)

    def test_unknown_version_falls_back_to_family(self):
        p = worker.pricing_for_model("claude-sonnet-9-9")
        self.assertEqual(p, worker.MODEL_PRICING["families"]["sonnet"])

    def test_unknown_model_falls_back_to_default(self):
        self.assertEqual(worker.pricing_for_model("qwen3.6"), worker.DEFAULT_PRICING)
        self.assertEqual(worker.pricing_for_model(None), worker.DEFAULT_PRICING)


class PricingFileShapeTests(unittest.TestCase):
    def test_legacy_flat_override_is_treated_as_families(self):
        merged = worker.merge_pricing(
            worker._BUILTIN_PRICING,
            {"opus": {"input": 1, "output": 2, "cache_read": 3, "cache_creation": 4}},
        )
        self.assertEqual(merged["families"]["opus"]["input"], 1)
        # Untouched entries survive the merge
        self.assertIn("claude-fable-5-1", merged["models"])

    def test_new_shape_override_merges_per_key(self):
        merged = worker.merge_pricing(
            worker._BUILTIN_PRICING,
            {"models": {"claude-opus-5": {"input": 99, "output": 99, "cache_read": 9, "cache_creation": 9}}},
        )
        self.assertEqual(merged["models"]["claude-opus-5"]["input"], 99)
        self.assertEqual(merged["models"]["claude-opus-4-8"]["input"], 5.0)

    def test_repo_pricing_json_matches_builtin(self):
        import json
        repo = json.loads((Path(__file__).resolve().parent.parent / "pricing.json").read_text())
        repo = {k: v for k, v in repo.items() if not k.startswith("_")}
        self.assertEqual(repo, worker._BUILTIN_PRICING)
        # Every shipped family has a price row and every row is complete
        for fam in ("fable", "mythos", "opus", "sonnet", "haiku"):
            self.assertIn(fam, worker._BUILTIN_PRICING["families"])
        for row in list(repo["models"].values()) + list(repo["families"].values()):
            self.assertEqual(set(row), {"input", "output", "cache_read", "cache_creation"})


class ModelSortTests(unittest.TestCase):
    def test_sort_key_orders_by_family_then_version(self):
        keys = ["claude-sonnet-4-6", "claude-opus-5", "claude-fable-5-1", "claude-opus-4-8",
                "qwen3.6", "claude-haiku-4-5", "claude-fable-5", "unknown"]
        ordered = sorted(keys, key=worker.model_sort_key)
        self.assertEqual(ordered, [
            "claude-fable-5", "claude-fable-5-1", "claude-opus-4-8", "claude-opus-5",
            "claude-sonnet-4-6", "claude-haiku-4-5", "qwen3.6", "unknown",
        ])


if __name__ == "__main__":
    unittest.main()
