
# Data Sources, Methodology and Limitations

## Data Sources
1. Olist, [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), version 2.
2. Olist, [Marketing Funnel by Olist](https://www.kaggle.com/datasets/olistbr/marketing-funnel-olist), version 2.

Both Kaggle listings identify the source data as licensed under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). Attribute both datasets to Olist and link to their Kaggle listings and this license. This independent portfolio analysis is not endorsed by Olist or Kaggle.

## Data Relationships
- Marketing leads join to closed deals using mql_id.
- Closed deals join to ecommerce sellers using seller_id.
- Sellers join to order items using seller_id.
- Order items join to orders using order_id.

## Observed Coverage
- 8,000 qualified leads
- 842 closed deals
- 380 closed deals linked to ecommerce sellers
- 376 linked sellers with delivered orders in the initial audit, without applying the post-win purchase-date filter

Not all closed deals are represented in the ecommerce transaction dataset.

## Analytical Methodology
The SQL model joins marketing-qualified leads to closed deals using `mql_id`, then joins won sellers to seller records, order items, and orders. It builds one `seller_outcomes` row per lead and aggregates results by acquisition source in `acquisition_by_source`.

Post-win outcomes count only orders with `delivered` status and purchase timestamps on or after the recorded won dates. The model sums order-item prices and computes lead-to-win percentages from closed deals and qualified leads. These joined tables and aggregates are derived data, not original Olist tables; item value is not platform revenue or profit.

The original CSVs remain separate inputs. The derived DuckDB database is built locally from the five required CSVs and is not required in the repository.

Results are observational and cannot establish causal marketing impact.

## Important Restrictions
- Do not invent missing advertising expenditure.
- Do not report CAC or ROAS without the required inputs.
- Do not treat seller item value as platform revenue.
- Do not interpret historical results as future forecasts.
- Do not invent source documents or citations.
- If the evidence does not support a question, explicitly explain what is missing.

## Portfolio Disclosure
This application is an independent educational portfolio case study.

Underlying transaction and funnel records come from the public Olist datasets. Analytical documentation and executive interpretations are independently created for the project and are not official Olist publications.
