# Project 03 — Data Attribution and License

## Original datasets

The application uses these Olist datasets, both listed on Kaggle under **Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International (CC BY-NC-SA 4.0)**:

1. Olist, [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), version 2.
2. Olist, [Marketing Funnel by Olist](https://www.kaggle.com/datasets/olistbr/marketing-funnel-olist), version 2.

License text: [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/).

**Attribution:** “Data from Olist, *Brazilian E-Commerce Public Dataset by Olist* and *Marketing Funnel by Olist*, Kaggle dataset versions 2; licensed under CC BY-NC-SA 4.0.”

The datasets are historical and anonymized as described on their Kaggle pages. This is an independent portfolio case study and is not affiliated with or endorsed by Olist or Kaggle.

## Derived analytical material

The project creates and displays adaptations and derived material from the licensed datasets. These should be treated as subject to the applicable CC BY-NC-SA 4.0 terms, including attribution, non-commercial use, and share-alike when shared.

The transformations include:

- Cleaning lead-origin values by trimming whitespace and labeling missing or blank origins as `unknown`.
- Joining marketing-qualified leads to closed deals by `mql_id`.
- Joining won sellers to seller records by `seller_id`, then joining order items and orders by `seller_id` and `order_id`.
- Parsing won dates, purchase timestamps, and item prices for analysis.
- Building `seller_outcomes`, with one row per marketing-qualified lead, and `acquisition_by_source`, aggregated by lead origin.
- Counting only delivered orders purchased on or after the recorded won date; summing their order-item prices; and calculating lead-to-win percentages from closed deals and qualified leads.
- Independently authoring the KPI dictionary, source-and-limitations note, and acquisition performance review. The review includes figures derived from the source datasets.
- Generating local ChromaDB vector embeddings and a retrieval index from the knowledge documents, including the derived analysis. These generated artifacts are not original Olist files and are not needed in Git; treat them as derived material if distributed.

The item-price sum is **delivered item value**, not platform revenue, profit, or causal marketing ROI. The data are observational and do not establish that an acquisition source caused a seller outcome.

## Intended use and application code

This is a **free, independent educational portfolio demonstration**. No paid access or commercial service is offered. The stated use is non-commercial; any change to the purpose or distribution should be checked against the license terms.

The CC BY-NC-SA 4.0 data license does not license the application's source code. No code license is specified for this repository; code reuse permissions are separate from the dataset license. No repository-wide `LICENSE` file is created by this notice.
