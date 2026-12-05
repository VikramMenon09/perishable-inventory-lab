"""Exact one-period inventory accounting for explicitly supplied scenarios.

All unsold units are discarded. Demand weights define a discrete scenario,
not an estimated forecast. Comparisons apply only to supplied order quantities.
"""

from fractions import Fraction

from .input import validate_input


_METRICS = (
    "sold_units",
    "discarded_units",
    "unmet_units",
    "revenue",
    "purchase_cost",
    "disposal_cost",
    "gross_margin",
    "discarded_mass_kg",
    "production_kg_co2e",
    "disposal_kg_co2e",
    "total_kg_co2e",
)


def _case(order_quantity, demand_case, factors, total_weight):
    demand = demand_case["demand_units"]
    sold = min(order_quantity, demand)
    discarded = max(order_quantity - demand, 0)
    unmet = max(demand - order_quantity, 0)
    revenue = factors["selling_price"] * sold
    purchase = factors["purchase_cost"] * order_quantity
    disposal = factors["disposal_cost"] * discarded
    production_emissions = factors["production_kg_co2e_per_unit"] * order_quantity
    disposal_emissions = factors["disposal_kg_co2e_per_unit"] * discarded
    return {
        "label": demand_case["label"],
        "demand_units": demand,
        "weight": demand_case["weight"],
        "probability": Fraction(demand_case["weight"], total_weight),
        "sold_units": sold,
        "discarded_units": discarded,
        "unmet_units": unmet,
        "revenue": revenue,
        "purchase_cost": purchase,
        "disposal_cost": disposal,
        "gross_margin": revenue - purchase - disposal,
        "discarded_mass_kg": factors["unit_mass_kg"] * discarded,
        "production_kg_co2e": production_emissions,
        "disposal_kg_co2e": disposal_emissions,
        "total_kg_co2e": production_emissions + disposal_emissions,
    }


def _dominates(first, second):
    """Weak improvement in both axes and strict improvement in at least one."""
    first_margin = first["expectations"]["gross_margin"]
    second_margin = second["expectations"]["gross_margin"]
    first_emissions = first["expectations"]["total_kg_co2e"]
    second_emissions = second["expectations"]["total_kg_co2e"]
    return (
        first_margin >= second_margin
        and first_emissions <= second_emissions
        and (first_margin > second_margin or first_emissions < second_emissions)
    )


def evaluate(scenario):
    """Return exact ledgers and expectations from a validated input snapshot.

    The public entry point validates and copies even direct Python inputs.
    Money, emissions, expectations and probabilities are ``Fraction`` values;
    physical per-case counts, weights and order quantities remain integers.
    ``fill_rate`` is the ratio of expected sold units to expected demand, not
    the mean of per-case fractions, and is ``None`` only for zero demand.

    Both comparison lists preserve input order and retain exact ties. A
    nondominated candidate has no supplied alternative with at least as much
    expected margin and no more total modeled emissions, with a strict
    improvement on either axis. No global optimum, policy, risk preference
    or practical recommendation is inferred.
    """
    normalized = validate_input(scenario)
    factors = {
        key: Fraction(value) for key, value in normalized["assumptions"].items()
    }
    total_weight = sum(case["weight"] for case in normalized["demand_cases"])
    expected_demand = Fraction(
        sum(case["demand_units"] * case["weight"]
            for case in normalized["demand_cases"]),
        total_weight,
    )
    quantities = []
    for order_quantity in normalized["order_quantities"]:
        cases = [
            _case(order_quantity, demand_case, factors, total_weight)
            for demand_case in normalized["demand_cases"]
        ]
        expectations = {
            metric: sum(
                (case[metric] * case["probability"] for case in cases),
                Fraction(0),
            )
            for metric in _METRICS
        }
        stockout_probability = Fraction(
            sum(case["weight"] for case in cases if case["unmet_units"] > 0),
            total_weight,
        )
        quantities.append({
            "order_quantity": order_quantity,
            "expectations": expectations,
            "stockout_probability": stockout_probability,
            "fill_rate": (
                expectations["sold_units"] / expected_demand
                if expected_demand != 0 else None
            ),
            "cases": cases,
        })

    maximum_margin = max(row["expectations"]["gross_margin"] for row in quantities)
    return {
        "input": normalized,
        "total_weight": total_weight,
        "expected_demand_units": expected_demand,
        "quantities": quantities,
        "max_expected_margin_order_quantities": [
            row["order_quantity"] for row in quantities
            if row["expectations"]["gross_margin"] == maximum_margin
        ],
        "nondominated_order_quantities": [
            row["order_quantity"] for row in quantities
            if not any(_dominates(other, row) for other in quantities)
        ],
    }
