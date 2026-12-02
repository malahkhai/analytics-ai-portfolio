# Project 03 — Enterprise Analytics Copilot

**Conversational business intelligence with traceable answers**

[Try the guided demo](https://enterprise-analytics-copilot.streamlit.app/) · [View the approved SQL](sql/acquisition_performance.sql) · [Data attribution and license](DATA_LICENSE.md)

**Public demo:** Python · DuckDB · SQL · Streamlit

**Optional local workflow:** Gemini · Retrieval-augmented generation (RAG) · ChromaDB

## Business question

**Which acquisition source brought in more sellers, and which converted more efficiently?**

Sales and Marketing can look at the same funnel and need different answers. Sales might prioritize how many deals a source closes, while Marketing might ask how efficiently qualified leads turn into wins. Getting either answer requires knowing how each metric is defined, which records went into it, and which conclusions the data support.

I built the Copilot so stakeholders can ask those questions in plain language, follow up in the same conversation, and inspect the numbers and sources before acting on the answer.

## A decision in practice

On the welcome screen, run the **Sales** example or choose another stakeholder perspective. The comparison uses historical data from Olist’s seller-acquisition funnel.

| Acquisition source | Qualified leads | Closed deals | Lead-to-win rate |
| --- | ---: | ---: | ---: |
| Organic Search | 2,296 | 271 | 11.80% |
| Paid Search | 1,586 | 195 | 12.30% |

**Business implication:** Organic Search delivered more closed deals in this dataset. Paid Search converted qualified leads at a higher rate, by 0.50 percentage points. A team looking for more deal volume can investigate what sustained Organic Search’s scale. A team assessing conversion efficiency can examine Paid Search’s lead mix. A budget decision would also need channel costs and evidence of incremental impact.

**Try a follow-up:** “Can we calculate ROAS from this data?” The demo explains that the historical data lacks advertising costs. The sales example’s figures and charts come from the [acquisition query](sql/acquisition_performance.sql), with definitions in the [KPI dictionary](knowledge/01_kpi_dictionary.md).

## Public walkthrough

The **Sales** and **Marketing** examples are available on the welcome screen. The other stakeholder perspectives cover Finance, Operations, Customer Experience, and HR. Each question plays back a saved response, with SQL-backed charts and source links where relevant. The public chat accepts example questions and a small set of supported follow-ups, including the Paid Search lead count and missing-data questions.

The app runs without a Gemini key. Supported answers are saved in [`scripts/demo_answers.py`](scripts/demo_answers.py). Questions are handled in the current Streamlit session. The public demo makes no model calls.

## Optional local Gemini workflow

1. **Retrieve definitions and context.** ChromaDB retrieves and reranks passages from the bundled KPI dictionary, acquisition review, and data limitations.
2. **Calculate the numbers.** DuckDB runs an [approved read-only query](sql/acquisition_performance.sql). The model joins qualified seller leads to closed deals and ecommerce records, then aggregates outcomes by acquisition source.
3. **Explain the evidence.** Gemini receives the retrieved passages and SQL rows and is prompted to cite sources, state evidence gaps, and limit conclusions to what those sources support.

## Validation and data coverage

SQL reconciliation checks cover **8,000 qualified leads, 842 closed deals, and 380 deals linked to ecommerce sellers**. The automated suite covers the saved walkthroughs and their SQL figures, chart values, missing-data responses, and the optional Gemini workflow’s retrieval and citations.

```bash
python -m pip install -r case-studies/03-enterprise-analytics-copilot/requirements-live.txt
python -m unittest discover -s case-studies/03-enterprise-analytics-copilot/tests -v
```

The two historical, anonymized source datasets are the [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) and [Marketing Funnel by Olist](https://www.kaggle.com/datasets/olistbr/marketing-funnel-olist), both version 2 and listed under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). The [data license notice](DATA_LICENSE.md) documents the joins, derived metrics, and attribution for this independent educational demo. Application code has no explicit reuse license.

The results describe historical acquisition outcomes. Advertising costs and workforce records are absent. Delivered post-win item value is merchandise value in BRL, separate from platform revenue or profit. See the [data coverage and limitations](knowledge/03_data_sources_and_limitations.md) for details.

## Run locally

From the repository root, use Python 3.14 and install the project’s pinned dependencies.

```bash
python3.14 -m venv .venv
source .venv/bin/activate
python -m pip install -r case-studies/03-enterprise-analytics-copilot/requirements.txt
```

Start Streamlit from the project directory so it reads the project theme.

```bash
cd case-studies/03-enterprise-analytics-copilot
streamlit run streamlit_app.py
```

The app builds DuckDB from the five bundled CSVs when needed. Streamlit Community Cloud runs this same entry point from `main` using Python 3.14 and `requirements.txt`. No app secret is needed for the hosted walkthrough.

To run the optional Gemini CLI locally, install `requirements-live.txt` from the project directory and set `GEMINI_API_KEY` in a local `.env` file. Keep credentials outside Git. The first ChromaDB index build may need network access to download the embedding model.

```bash
python -m pip install -r requirements-live.txt
python scripts/rag_answer.py "Which acquisition source closed the most deals?"
```
