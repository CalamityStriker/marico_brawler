# Synthetic data audit

**Scope:** the six CSV tables supplied with the candidate challenge. All names, quantities, prices, contacts and stock values are fictional and illustrative; they are not Marico operational data.

## Observed source shape

| Table | Rows | Key / relationship |
|---|---:|---|
| Retailer_Master | 100 | 100 unique retailer IDs; 10 distributor mappings |
| Product_Master | 20 | 20 unique SKU IDs, including pack, selling unit, billing price and MOQ |
| Purchase_History | 1,000 | 100 retailers × 10 retailer-SKU lines |
| Distributor_Inventory | 200 | 10 distributors × 20 SKUs; one row per pair |
| Retailer_Preferences | 100 | One row per retailer |
| Call_Scenarios | 19 | CS01–CS19 |

The brief/README states 100 inventory rows and 20 scenarios. The supplied CSVs actually contain 200 inventory rows and 19 scenario rows. The inventory is a complete 10 × 20 matrix; it is preserved as supplied. No twentieth scenario or missing inventory value was fabricated.

## Integrity checks

The loader validates required fields, non-null values, primary-key uniqueness, retailer/SKU foreign keys, exact distributor/SKU matrix coverage, nonnegative stock, positive prices/MOQ, billing price not above MRP, and stock-status consistency.

| Inventory status | Rows |
|---|---:|
| Available | 141 |
| Low stock | 43 |
| Out of stock | 16 |
| **Total** | **200** |

Every row is dated **2026-11-20**. On 2026-11-28 the latest snapshot is **8 days old**. The prototype's operational freshness SLA is 3 days; this source is therefore stale for live order use. Demo flow displays the date/age and preserves the provenance on the order record, but production must refresh from live ATP and reserve stock at commit.

## Retailer profile

- 100 outlets across 20 cities and 15 states.
- 97 source-not-DNC outlets; 3 source DNC outlets.
- Language mix: Hindi 30, Tamil 15, Gujarati 10, Marathi 10, Telugu 10, Kannada 5, Malayalam 5, Bengali 5, Odia 5 and Assamese 5.
- Calling windows: 17:00–19:00 (40), 12:00–14:00 (29), 15:00–17:00 (19), 10:00–12:00 (12).

## Replenishment and orderability

A history line is marked due when:

`Days_Since_Last_Order >= 0.8 × Purchase_Frequency_Days`

This yields 806/1,000 due lines (80.6%). It does not establish retailer on-hand stock because no outlet inventory or sell-through is provided. The mapped distributor has stock at or above MOQ for 740 of these 806 lines (91.8%); 66 lines are currently not orderable from the supplied snapshot.

The illustrative monthly value proxy is:

`Average_Monthly_Quantity_Units × Distributor_Billing_Price_INR`

Across the 1,000 rows this equals 11,058 units and ₹1,918,060 estimated monthly distributor-billing value. This is not actual sales, revenue, an order book or incremental opportunity.

## Interpretation boundaries

The README defines Saffola Gold 1-litre packs, so 10 litres = 10 units. No box-to-piece ratio, retailer inventory, approved promotional offers, credit limit, delivery commitment, live stock reservation or actual OMS state is supplied. The agent asks rather than guessing when these are needed.
