"""Independent worked examples and accounting invariants for the pure model."""

from copy import deepcopy
from fractions import Fraction
import unittest

from perishable_inventory_lab.input import InputError
from perishable_inventory_lab.model import evaluate


def scenario():
    return {
        "schema_version": 1,
        "name": "Original hypothetical inventory example",
        "kind": "hypothetical",
        "period": "One hypothetical selling period",
        "currency": "USD",
        "price_basis": "Illustrative constant prices; no calendar-year calibration",
        "provenance": {
            "label": "Original hypothetical example",
            "notes": "All weights, prices, masses and emissions factors are invented.",
            "source_urls": [],
            "retrieved_at": None,
        },
        "assumptions": {
            "selling_price": "5",
            "purchase_cost": "2",
            "disposal_cost": "0.5",
            "unit_mass_kg": "0.3",
            "production_kg_co2e_per_unit": "1",
            "disposal_kg_co2e_per_unit": "0.1",
        },
        "demand_cases": [
            {"label": "Low", "demand_units": 2, "weight": 1},
            {"label": "High", "demand_units": 4, "weight": 2},
        ],
        "order_quantities": [3],
    }


class ModelTests(unittest.TestCase):
    def test_independently_worked_complete_three_unit_ledger(self):
        result = evaluate(scenario())
        self.assertEqual(result["total_weight"], 3)
        self.assertEqual(result["expected_demand_units"], Fraction(10, 3))
        row = result["quantities"][0]
        self.assertEqual(row["order_quantity"], 3)
        self.assertEqual(row["expectations"], {
            "sold_units": Fraction(8, 3),
            "discarded_units": Fraction(1, 3),
            "unmet_units": Fraction(2, 3),
            "revenue": Fraction(40, 3),
            "purchase_cost": Fraction(6),
            "disposal_cost": Fraction(1, 6),
            "gross_margin": Fraction(43, 6),
            "discarded_mass_kg": Fraction(1, 10),
            "production_kg_co2e": Fraction(3),
            "disposal_kg_co2e": Fraction(1, 30),
            "total_kg_co2e": Fraction(91, 30),
        })
        self.assertEqual(row["stockout_probability"], Fraction(2, 3))
        self.assertEqual(row["fill_rate"], Fraction(4, 5))
        self.assertEqual(row["cases"], [
            {
                "label": "Low", "demand_units": 2, "weight": 1,
                "probability": Fraction(1, 3), "sold_units": 2,
                "discarded_units": 1, "unmet_units": 0,
                "revenue": Fraction(10), "purchase_cost": Fraction(6),
                "disposal_cost": Fraction(1, 2), "gross_margin": Fraction(7, 2),
                "discarded_mass_kg": Fraction(3, 10),
                "production_kg_co2e": Fraction(3),
                "disposal_kg_co2e": Fraction(1, 10),
                "total_kg_co2e": Fraction(31, 10),
            },
            {
                "label": "High", "demand_units": 4, "weight": 2,
                "probability": Fraction(2, 3), "sold_units": 3,
                "discarded_units": 0, "unmet_units": 1,
                "revenue": Fraction(15), "purchase_cost": Fraction(6),
                "disposal_cost": Fraction(0), "gross_margin": Fraction(9),
                "discarded_mass_kg": Fraction(0),
                "production_kg_co2e": Fraction(3),
                "disposal_kg_co2e": Fraction(0),
                "total_kg_co2e": Fraction(3),
            },
        ])

    def test_independent_margin_and_emissions_comparison(self):
        source = scenario()
        source["order_quantities"] = [5, 3, 1, 4, 0, 2]
        result = evaluate(source)
        self.assertEqual([r["order_quantity"] for r in result["quantities"]], source["order_quantities"])
        self.assertEqual([r["expectations"]["gross_margin"] for r in result["quantities"]],
                         [Fraction(35, 6), Fraction(43, 6), Fraction(3), Fraction(25, 3), Fraction(0), Fraction(6)])
        self.assertEqual([r["expectations"]["total_kg_co2e"] for r in result["quantities"]],
                         [Fraction(31, 6), Fraction(91, 30), Fraction(1), Fraction(61, 15), Fraction(0), Fraction(2)])
        self.assertEqual(result["max_expected_margin_order_quantities"], [4])
        self.assertEqual(result["nondominated_order_quantities"], [3, 1, 4, 0, 2])

    def test_maximum_margin_ties_do_not_erase_emissions_dominance(self):
        source = scenario()
        source["assumptions"].update(selling_price="2", purchase_cost="1", disposal_cost="0", disposal_kg_co2e_per_unit="0")
        source["demand_cases"] = [{"label": "One", "demand_units": 1, "weight": 1},
                                  {"label": "Three", "demand_units": 3, "weight": 1}]
        source["order_quantities"] = [3, 1, 0, 2]
        result = evaluate(source)
        self.assertEqual(result["max_expected_margin_order_quantities"], [3, 1, 2])
        self.assertEqual(result["nondominated_order_quantities"], [1, 0])

    def test_equal_margin_and_emissions_points_all_remain_nondominated(self):
        source = scenario()
        source["assumptions"] = {key: "0" for key in source["assumptions"]}
        source["order_quantities"] = [5, 0, 2]
        result = evaluate(source)
        self.assertEqual(result["max_expected_margin_order_quantities"], [5, 0, 2])
        self.assertEqual(result["nondominated_order_quantities"], [5, 0, 2])

    def test_frontier_is_only_among_supplied_candidates(self):
        source = scenario()
        source["order_quantities"] = [5]
        result = evaluate(source)
        # Quantity 4 would improve both axes, but it was not a supplied candidate.
        self.assertEqual(result["max_expected_margin_order_quantities"], [5])
        self.assertEqual(result["nondominated_order_quantities"], [5])

    def test_zero_order_preserves_unmet_demand_and_stockout_probability(self):
        source = scenario()
        source["order_quantities"] = [0]
        row = evaluate(source)["quantities"][0]
        self.assertEqual(row["expectations"]["unmet_units"], Fraction(10, 3))
        self.assertEqual(row["stockout_probability"], 1)
        self.assertEqual(row["fill_rate"], 0)
        self.assertTrue(all(value == 0 for key, value in row["expectations"].items() if key != "unmet_units"))

    def test_all_zero_demand_has_undefined_fill_rate_but_real_discard_costs(self):
        source = scenario()
        source["demand_cases"] = [{"label": "Empty", "demand_units": 0, "weight": 3}]
        source["order_quantities"] = [0, 2]
        result = evaluate(source)
        self.assertEqual(result["expected_demand_units"], 0)
        for row in result["quantities"]:
            self.assertIsNone(row["fill_rate"])
            self.assertEqual(row["stockout_probability"], 0)
        row = result["quantities"][1]
        self.assertEqual(row["expectations"]["discarded_units"], 2)
        self.assertEqual(row["expectations"]["gross_margin"], -5)
        self.assertEqual(row["expectations"]["discarded_mass_kg"], Fraction(3, 5))
        self.assertEqual(row["expectations"]["total_kg_co2e"], Fraction(11, 5))

    def test_stockout_is_strictly_positive_unmet_demand_and_fill_is_weighted_units(self):
        source = scenario()
        source["demand_cases"] = [{"label": "None", "demand_units": 0, "weight": 1},
                                  {"label": "One", "demand_units": 1, "weight": 1},
                                  {"label": "Nine", "demand_units": 9, "weight": 1}]
        source["order_quantities"] = [1]
        row = evaluate(source)["quantities"][0]
        self.assertEqual(row["stockout_probability"], Fraction(1, 3))
        self.assertEqual(row["fill_rate"], Fraction(1, 5))
        self.assertNotEqual(row["fill_rate"], (Fraction(1) + Fraction(1, 9)) / 2)

    def test_duplicate_demand_values_retain_separate_labels_and_weights(self):
        source = scenario()
        source["demand_cases"] = [{"label": "A", "demand_units": 2, "weight": 1},
                                  {"label": "B", "demand_units": 2, "weight": 2}]
        row = evaluate(source)["quantities"][0]
        self.assertEqual([c["label"] for c in row["cases"]], ["A", "B"])
        self.assertEqual([c["probability"] for c in row["cases"]], [Fraction(1, 3), Fraction(2, 3)])
        self.assertEqual(row["expectations"]["gross_margin"], Fraction(7, 2))
        self.assertEqual(row["stockout_probability"], 0)
        self.assertEqual(row["fill_rate"], 1)

    def test_weight_rescaling_keeps_expectations_and_comparisons_identical(self):
        source = scenario()
        source["order_quantities"] = [0, 3, 4, 5]
        original = evaluate(source)
        for case in source["demand_cases"]:
            case["weight"] *= 17
        scaled = evaluate(source)
        self.assertEqual(original["expected_demand_units"], scaled["expected_demand_units"])
        for before, after in zip(original["quantities"], scaled["quantities"]):
            self.assertEqual(before["expectations"], after["expectations"])
            self.assertEqual(before["stockout_probability"], after["stockout_probability"])
            self.assertEqual(before["fill_rate"], after["fill_rate"])
        self.assertEqual(original["max_expected_margin_order_quantities"], scaled["max_expected_margin_order_quantities"])
        self.assertEqual(original["nondominated_order_quantities"], scaled["nondominated_order_quantities"])

    def test_eighteen_decimal_places_and_nonterminating_probabilities_are_exact(self):
        source = scenario()
        source["assumptions"] = {key: "0" for key in source["assumptions"]}
        source["assumptions"]["selling_price"] = "0.000000000000000001"
        row = evaluate(source)["quantities"][0]
        expected = Fraction(8, 3 * 10**18)
        self.assertEqual(row["expectations"]["revenue"], expected)
        self.assertEqual(row["expectations"]["gross_margin"], expected)
        self.assertGreater(expected, 0)

    def test_maximum_quantity_weight_and_factor_remain_exact(self):
        source = scenario()
        source["assumptions"] = {key: "1000000000000" for key in source["assumptions"]}
        source["order_quantities"] = [1000000]
        source["demand_cases"] = [{"label": "None", "demand_units": 0, "weight": 1000000},
                                  {"label": "Maximum", "demand_units": 1000000, "weight": 1000000}]
        result = evaluate(source)
        self.assertEqual(result["total_weight"], 2000000)
        row = result["quantities"][0]
        self.assertEqual(row["expectations"]["sold_units"], 500000)
        self.assertEqual(row["expectations"]["gross_margin"], -10**18)
        self.assertEqual(row["expectations"]["discarded_mass_kg"], 5 * 10**17)
        self.assertEqual(row["expectations"]["total_kg_co2e"], 15 * 10**17)

    def test_full_supported_cross_product_has_complete_ledgers_and_exact_identities(self):
        source = scenario()
        source["demand_cases"] = [{"label": f"Case {i}", "demand_units": i * 10000, "weight": i + 1}
                                  for i in range(100)]
        source["order_quantities"] = list(range(1000000, 0, -10000))
        result = evaluate(source)
        self.assertEqual(len(result["quantities"]), 100)
        self.assertEqual(sum(len(row["cases"]) for row in result["quantities"]), 10000)
        for row in result["quantities"]:
            exp = row["expectations"]
            self.assertEqual(exp["sold_units"] + exp["discarded_units"], row["order_quantity"])
            self.assertEqual(exp["sold_units"] + exp["unmet_units"], result["expected_demand_units"])
            self.assertEqual(exp["gross_margin"], exp["revenue"] - exp["purchase_cost"] - exp["disposal_cost"])
            self.assertEqual(exp["total_kg_co2e"], exp["production_kg_co2e"] + exp["disposal_kg_co2e"])
            self.assertEqual(sum((c["probability"] for c in row["cases"]), Fraction(0)), 1)
            self.assertTrue(all(isinstance(value, Fraction) for value in exp.values()))
            for case in row["cases"]:
                self.assertEqual(case["sold_units"] + case["discarded_units"], row["order_quantity"])
                self.assertEqual(case["sold_units"] + case["unmet_units"], case["demand_units"])

    def test_input_and_separate_results_remain_isolated_from_mutation(self):
        source = scenario()
        source["order_quantities"] = [3, 4]
        snapshot = deepcopy(source)
        result = evaluate(source)
        self.assertEqual(source, snapshot)
        expected = deepcopy(result)
        source["assumptions"]["selling_price"] = "99"
        source["demand_cases"][0]["weight"] = 99
        self.assertEqual(result, expected)
        result["input"]["demand_cases"][0]["label"] = "Changed"
        self.assertEqual(result["quantities"][0]["cases"][0]["label"], "Low")
        result["quantities"][0]["cases"][0]["sold_units"] = 99
        self.assertEqual(result["quantities"][1]["cases"][0]["sold_units"], 2)
        self.assertEqual(result["quantities"][0]["expectations"]["sold_units"], Fraction(8, 3))
        self.assertEqual(evaluate(snapshot), expected)

    def test_public_entry_revalidates_direct_inputs_without_silent_coercion(self):
        for value in (None, [], 1, "scenario"):
            with self.subTest(value=value), self.assertRaises(InputError):
                evaluate(value)
        mutations = [
            lambda s: s["assumptions"].update(selling_price=5.0),
            lambda s: s.update(order_quantities=[True]),
            lambda s: s.update(order_quantities=[]),
            lambda s: s["demand_cases"][0].update(weight=0),
            lambda s: s["assumptions"].update(purchase_cost="-1"),
            lambda s: s.update(unknown="field"),
        ]
        for mutate in mutations:
            invalid = scenario()
            mutate(invalid)
            with self.subTest(invalid=invalid), self.assertRaises(InputError):
                evaluate(invalid)


if __name__ == "__main__":
    unittest.main()
