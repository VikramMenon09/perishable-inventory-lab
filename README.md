# Perishable Inventory Lab

Compare order quantities for one perishable product under explicitly weighted demand scenarios. See expected sales, unsold goods, unmet demand, modeled margin and scoped emissions together. Every report retains a full demand-case ledger, exact rational results and the original input bytes with a SHA-256 hash.

This is an offline research and teaching tool. The bundled bakery example is entirely **hypothetical**: prices, demand weights, mass and emissions factors are invented arithmetic inputs. Results are conditional on the supplied scenarios, not forecasts or recommendations.

## Install and run

Requires Python 3.11+ on macOS or Linux. The installed toolkit has no runtime dependencies, account or network requirement. Installation may retrieve the setuptools build dependency.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install .
perishable-inventory compare examples/bakery.json --format text
perishable-inventory compare examples/bakery.json --format json --output bakery-report.json
```

The equivalent module command is `python -m perishable_inventory_lab`. `--output` creates a new file and refuses every existing target, including symlinks. Omitting it writes to standard output. Input is a regular UTF-8 JSON file of at most 1,000,000 bytes. Nothing in source metadata is fetched or executed.

## Read the example

In the original bakery example, demand is 2 units with relative weight 1 and 4 units with weight 2. One unit sells for $5, costs $2 to purchase and costs $0.50 to discard. All unsold units are discarded at the end of the one-day scenario. Production contributes 1 kg CO2e per ordered unit; disposal contributes 0.1 kg CO2e per discarded unit. These are hypothetical factors, not measurements.

| Order | Expected sold | Expected discarded | Expected unmet | Modeled margin · USD | Total modeled kg CO2e |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 0 | 0 | 10/3 | 0 | 0 |
| 2 | 2 | 0 | 4/3 | 6 | 2 |
| 3 | 8/3 | 1/3 | 2/3 | 43/6 | 91/30 |
| 4 | 10/3 | 2/3 | 0 | 25/3 | 61/15 |
| 5 | 10/3 | 5/3 | 0 | 35/6 | 31/6 |

Order 4 has the highest expected margin **among these five candidates**. Orders 0, 2, 3 and 4 are nondominated when considering only expected margin and total modeled emissions. Ordering 0 also leaves all demand unmet: these labels do not choose a business or environmental policy. All ties are retained in input order.

See [the model and limitations](docs/MODEL.md), [input and report formats](docs/FORMAT.md), [verification](docs/VERIFICATION.md) and [roadmap](docs/ROADMAP.md). New users should copy the example and document the scope and provenance of every changed factor.

## Develop

```sh
python -m unittest discover -s tests -v
python -m compileall -q perishable_inventory_lab scripts tests
python -m pip install .
python -I scripts/check_installed.py
```

Calculation, input validation, evidence formatting and file publication are separate modules. Contributions should include an independently worked example, units, source/reuse scope, meaningful tests and an installed CLI check. Preserve original input tokens and distinguish zero, unavailable and missing information.

MIT licensed. Copyright 2026 Vikram Menon. Built with accurately credited Codex assistance and independently cross-checked with the authenticated Claude CLI; see the verification guide for its actual scope.
