"""Independent schema examples and meaningful rejection/preservation cases."""

import json
import unittest

from perishable_inventory_lab.input import InputError, MAX_INPUT_BYTES, parse_input, validate_input


def scenario():
    return {
        "schema_version": 1,
        "name": "Two hypothetical demand outcomes",
        "kind": "hypothetical",
        "period": "One selling period",
        "currency": "USD",
        "price_basis": "Illustrative USD; no calendar-year calibration",
        "provenance": {
            "label": "Original hypothetical arithmetic fixture",
            "notes": "No observed demand, prices or emissions factors.",
            "source_urls": [],
            "retrieved_at": None,
        },
        "assumptions": {
            "selling_price": "5.00", "purchase_cost": "2", "disposal_cost": "0.5",
            "unit_mass_kg": "0.3", "production_kg_co2e_per_unit": "1",
            "disposal_kg_co2e_per_unit": "0.1",
        },
        "demand_cases": [
            {"label": "Low", "demand_units": 2, "weight": 1},
            {"label": "High", "demand_units": 4, "weight": 2},
        ],
        "order_quantities": [0, 3, 4, 5],
    }


def encoded(value):
    return json.dumps(value, ensure_ascii=True).encode("utf-8")


class InputTests(unittest.TestCase):
    def test_valid_snapshot_keeps_decimal_tokens_order_and_unicode(self):
        value = scenario()
        value["name"] = "Café scenario ☕"
        value["assumptions"]["selling_price"] = "0005.000"
        value["assumptions"]["unit_mass_kg"] = "0.000000000000000001"
        value["order_quantities"] = [5, 0, 3, 4]
        value["provenance"]["notes"] = "Original line one\r\nLine two\twith a tab"
        self.assertEqual(parse_input(encoded(value)), value)
        self.assertEqual(validate_input(value), value)

    def test_nested_snapshots_do_not_alias_caller_or_each_other(self):
        value = scenario()
        parsed = validate_input(value)
        again = validate_input(value)
        parsed["assumptions"]["purchase_cost"] = "99"
        parsed["provenance"]["source_urls"].append("https://example.org")
        parsed["demand_cases"][0]["weight"] = 8
        parsed["order_quantities"].append(9)
        self.assertEqual(value, scenario())
        self.assertEqual(again, scenario())

    def test_duplicate_json_keys_are_rejected_at_every_depth(self):
        original = encoded(scenario())
        variants = [
            original.replace(b'"schema_version": 1', b'"schema_version": 1, "schema_version": 1'),
            original.replace(b'"selling_price": "5.00"', b'"selling_price": "5.00", "selling_price": "5.00"'),
            original.replace(b'"weight": 1', b'"weight": 1, "weight": 1'),
        ]
        for raw in variants:
            with self.subTest(raw=raw):
                with self.assertRaisesRegex(InputError, "Duplicate JSON key"):
                    parse_input(raw)

    def test_malformed_unicode_json_bom_and_deep_nesting_fail_cleanly(self):
        for raw in [b"", b"{", b"{} trailing", b"\xff", b"\xef\xbb\xbf{}", b"[" * 2000 + b"]" * 2000]:
            with self.subTest(raw=raw[:40]):
                with self.assertRaises(InputError):
                    parse_input(raw)

    def test_input_byte_limit_and_bytes_type(self):
        raw = encoded(scenario())
        padded = raw + b" " * (MAX_INPUT_BYTES - len(raw))
        self.assertEqual(parse_input(padded), scenario())
        for invalid in [padded + b" ", raw.decode(), bytearray(raw), None]:
            with self.subTest(kind=type(invalid).__name__):
                with self.assertRaises(InputError):
                    parse_input(invalid)

    def test_json_numbers_must_be_small_integer_tokens(self):
        raw = encoded(scenario())
        for token in [b"1.0", b"1e0", b"NaN", b"Infinity", b"-Infinity", b"9" * 5000]:
            with self.subTest(token=token[:30]):
                with self.assertRaises(InputError):
                    parse_input(raw.replace(b'"schema_version": 1', b'"schema_version": ' + token))

    def test_every_required_root_field_and_unknown_fields_fail(self):
        for key in scenario():
            value = scenario()
            del value[key]
            with self.subTest(missing=key):
                with self.assertRaises(InputError):
                    validate_input(value)
        value = scenario()
        value["unknown"] = 1
        with self.assertRaisesRegex(InputError, "unknown 'unknown'"):
            validate_input(value)
        value = scenario()
        value[7] = "unexpected"
        with self.assertRaises(InputError):
            validate_input(value)
        value = scenario()
        value["\x1b[31m"] = "unexpected"
        with self.assertRaises(InputError) as caught:
            parse_input(encoded(value))
        self.assertNotIn("\x1b", str(caught.exception))

    def test_root_container_schema_and_kind_are_strict(self):
        for value in [None, [], 1, True, "{}"]:
            with self.subTest(root=value):
                with self.assertRaises(InputError):
                    validate_input(value)
        for version in [True, 1.0, "1", 0, 2]:
            value = scenario()
            value["schema_version"] = version
            with self.subTest(version=version):
                with self.assertRaises(InputError):
                    validate_input(value)
        for kind in [None, "", "Observed", [], True]:
            value = scenario()
            value["kind"] = kind
            with self.subTest(kind=kind):
                with self.assertRaises(InputError):
                    validate_input(value)

    def test_labels_bounds_nonblank_and_terminal_controls(self):
        for key, limit in [("name", 120), ("period", 120), ("price_basis", 200)]:
            for text in ["", "  ", "x" * (limit + 1), "a\nb", "a\x1b[31m", "a\u0085b", "a\u2028b", "\ud800"]:
                value = scenario()
                value[key] = text
                with self.subTest(key=key, text=repr(text)):
                    with self.assertRaises(InputError):
                        parse_input(encoded(value))
            value = scenario()
            value[key] = "x" * limit
            self.assertEqual(validate_input(value)[key], value[key])

    def test_currency_is_an_explicit_uppercase_label(self):
        for currency in ["usd", "US", "USDD", "€UR", " USD", None, 123]:
            value = scenario()
            value["currency"] = currency
            with self.subTest(currency=currency):
                with self.assertRaises(InputError):
                    validate_input(value)
        value = scenario()
        value["currency"] = "ZZZ"
        self.assertEqual(validate_input(value)["currency"], "ZZZ", "Label syntax is not ISO currency certification")

    def test_decimal_grammar_is_exact_and_bounded_for_every_factor(self):
        invalid = [0, 0.1, True, None, "", ".5", "5.", "+1", "-0", "-1",
                   "1e-2", "1E2", "1_000", "NaN", "Infinity", " 1", "1 ",
                   "0.0000000000000000001", "1" * 101, "1000000000000.000000000000000001"]
        for key in scenario()["assumptions"]:
            for token in invalid:
                value = scenario()
                value["assumptions"][key] = token
                with self.subTest(key=key, token=token):
                    with self.assertRaises(InputError):
                        validate_input(value)
            for token in ["0", "0.000000000000000001", "1000000000000", "0001.25"]:
                value = scenario()
                value["assumptions"][key] = token
                self.assertEqual(validate_input(value)["assumptions"][key], token)

    def test_assumption_and_provenance_keys_are_closed(self):
        for container in ["assumptions", "provenance"]:
            for key in scenario()[container]:
                value = scenario()
                del value[container][key]
                with self.subTest(container=container, missing=key):
                    with self.assertRaises(InputError):
                        validate_input(value)
            for invalid in [[], None, "", {**scenario()[container], "extra": 0}]:
                value = scenario()
                value[container] = invalid
                with self.assertRaises(InputError):
                    validate_input(value)

    def test_provenance_text_is_retained_but_controls_and_oversize_rejected(self):
        for field, token in [("label", ""), ("label", "x" * 201), ("notes", "x" * 2001),
                             ("notes", "\x1b[1m"), ("notes", "\udfff")]:
            value = scenario()
            value["provenance"][field] = token
            with self.subTest(field=field):
                with self.assertRaises(InputError):
                    validate_input(value)
        value = scenario()
        value["provenance"]["notes"] = ""
        self.assertEqual(validate_input(value), value)

    def test_source_url_syntax_bounds_and_no_credentials(self):
        invalid = ["file:///private/data", "/local", "https://", "https://u:p@example.org",
                   "https://u@example.org", "https://example.org/a b", "https://example.org:0",
                   "https://example.org:99999", "http://[broken", "https://example.org/" + "a" * 1000, 1]
        for url in invalid:
            value = scenario()
            value["provenance"]["source_urls"] = [url]
            with self.subTest(url=url):
                with self.assertRaises(InputError):
                    validate_input(value)
        for urls in [None, "https://example.org", ["https://example.org"] * 21]:
            value = scenario()
            value["provenance"]["source_urls"] = urls
            with self.assertRaises(InputError):
                validate_input(value)
        value = scenario()
        value["provenance"]["source_urls"] = ["https://example.org/table?year=2026#method", "http://[::1]:8080/"]
        self.assertEqual(validate_input(value), value)

    def test_observed_and_mixed_labels_require_source_and_time_without_authenticating(self):
        for kind in ["observed", "mixed"]:
            for urls, timestamp in [([], None), (["https://example.org"], None), ([], "2026-12-05T09:00:00-08:00")]:
                value = scenario()
                value["kind"] = kind
                value["provenance"].update(source_urls=urls, retrieved_at=timestamp)
                with self.subTest(kind=kind, urls=urls, timestamp=timestamp):
                    with self.assertRaises(InputError):
                        validate_input(value)
            value = scenario()
            value["kind"] = kind
            value["provenance"].update(source_urls=["https://example.org/unverified"], retrieved_at="2026-12-05T17:00:00Z")
            self.assertEqual(validate_input(value), value)

    def test_timestamp_requires_calendar_validity_seconds_and_explicit_timezone(self):
        for timestamp in ["2026-12-05", "2026-12-05T17:00:00", "2026-12-05 17:00:00Z",
                          "2026-02-30T17:00:00Z", "2026-12-05T25:00:00Z", "2026-12-05T17:00:00+00:60",
                          "2026-12-05T17:00:00+24:00", "2026-12-05T17:00Z", "2026-12-05T17:00:00.1234567Z", False]:
            value = scenario()
            value["provenance"]["retrieved_at"] = timestamp
            with self.subTest(timestamp=timestamp):
                with self.assertRaises(InputError):
                    validate_input(value)
        for timestamp in [None, "2026-12-05T17:00:00Z", "2026-12-05T09:00:00.123456-08:00"]:
            value = scenario()
            value["provenance"]["retrieved_at"] = timestamp
            self.assertEqual(validate_input(value), value)

    def test_cases_keep_duplicate_demand_with_distinct_labels_and_integer_weights(self):
        value = scenario()
        value["demand_cases"][1]["demand_units"] = 2
        self.assertEqual(validate_input(value), value)
        for key, invalids in [
            ("demand_units", [True, 1.0, "1", -1, 1_000_001]),
            ("weight", [True, 1.0, "1", 0, -1, 1_000_001]),
            ("label", [None, "", "x" * 121, "a\nb", "\ud800"]),
        ]:
            for token in invalids:
                value = scenario()
                value["demand_cases"][0][key] = token
                with self.subTest(key=key, token=token):
                    with self.assertRaises(InputError):
                        validate_input(value)
        value = scenario()
        value["demand_cases"][1]["label"] = value["demand_cases"][0]["label"]
        with self.assertRaisesRegex(InputError, "labels must be unique"):
            validate_input(value)

    def test_case_containers_keys_and_counts_are_bounded(self):
        for cases in [[], None, {}, "", [None], [{"label": "x", "demand_units": 1}],
                      [{"label": "x", "demand_units": 1, "weight": 1, "extra": 0}],
                      [{"label": str(i), "demand_units": i, "weight": 1} for i in range(101)]]:
            value = scenario()
            value["demand_cases"] = cases
            with self.subTest(cases=repr(cases)[:60]):
                with self.assertRaises(InputError):
                    validate_input(value)

    def test_quantities_require_unique_bounded_integers(self):
        for quantities in [[], None, {}, "", [1, 1], [True], [0.0], ["0"], [-1], [1_000_001], list(range(101))]:
            value = scenario()
            value["order_quantities"] = quantities
            with self.subTest(quantities=quantities):
                with self.assertRaises(InputError):
                    validate_input(value)

    def test_boundary_sizes_and_values_have_no_inferred_defaults(self):
        value = scenario()
        value["demand_cases"] = [{"label": str(i), "demand_units": 1_000_000, "weight": 1_000_000} for i in range(100)]
        value["order_quantities"] = [1_000_000 - i for i in range(100)]
        value["assumptions"] = {key: "1000000000000" for key in value["assumptions"]}
        self.assertEqual(parse_input(encoded(value)), value)


if __name__ == "__main__":
    unittest.main()
