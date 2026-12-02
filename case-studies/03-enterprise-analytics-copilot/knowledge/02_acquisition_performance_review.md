
# Seller Acquisition Performance Review

## Data Context
Historical Olist public ecommerce and marketing funnel datasets.

This document is a portfolio case-study analysis, not an official Olist company report.

## Executive Summary
The dataset contains 8,000 qualified leads and 842 closed deals.

Of those closed deals, 380 link to sellers in the ecommerce dataset.

Organic Search generated the highest number of closed deals.

## Acquisition Performance

| Acquisition Source | Qualified Leads | Closed Deals | Lead-to-Win Rate |
|---|---:|---:|---:|
| Organic Search | 2296 | 271 | 11.80% |
| Paid Search | 1586 | 195 | 12.30% |
| Unknown | 1159 | 193 | 16.65% |
| Social | 1350 | 75 | 5.56% |
| Direct Traffic | 499 | 56 | 11.22% |
| Referral | 284 | 24 | 8.45% |
| Email | 493 | 15 | 3.04% |
| Display | 118 | 6 | 5.08% |

## Key Findings

### Organic Search
Organic Search generated 271 closed deals, the highest absolute number among acquisition sources.

### Paid Search
Paid Search generated 195 closed deals and recorded a 12.30% lead-to-win rate.

Without advertising spend data, its cost efficiency cannot be established.

### Unknown Acquisition Sources
The Unknown group recorded 193 closed deals and a 16.65% lead-to-win rate.

This group combines missing and unknown origin values. Its size creates an attribution-quality concern.

### Social
Social generated 1,350 qualified leads but only 75 closed deals, representing a 5.56% lead-to-win rate.

Further funnel investigation would be needed to establish why its observed conversion rate is lower.

## Recommended Investigations
1. Investigate missing and unknown lead attribution.
2. Compare lead quality and sales progression across acquisition sources.
3. Examine seller outcomes after closed-won dates.
4. Avoid budget reallocation recommendations without verified spend and incrementality evidence.

## Source
Derived from the Olist public datasets using:
- seller_outcomes
- acquisition_by_source
- sql/acquisition_performance.sql
