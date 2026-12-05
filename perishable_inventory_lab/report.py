"""Deterministic evidence reports; exact ratios are authoritative."""
from decimal import Decimal, Context, localcontext, ROUND_HALF_EVEN
from fractions import Fraction
from hashlib import sha256
import json
from . import __version__
from .input import parse_input, InputError
from .model import evaluate

MAX_REPORT_BYTES = 50_000_000
LIMITATIONS = [
    "One supplied period, one product, one order before demand; all unsold goods are discarded.",
    "Demand weights and input provenance are user declarations, not verified observations or forecasts.",
    "No salvage, donations, carryover, backorders, fixed overhead, taxes, financing, capacity or demand response.",
    "Production emissions cover all ordered units once; disposal emissions cover discarded units only. Other lifecycle stages are excluded unless explicitly included in user factors.",
    "Comparisons cover only supplied quantities. Margin/emissions nondominance omits service, risk preferences and unmodeled costs; it is not a recommendation or global optimum.",
    "Exact numerator/denominator pairs are authoritative. Decimal previews are rounded; null fill rate means zero expected demand, not missing data.",
]


def ratio(value):
    with localcontext(Context(prec=100, rounding=ROUND_HALF_EVEN)):
        decimal = Decimal(value.numerator) / Decimal(value.denominator)
        rounded = decimal.quantize(Decimal("0.000000000001"))
        if value and not rounded:
            display = format(decimal, ".6E")
        else:
            display = format(rounded, "f").rstrip("0").rstrip(".")
            if display in ("", "-0"):
                display = "0"
    return {"numerator": str(value.numerator), "denominator": str(value.denominator), "decimal": display}


def _encode(value):
    if isinstance(value, Fraction):
        return ratio(value)
    if isinstance(value, dict):
        return {key: _encode(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_encode(item) for item in value]
    return value


def build_report(raw):
    scenario = parse_input(raw)
    result = evaluate(scenario)
    currency = scenario["currency"]
    units = {key: "units per supplied period" for key in
             ("order_quantity", "demand_units", "expected_demand_units", "sold_units", "discarded_units", "unmet_units")}
    units.update({key: f"{currency} per supplied period" for key in
                  ("revenue", "purchase_cost", "disposal_cost", "gross_margin")})
    units.update({"discarded_mass_kg": "kg per supplied period",
                  "production_kg_co2e": "kg CO2e per supplied period",
                  "disposal_kg_co2e": "kg CO2e per supplied period",
                  "total_kg_co2e": "kg CO2e per supplied period",
                  "weight": "relative integer weight",
                  "probability": "fraction of supplied total weight",
                  "stockout_probability": "fraction of supplied total weight",
                  "fill_rate": "expected sold units / expected demand units"})
    return {"report_schema_version": 1,
            "tool": {"name": "perishable-inventory-lab", "version": __version__},
            "source": {"sha256": sha256(raw).hexdigest(), "bytes": len(raw),
                       "encoding": "UTF-8", "text": raw.decode("utf-8")},
            "units": units, "limitations": list(LIMITATIONS),
            "result": _encode(result)}


def json_bytes(report):
    return _bounded((json.dumps(report, ensure_ascii=True, allow_nan=False, indent=2) + "\n").encode("utf-8"))


def _bounded(data):
    if len(data) > MAX_REPORT_BYTES:
        raise InputError(f"Rendered report exceeds {MAX_REPORT_BYTES} bytes.")
    return data


def _number(value):
    if value is None:
        return "not defined (zero expected demand)"
    if isinstance(value, dict):
        exact = value["numerator"] if value["denominator"] == "1" else value["numerator"] + "/" + value["denominator"]
        return f"{exact} [decimal preview {value['decimal']}]"
    return str(value)


def text_bytes(report):
    """Full evidence in text as well as JSON; quote user-supplied labels safely."""
    result = report["result"]
    source = report["source"]
    quote = lambda value: json.dumps(value, ensure_ascii=True)
    lines = [f"Perishable Inventory Lab {__version__}",
             "Scenario: " + quote(result["input"]["name"]),
             "Input kind (self-declared): " + result["input"]["kind"],
             "Period: " + quote(result["input"]["period"]),
             "Currency: " + quote(result["input"]["currency"]),
             "Price basis: " + quote(result["input"]["price_basis"]),
             "Provenance (self-declared): " + quote(result["input"]["provenance"]),
             "Assumptions (decimal strings; units in input schema): " + quote(result["input"]["assumptions"]),
             f"Source SHA-256: {source['sha256']} ({source['bytes']} bytes)",
             "Expected demand: " + _number(result["expected_demand_units"]),
             "Total relative weight: " + str(result["total_weight"]),
             "Maximum expected margin among supplied quantities: " + str(result["max_expected_margin_order_quantities"]),
             "Margin/emissions nondominated supplied quantities: " + str(result["nondominated_order_quantities"])]
    for row in result["quantities"]:
        lines += ["", f"ORDER {row['order_quantity']}", "Expected outcomes:"]
        for key, value in row["expectations"].items():
            lines.append(f"  {key}: {_number(value)} | {report['units'][key]}")
        lines += ["  stockout_probability: " + _number(row["stockout_probability"]),
                  "  fill_rate: " + _number(row["fill_rate"]), "Demand-case ledger:"]
        for case in row["cases"]:
            lines.append("  Case " + quote(case["label"]))
            for key, value in case.items():
                if key != "label":
                    lines.append(f"    {key}: {_number(value)} | {report['units'][key]}")
    lines += ["", "Scope and interpretation:"] + ["- " + item for item in report["limitations"]]
    lines += ["", "Original UTF-8 input (JSON-escaped string; decode to restore exact bytes):", quote(source["text"])]
    return _bounded(("\n".join(lines) + "\n").encode("utf-8"))
