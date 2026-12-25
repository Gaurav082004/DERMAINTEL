import unittest

from src import risk_mapper


class RecommendationLookupTests(unittest.TestCase):
    def test_all_nine_condition_tier_pairs_return_complete_flat_lists(self):
        expected_lengths = {
            ("Acne", "Low"): 30,
            ("Acne", "Medium"): 36,
            ("Acne", "High"): 33,
            ("Eczema", "Low"): 31,
            ("Eczema", "Medium"): 34,
            ("Eczema", "High"): 35,
            ("Alopecia", "Low"): 31,
            ("Alopecia", "Medium"): 32,
            ("Alopecia", "High"): 32,
        }
        expected_prefixes = [
            "Morning",
            "Evening",
            "Products",
            "Home care",
            "Avoid",
            "Lifestyle",
            "When to consult",
        ]

        self.assertEqual(len(risk_mapper._TIER_RECOMMENDATIONS), 9)
        for (condition, tier), expected_length in expected_lengths.items():
            with self.subTest(condition=condition, tier=tier):
                recommendations = risk_mapper.get_recommendations(condition, tier)
                prefixes = [
                    recommendation.split(":", 1)[0]
                    for recommendation in recommendations
                ]

                self.assertEqual(len(recommendations), expected_length)
                self.assertTrue(all(isinstance(item, str) for item in recommendations))
                self.assertEqual(
                    [prefix for prefix in expected_prefixes if prefix in prefixes],
                    expected_prefixes,
                )

    def test_healthy_has_one_fixed_tier_independent_entry(self):
        expected = risk_mapper.get_recommendations("Healthy", "Low")

        self.assertEqual(len(expected), 24)
        self.assertEqual(expected, risk_mapper.get_recommendations("Healthy", "Medium"))
        self.assertEqual(expected, risk_mapper.get_recommendations("Healthy", "High"))
        self.assertEqual(expected, risk_mapper.get_recommendations("Healthy", "invalid"))
        self.assertTrue(all(isinstance(item, str) for item in expected))

    def test_unknown_condition_and_invalid_tier_return_neutral_guidance(self):
        fallback = risk_mapper.get_recommendations("Unknown", "Low")

        self.assertEqual(len(fallback), 1)
        self.assertEqual(
            fallback,
            risk_mapper.get_recommendations("Acne", "Unknown"),
        )
        self.assertIn("qualified healthcare professional", fallback[0])
        self.assertNotIn("Healthy", fallback[0])
        self.assertNotIn("Low:", fallback[0])


if __name__ == "__main__":
    unittest.main()
