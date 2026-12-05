"""Strict, bounded scenario inputs; provenance labels are declarations, not verification."""

from copy import deepcopy
from datetime import datetime
from fractions import Fraction
import json
import re
from urllib.parse import urlsplit


MAX_INPUT_BYTES = 1_000_000
MAX_CASES = 100
MAX_QUANTITIES = 100
MAX_UNITS = 1_000_000
MAX_WEIGHT = 1_000_000
MAX_FACTOR = 1_000_000_000_000
ASSUMPTION_KEYS = (
    "selling_price",
    "purchase_cost",
    "disposal_cost",
    "unit_mass_kg",
    "production_kg_co2e_per_unit",
    "disposal_kg_co2e_per_unit",
)
ROOT_KEYS = (
    "schema_version", "name", "kind", "period", "currency", "price_basis",
    "provenance", "assumptions", "demand_cases", "order_quantities",
)
DECIMAL_PATTERN = re.compile(r"[0-9]+(?:\.[0-9]{1,18})?\Z")
TIMESTAMP_PATTERN = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
    r"(?:\.[0-9]{1,6})?(?:Z|[+-][0-9]{2}:[0-9]{2})\Z"
)


class InputError(ValueError):
    """A scenario cannot be interpreted under the declared schema."""


def _object(value, keys, path):
    if type(value) is not dict:
        raise InputError(f"{path} must be an object.")
    if set(value) != set(keys):
        missing = sorted(set(keys) - set(value))
        # Invalid direct-call keys need not be comparable with strings.
        unknown = sorted(repr(key) for key in set(value) - set(keys))
        detail = []
        if missing:
            detail.append("missing " + ", ".join(missing))
        if unknown:
            detail.append("unknown " + ", ".join(unknown))
        raise InputError(f"{path} has invalid fields: {'; '.join(detail)}.")


def _text(value, maximum, path, *, notes=False):
    if type(value) is not str or len(value) > maximum:
        raise InputError(f"{path} must be a string of at most {maximum} characters.")
    if not notes and not value.strip():
        raise InputError(f"{path} must not be blank.")
    allowed = "\n\r\t" if notes else ""
    if any((ord(char) < 32 or 127 <= ord(char) <= 159) and char not in allowed
           for char in value):
        raise InputError(f"{path} contains an unsupported control character.")
    # Lone surrogate code points cannot survive an ordinary UTF-8 report.
    if any(0xD800 <= ord(char) <= 0xDFFF for char in value):
        raise InputError(f"{path} contains an invalid Unicode surrogate.")
    if not notes and any(char in value for char in ("\u2028", "\u2029")):
        raise InputError(f"{path} must be a single line.")


def _integer(value, minimum, maximum, path):
    if type(value) is not int or not minimum <= value <= maximum:
        raise InputError(f"{path} must be an integer between {minimum} and {maximum}.")


def _factor(value, path):
    if type(value) is not str or len(value) > 100 or not DECIMAL_PATTERN.fullmatch(value):
        raise InputError(
            f"{path} must be an unsigned decimal string with at most 18 fractional "
            "digits and 100 characters; exponent notation is not accepted."
        )
    if Fraction(value) > MAX_FACTOR:
        raise InputError(f"{path} must be no greater than {MAX_FACTOR}.")


def _source_url(value, path):
    _text(value, 1000, path)
    if any(char.isspace() for char in value):
        raise InputError(f"{path} must not contain whitespace.")
    try:
        parsed = urlsplit(value)
        port = parsed.port
        valid = (
            parsed.scheme in ("http", "https")
            and bool(parsed.hostname)
            and parsed.username is None
            and parsed.password is None
            and (port is None or 1 <= port <= 65535)
        )
    except ValueError:
        valid = False
    if not valid:
        raise InputError(f"{path} must be an absolute HTTP(S) URL without credentials.")


def _timestamp(value, path):
    if value is None:
        return
    if type(value) is not str or not TIMESTAMP_PATTERN.fullmatch(value):
        raise InputError(f"{path} must be null or a full ISO timestamp with an explicit timezone.")
    if value[-1] != "Z" and (int(value[-5:-3]) > 23 or int(value[-2:]) > 59):
        raise InputError(f"{path} has an invalid timezone offset.")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise InputError(f"{path} is not a valid timestamp.") from exc
    if parsed.utcoffset() is None:
        raise InputError(f"{path} requires an explicit timezone.")


def validate_input(value):
    """Validate a JSON-shaped scenario and return an independent input snapshot.

    No fields are inferred, rounded, fetched or silently dropped. Decimal
    strings, supplied order and provenance text survive unchanged. The
    observed/mixed provenance requirement checks presence and syntax only.
    """
    _object(value, ROOT_KEYS, "scenario")
    _integer(value["schema_version"], 1, 1, "schema_version")
    _text(value["name"], 120, "name")
    if type(value["kind"]) is not str or value["kind"] not in ("hypothetical", "observed", "mixed"):
        raise InputError("kind must be hypothetical, observed or mixed.")
    _text(value["period"], 120, "period")
    if type(value["currency"]) is not str or not re.fullmatch(r"[A-Z]{3}", value["currency"]):
        raise InputError("currency must be a three-uppercase-letter currency label.")
    _text(value["price_basis"], 200, "price_basis")

    provenance = value["provenance"]
    _object(provenance, ("label", "notes", "source_urls", "retrieved_at"), "provenance")
    _text(provenance["label"], 200, "provenance.label")
    _text(provenance["notes"], 2000, "provenance.notes", notes=True)
    urls = provenance["source_urls"]
    if type(urls) is not list or len(urls) > 20:
        raise InputError("provenance.source_urls must be a list of at most 20 URLs.")
    for index, url in enumerate(urls):
        _source_url(url, f"provenance.source_urls[{index}]")
    _timestamp(provenance["retrieved_at"], "provenance.retrieved_at")
    if value["kind"] in ("observed", "mixed") and (not urls or provenance["retrieved_at"] is None):
        raise InputError("observed and mixed inputs require source URLs and a retrieval timestamp; these remain unverified declarations.")

    assumptions = value["assumptions"]
    _object(assumptions, ASSUMPTION_KEYS, "assumptions")
    for key in ASSUMPTION_KEYS:
        _factor(assumptions[key], f"assumptions.{key}")

    cases = value["demand_cases"]
    if type(cases) is not list or not 1 <= len(cases) <= MAX_CASES:
        raise InputError(f"demand_cases must contain between 1 and {MAX_CASES} cases.")
    labels = set()
    for index, case in enumerate(cases):
        path = f"demand_cases[{index}]"
        _object(case, ("label", "demand_units", "weight"), path)
        _text(case["label"], 120, path + ".label")
        if case["label"] in labels:
            raise InputError("demand case labels must be unique.")
        labels.add(case["label"])
        _integer(case["demand_units"], 0, MAX_UNITS, path + ".demand_units")
        _integer(case["weight"], 1, MAX_WEIGHT, path + ".weight")

    quantities = value["order_quantities"]
    if type(quantities) is not list or not 1 <= len(quantities) <= MAX_QUANTITIES:
        raise InputError(f"order_quantities must contain between 1 and {MAX_QUANTITIES} values.")
    for index, quantity in enumerate(quantities):
        _integer(quantity, 0, MAX_UNITS, f"order_quantities[{index}]")
    if len(set(quantities)) != len(quantities):
        raise InputError("order_quantities must be unique.")
    return deepcopy(value)


def _unique_object(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise InputError(f"Duplicate JSON key: {key!r}.")
        value[key] = item
    return value


def _json_integer(token):
    if len(token) > 16:
        raise InputError("A JSON integer token exceeds the supported input bounds.")
    return int(token)


def _reject_json_number(token):
    raise InputError("JSON floating-point and nonfinite numbers are not accepted; assumptions use decimal strings.")


def parse_input(raw):
    """Read bounded strict UTF-8 JSON, rejecting duplicate keys and non-integers."""
    if type(raw) is not bytes:
        raise InputError("Scenario input must be UTF-8 bytes.")
    if len(raw) > MAX_INPUT_BYTES:
        raise InputError(f"Scenario input exceeds {MAX_INPUT_BYTES} bytes.")
    try:
        text = raw.decode("utf-8")
        value = json.loads(
            text, object_pairs_hook=_unique_object, parse_int=_json_integer,
            parse_float=_reject_json_number, parse_constant=_reject_json_number,
        )
    except InputError:
        raise
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError, ValueError) as exc:
        raise InputError("Scenario input must be well-formed, bounded UTF-8 JSON.") from exc
    return validate_input(value)
