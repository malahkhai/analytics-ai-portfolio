
# Enterprise Analytics — KPI Dictionary

## Business Context
The Olist dataset describes an ecommerce marketplace and its seller acquisition funnel.

Marketing-qualified leads (MQLs) represent prospective sellers, not ecommerce shoppers.

## Core KPIs

### Qualified Leads
Count of unique mql_id records in the marketing-qualified leads dataset.

### Closed Deals
Qualified leads matched to the closed deals dataset using mql_id.

### Lead-to-Win Rate
Closed Deals / Qualified Leads × 100.

This is an observed historical funnel ratio, not a causal measure of marketing effectiveness.

### Linked Ecommerce Sellers
Closed deals whose seller_id matches the ecommerce sellers dataset.

### Post-Win Delivered Orders
Distinct delivered orders from linked sellers where the purchase timestamp is on or after the recorded won_date.

### Post-Win Delivered Item Value (BRL)
Sum of order-item prices for qualifying post-win delivered orders.

This is merchandise item value in Brazilian reais, not platform revenue, marketing-attributed incremental revenue, or profit.

## Reporting Rules
- Use BRL for financial values.
- Never interpret lead origin as proof of causal attribution.
- Do not calculate CAC or ROAS without advertising spend.
- Distinguish all closed deals from deals linked to ecommerce sellers.
- Distinguish delivered item value from company revenue.
- Cite source tables and analytical queries when reporting results.
