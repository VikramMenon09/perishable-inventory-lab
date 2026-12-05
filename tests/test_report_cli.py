import contextlib
from decimal import localcontext, Inexact, ROUND_DOWN
from fractions import Fraction
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from perishable_inventory_lab.files import publish_new, read_input
from perishable_inventory_lab.input import InputError
from perishable_inventory_lab.report import build_report, json_bytes, text_bytes, ratio

ROOT = Path(__file__).resolve().parents[1]
RAW = (ROOT / "examples/bakery.json").read_bytes()

class ReportTests(unittest.TestCase):
    def test_source_identity_and_complete_ledger(self):
        source = json.loads(RAW)
        source["name"] = "Bakery café"
        raw = (json.dumps(source, ensure_ascii=False, indent=3) + "\n").replace("\n", "\r\n").encode()
        report = build_report(raw)
        self.assertEqual(report["source"]["text"].encode(), raw)
        self.assertEqual(report["source"]["sha256"], sha256(raw).hexdigest())
        self.assertEqual(report["source"]["bytes"], len(raw))
        result = report["result"]
        self.assertEqual(result["input"], source)
        self.assertEqual(result["max_expected_margin_order_quantities"], [4])
        self.assertEqual(result["nondominated_order_quantities"], [0, 2, 3, 4])
        self.assertEqual(len(result["quantities"]), 5)
        row = result["quantities"][2]
        self.assertEqual(row["order_quantity"], 3)
        self.assertEqual(row["expectations"]["gross_margin"], {"numerator":"43", "denominator":"6", "decimal":"7.166666666667"})
        self.assertEqual(row["expectations"]["total_kg_co2e"]["numerator"], "91")
        self.assertEqual(row["expectations"]["total_kg_co2e"]["denominator"], "30")
        self.assertEqual(len(row["cases"]), 2)
        self.assertEqual(row["cases"][0]["gross_margin"]["decimal"], "3.5")
        self.assertEqual(row["cases"][1]["unmet_units"], 1)
        self.assertEqual(row["fill_rate"]["decimal"], "0.8")
        self.assertEqual(report["units"]["gross_margin"], "USD per supplied period")
        self.assertEqual(json.loads(json_bytes(report)), report)
        self.assertEqual(json_bytes(build_report(raw)), json_bytes(report))
        escaped_source = text_bytes(report).decode().splitlines()[-1]
        self.assertEqual(json.loads(escaped_source).encode(), raw)
        self.assertEqual(text_bytes(report).count(b"Demand-case ledger:"), 5)
        self.assertIn(b"43/6 [decimal preview 7.166666666667]", text_bytes(report))

    def test_text_escapes_source_carriage_returns_and_bidirectional_text(self):
        source = json.loads(RAW)
        source["name"] = "Example\u202e"
        raw = json.dumps(source, ensure_ascii=False, indent=2).replace("\n", "\r").encode()
        rendered = text_bytes(build_report(raw)).decode()
        self.assertNotIn("\r", rendered)
        self.assertNotIn("\u202e", rendered)
        self.assertIn('"selling_price": "5.00"', rendered)
        self.assertIn("Period: ", rendered)
        self.assertIn("Price basis: ", rendered)
        self.assertEqual(json.loads(rendered.splitlines()[-1]).encode(), raw)

    def test_preview_keeps_tiny_sign_and_ignores_caller_decimal_context(self):
        expected = ratio(Fraction(1, 3))
        with localcontext() as context:
            context.prec = 2
            context.rounding = ROUND_DOWN
            context.traps[Inexact] = True
            self.assertEqual(ratio(Fraction(1, 3)), expected)
            self.assertEqual(ratio(Fraction(-1, 10**18))["decimal"], "-1.000000E-18")
        self.assertEqual(ratio(Fraction(0))["decimal"], "0")
        self.assertEqual(ratio(Fraction(1000))["decimal"], "1000")

    def test_zero_demand_is_not_missing_or_zero_fill(self):
        value = json.loads(RAW)
        for case in value["demand_cases"]:
            case["demand_units"] = 0
        report = build_report(json.dumps(value).encode())
        for row in report["result"]["quantities"]:
            self.assertIsNone(row["fill_rate"])
            self.assertEqual(row["stockout_probability"]["numerator"], "0")
        self.assertIn(b"not defined (zero expected demand)", text_bytes(report))

    def test_distinct_decimal_tokens_survive_without_changing_exact_results(self):
        value = json.loads(RAW)
        first = build_report(RAW)
        value["assumptions"]["selling_price"] = "5.000000000000000000"
        second = build_report(json.dumps(value).encode())
        self.assertNotEqual(first["source"]["sha256"], second["source"]["sha256"])
        self.assertEqual(first["result"]["quantities"], second["result"]["quantities"])
        self.assertEqual(second["result"]["input"]["assumptions"]["selling_price"], "5.000000000000000000")

class FileTests(unittest.TestCase):
    def test_output_is_exclusive_complete_and_no_staging_files_remain(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "report.json"
            publish_new(target, b"complete\n")
            self.assertEqual(target.read_bytes(), b"complete\n")
            with self.assertRaises(FileExistsError):
                publish_new(target, b"replace")
            self.assertEqual(target.read_bytes(), b"complete\n")
            link = Path(directory) / "alias"
            link.symlink_to(target)
            with self.assertRaises(FileExistsError):
                publish_new(link, b"replace")
            dangling = Path(directory) / "dangling"
            dangling.symlink_to("absent")
            with self.assertRaises(FileExistsError):
                publish_new(dangling, b"replace")
            with patch("perishable_inventory_lab.files.os.link", side_effect=OSError("unsupported")):
                with self.assertRaises(OSError):
                    publish_new(Path(directory) / "new", b"complete")
            self.assertEqual(set(p.name for p in Path(directory).iterdir()), {"report.json", "alias", "dangling"})

    def test_regular_file_and_size_limits(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "input"
            path.write_bytes(b"a" * 1_000_001)
            with self.assertRaises(InputError):
                read_input(path)
            with self.assertRaises(InputError):
                read_input(directory)
            if hasattr(os, "mkfifo"):
                fifo = Path(directory) / "fifo"
                os.mkfifo(fifo)
                with self.assertRaises(InputError):
                    read_input(fifo)

class CLITests(unittest.TestCase):
    def run_cli(self, *arguments):
        return subprocess.run([sys.executable, "-m", "perishable_inventory_lab", *map(str, arguments)], cwd=ROOT, capture_output=True)

    def test_normal_json_text_version_and_no_stdout_for_output(self):
        example = ROOT / "examples/bakery.json"
        json_result = self.run_cli("compare", example, "--format", "json")
        self.assertEqual(json_result.returncode, 0, json_result.stderr)
        self.assertEqual(json_result.stdout, json_bytes(build_report(RAW)))
        text_result = self.run_cli("compare", example)
        self.assertEqual(text_result.returncode, 0, text_result.stderr)
        self.assertEqual(text_result.stdout, text_bytes(build_report(RAW)))
        self.assertEqual(self.run_cli("--version").stdout.strip(), b"0.1.0")
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "out.json"
            output = self.run_cli("compare", example, "--format", "json", "--output", target)
            self.assertEqual(output.returncode, 0, output.stderr)
            self.assertEqual(output.stdout, b"")
            self.assertEqual(target.read_bytes(), json_result.stdout)

    def test_invalid_inputs_and_input_alias_preserve_original_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "input.json"
            target = Path(directory) / "existing.txt"
            target.write_bytes(b"keep me")
            for raw in [b"{}", b"{bad", b"\xff", b'{"schema_version":1,"schema_version":1}', b" " * 1_000_001]:
                source.write_bytes(raw)
                result = self.run_cli("compare", source, "--output", target)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, b"")
                self.assertNotIn(b"Traceback", result.stderr)
                self.assertEqual(target.read_bytes(), b"keep me")
            source.write_bytes(RAW)
            result = self.run_cli("compare", source, "--output", source)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(source.read_bytes(), RAW)

    def test_empty_output_path_is_an_error_without_stdout(self):
        result = self.run_cli("compare", ROOT / "examples/bakery.json", "--output", "")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, b"")
        self.assertIn(b"Output path must not be empty", result.stderr)

if __name__ == "__main__":
    unittest.main()
