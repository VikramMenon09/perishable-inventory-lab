# Model and interpretation

The model concerns one product, one supplied selling period and a single order placed before demand is realized. Demand case weights are positive integers; divide each by their sum to get exact scenario probabilities. They are not automatically observed frequencies, estimated probabilities or future forecasts. Repeated demand amounts remain distinct labeled cases, with all their supplied weight.

For order quantity `Q` and a case with demand `D`:

```text
sold = min(Q, D)
discarded = max(Q - D, 0)
unmet = max(D - Q, 0)
revenue = selling_price * sold
purchase_cost = purchase_cost_per_unit * Q
disposal_cost = disposal_cost_per_unit * discarded
modeled_gross_margin = revenue - purchase_cost - disposal_cost
discarded_mass_kg = unit_mass_kg * discarded
production_kg_co2e = production_factor_per_ordered_unit * Q
disposal_kg_co2e = disposal_factor_per_discarded_unit * discarded
total_kg_co2e = production_kg_co2e + disposal_kg_co2e
```

Every expected outcome is `sum(weight * outcome) / sum(weight)`. Expected demand is calculated the same way. Stockout probability is the fraction of total weight with `D > Q`; equality is not a stockout. Fill rate is **expected sold / expected demand**, not an average of per-case fill fractions. It is `null` when expected demand is zero. Counts in individual cases are integers; expectations may be fractional.

Purchasing emissions include every ordered unit once, including units ultimately discarded. Disposal emissions are additional and apply only to discarded units. To avoid double counting, supplied production and disposal factors must cover compatible, non-overlapping stages. The toolkit cannot establish that compatibility or empirical accuracy. Other lifecycle stages are excluded unless the user explicitly includes them in these factors. Zero factors are accepted declared assumptions; they are not inferred missing values.

The `gross_margin` field is the model's revenue less all period purchases and disposal charges. It is not an audited accounting subtotal or net profit. All remaining inventory is discarded. There is no salvage, resale, donation, carryover, ordering delay, capacity constraint, backorder, stockout goodwill charge, fixed overhead, tax, financing, carbon charge, changing price or behavioral demand response. Demand stays fixed across supplied order candidates. More stock may improve service and also increase modeled emissions; no welfare or causal conclusion follows.

## Comparisons and exact arithmetic

The maximum-margin list contains all supplied quantities tied for the largest exact expected margin. A candidate is nondominated on margin/emissions if no other supplied candidate has at least as much expected margin and no more expected total emissions, with a strict improvement on one axis. Equal outcome pairs remain tied. Both lists retain candidate input order. Neither search considers unsupplied quantities, service requirements, risk preferences or unmodeled costs. It does not recommend an order or establish a global optimum.

Fractions derived from bounded decimal strings and integer weights retain exact numerators and denominators. There is no binary floating-point arithmetic or hidden rounding in ranking. Decimal previews in reports use half-even rounding to 12 fractional places, or scientific notation when that would hide a nonzero value. The exact ratio remains authoritative.

## Independently worked case

For the README's original hypothetical example at `Q=3`, the low-demand case sells 2 and discards 1: revenue 10, purchases 6, disposal 0.5, margin 3.5, waste 0.3 kg and emissions 3.1 kg CO2e. The higher-demand case sells 3, discards 0 and leaves 1 unmet: revenue 15, purchases 6, margin 9 and emissions 3 kg CO2e. Weights 1 and 2 give expected margin `(3.5 + 2*9)/3 = 43/6`, discarded mass `0.3/3 = 1/10` kg and emissions `(3.1+2*3)/3 = 91/30` kg CO2e. Stockout probability is 2/3; fill rate is `(8/3)/(10/3)=4/5`. All inputs are invented for arithmetic transparency.

## Primary reference and reuse

David E. Bell's *Incorporating the Customer's Perspective into the Newsvendor Problem* (Harvard Business School, 16 October 2001), [introduction and discussion of stockouts versus filled demand](https://www.hbs.edu/ris/Publication%20Files/02-024_0521fb21-dee9-4eeb-b257-5dd3a8688a07.pdf), describes ordering before uncertain single-period demand and distinguishes the probability of a stockout from the share of demand filled. The PDF title differs from its indexed search label; the title here follows the document itself. Checked 5 December 2026.

That reference provides background only. This implementation enumerates caller-supplied discrete cases and does not implement Bell's endogenous demand extension or critical-fractile policy. The equations and examples here are original accounting derivations; no paper text, charts, code or dataset is redistributed. The project's MIT license covers its own code and examples, not the linked paper. No primary source validates the bundled hypothetical costs, weights or emissions factors.
