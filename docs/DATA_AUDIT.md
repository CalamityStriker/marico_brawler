# Synthetic data audit

**Scope:** the six CSV tables supplied with the candidate challenge. All names, quantities, prices, contact identifiers and inventory values are synthetic and illustrative—not Marico operational data.

## Observed source shape

| Table | Rows | Key / relationship |
|---|---:|---|
| Retailer_Master | 100 | 100 unique `Retailer_ID` values; 10 distributor mappings |
| Product_Master | 20 | 20 unique `SKU_ID` values |
| Purchase_History | 1,000 | 100 retailers × 10 retailer-SKU lines |
| Distributor_Inventory | 200 | 10 distributors × 20 SKUs, one row per pair |
| Retailer_Preferences | 100 | One row per retailer |
| Call_Scenarios | 19 | `CS01` through `CS19` |

The brief / workbook README states 100 inventory rows and 20 scenarios. The actual supplied CSVs contain 200 inventory rows and 19 scenarios. The 200-row inventory is a complete 10 × 20 distributor/SKU matrix, so this implementation retains the full source matrix. No twentieth scenario or missing inventory record was fabricated.

## Integrity checks

The application validates required columns and non-null values, unique primary keys, retailer/SKU foreign keys, retailer-to-distributor inventory coverage, negative stock, billing price not exceeding MRP, and status consistency for zero-stock rows. All checks pass on the provided files.

| Inventory state | Rows |
|---|---:|
| Available | 141 |
| Low stock | 43 |
| Out of stock | 16 |
| **Total** | **200** |

Every inventory row has `Last_Updated = 2026-11-20`. As of the prototype analysis date (2026-11-27), this is a seven-day-old snapshot. The UI labels it as a snapshot; production must apply a freshness threshold and obtain live stock before committing orders.

## Retailer and calling profile

- 100 outlets across 20 cities and 15 states.
- 97 outlets are not source-flagged DNC; 3 are source-flagged DNC and cannot be called in the prototype.
- Preferred languages: Hindi 30, Tamil 15, Gujarati 10, Marathi 10, Telugu 10, Kannada 5, Malayalam 5, Bengali 5, Odia 5 and Assamese 5.
- Preferred windows: 17:00–19:00 (40), 12:00–14:00 (29), 15:00–17:00 (19), 10:00–12:00 (12).
- Retailer segments: Medium 49, Low 23, High 16 and Rural/Semi-urban 12.

## Replenishment signal and estimated value

A purchase-history line is marked due when:

`Days_Since_Last_Order >= 0.8 × Purchase_Frequency_Days`

This identifies 806 of 1,000 lines (80.6%); all 100 outlets have at least one due line. The 0.8 multiplier is an explicit prioritisation assumption. It does **not** prove that stock is low at the retailer: the dataset does not contain retailer on-hand inventory, sell-through or shelf-level counts.

The illustrative monthly value estimate is:

`Average_Monthly_Quantity_Units × Distributor_Billing_Price_INR`

Across the 1,000 history rows, this equals 11,058 units and ₹1,918,060 of estimated monthly distributor-billing value, or ₹19,180.60 per retailer on average. This is a derived run-rate proxy—not an actual order book, sales forecast, revenue or incremental opportunity.

| Brand | Estimated monthly billing value | Mix |
|---|---:|---:|
| Saffola | ₹1,004,220 | 52.4% |
| Parachute | ₹504,632 | 26.3% |
| Set Wet | ₹145,224 | 7.6% |
| Nihar | ₹137,312 | 7.2% |
| Livon | ₹126,672 | 6.6% |

Top SKU run-rate signals:

| SKU | Product | Estimated monthly billing value |
|---|---|---:|
| P007 | Saffola Gold 5 litre | ₹396,880 |
| P003 | Parachute Coconut Oil 1 litre | ₹209,920 |
| P010 | Saffola Oats 1 kg | ₹165,480 |
| P020 | Saffola Peanut Butter 340g | ₹118,200 |
| P001 | Parachute Coconut Oil 500ml | ₹97,856 |

## Interpretation boundaries

The product catalogue contains MRP and distributor billing price. The latter is used for illustrative order value; MRP is reference information. The README defines Saffola Gold as 1-litre sellable packs (so 10 litres = 10 units). No unit-per-box mapping is supplied, so box quantities require clarification. No credit limit, promotion approval, retailer inventory, delivery date, order minimum, or real-time inventory API is present. These are explicit gaps, not inferred values.
