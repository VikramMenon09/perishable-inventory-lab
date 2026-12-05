# Input and report formats

## Scenario schema 1

All root fields are required. Unknown fields, duplicate JSON keys and missing values are errors. The parser does not supply defaults, fetch sources or silently drop fields. Start from `examples/bakery.json`.

| Field | Contract |
| --- | --- |
| `schema_version` | Integer 1; booleans are not integers. |
| `name`, `period` | Nonblank single-line strings, at most 120 characters. Period is a label, not an automatic time conversion. |
| `kind` | `hypothetical`, `observed` or `mixed`; a self-declaration, not source verification. |
| `currency` | Three uppercase letters; a label, not an exchange-rate or ISO registry check. All monetary factors use it. |
| `price_basis` | Nonblank single-line string, at most 200 characters; state the price year or lack of calibration. |
| `provenance` | Exact keys `label` (nonblank <=200), `notes` (<=2000), `source_urls` (<=20 absolute HTTP(S) URLs of <=1000 characters each, without embedded credentials), `retrieved_at` (full timezone-bearing ISO date/time with seconds, or null). |
| `assumptions` | All six decimal-string factors listed below, each nonnegative and <=1e12. |
| `demand_cases` | 1–100 objects with exact keys `label`, `demand_units`, `weight`. Labels are unique nonblank single-line strings <=120 characters. Demand is integer 0–1,000,000; weight is integer 1–1,000,000. Repeated demand values remain separate cases. |
| `order_quantities` | 1–100 unique integers 0–1,000,000. Supplied order is preserved. |

Observed and mixed declarations require at least one source URL and a retrieval timestamp. This checks presence and syntax only: authenticity, licensing, calibration and boundary compatibility remain the researcher's responsibility. Hypothetical scenarios may use an empty source list and null retrieval time. No current timestamp is fabricated.

Factors are `selling_price`, `purchase_cost`, `disposal_cost` (currency per sold, ordered and discarded unit, respectively), `unit_mass_kg` (kg per discarded unit), `production_kg_co2e_per_unit` (kg CO2e per ordered unit), and `disposal_kg_co2e_per_unit` (kg CO2e per discarded unit). Their strings contain unsigned digits and an optional decimal point with 1–18 fractional digits, at most 100 characters total. Signs, whitespace, exponent notation, null and JSON numeric factors are rejected. Original precision and trailing zeros survive in the input snapshot.

JSON floating-point tokens, nonfinite values, unsupported controls and lone Unicode surrogates are rejected. Input must be strict UTF-8, with a 1,000,000-byte cap. The regular-file reader bounds the actual read too. This release targets macOS/Linux local files; it does not read URLs or standard input.

## Report schema 1

JSON reports include tool version, a complete original UTF-8 source string, its exact byte count and SHA-256, units, explicit limitations and the model result. The source is exactly the bytes read, including original whitespace, Unicode and line endings. Hashes identify those bytes; they do not authenticate provenance or validate empirical factors.

The result retains all normalized input fields, total relative weight, expected demand, every candidate in input order, all per-demand cases and the two candidate-comparison lists. Each candidate includes 11 expected metrics, stockout probability and fill rate. Monetary, mass and emissions case values and all expected/probability values have:

```json
{"numerator": "43", "denominator": "6", "decimal": "7.166666666667"}
```

The ratio strings are exact, reduced and use a positive denominator. The decimal is an approximate display value, never the basis of calculations or ranking. Small nonzero values use scientific notation rather than a false displayed zero. Physical case counts and weights are integers. Fill rate alone may be null when expected demand is zero. There is no implicit missing-data replacement.

Text output carries all expectations, case-ledger values, scope notes, quoted metadata and assumptions. Its last line is the original source encoded as a JSON string: decode it to restore the exact UTF-8 input. Escaping carriage returns, bidirectional controls and other non-ASCII characters keeps source content from changing the terminal display. JSON is the authoritative machine format; text decimal previews are for reading. Both formats are deterministic for the same source bytes and version, without an inserted generation time. Rendered outputs are capped at 50,000,000 bytes.

## File safety and replay

The CLI renders the complete report before publishing an output. It creates a temporary file in the destination directory, flushes it, then links it into a new target name. Existing files, directories and symlinks are never replaced; a failed validation or destination leaves them intact. Filesystems without hard-link support return an error rather than falling back to replacement. Parent directories must already exist. A normal report is permission 0600 before filesystem-specific effects.

Reproduce a JSON report by restoring its source into a new file and rerunning the installed version:

```sh
python -c 'import json; from pathlib import Path; p=json.loads(Path("bakery-report.json").read_text()); Path("replayed-input.json").open("xb").write(p["source"]["text"].encode("utf-8"))'
perishable-inventory compare replayed-input.json --format json --output replayed-report.json
```

These instructions treat the embedded source as data; no metadata command is executed. A future version may produce a different schema or presentation even when inputs remain unchanged. Retain the tool version with the report. Automatic authenticity checks and report verification are future work.
