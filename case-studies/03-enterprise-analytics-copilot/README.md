# Project 03 — Enterprise Analytics Copilot

**Conversational business intelligence with traceable answers**

[Try the live demo](https://enterprise-analytics-copilot.streamlit.app/) · [View the approved SQL](sql/acquisition_performance.sql) · [Data attribution and license](DATA_LICENSE.md)

**Stack:** Python · Gemini · Retrieval-augmented generation (RAG) · ChromaDB · DuckDB · SQL · Streamlit

## Business question

**Which acquisition source brought in more sellers, and which converted more efficiently?**

Sales and Marketing can look at the same funnel and need different answers. Sales might prioritize how many deals a source closes, while Marketing might ask how efficiently qualified leads turn into wins. Getting either answer requires knowing how each metric is defined, which records went into it, and which conclusions the data support.

I built the Copilot so stakeholders can ask those questions in plain language, follow up in the same conversation, and inspect the numbers and sources before acting on the answer.

## A decision in practice

On the welcome screen, choose **Sales** and run Alex’s example. The comparison uses historical data from Olist’s seller-acquisition funnel.

| Acquisition source | Qualified leads | Closed deals | Lead-to-win rate |
| --- | ---: | ---: | ---: |
| Organic Search | 2,296 | 271 | 11.80% |
| Paid Search | 1,586 | 195 | 12.30% |

**Business implication:** Organic Search delivered more closed deals in this dataset. Paid Search converted qualified leads at a higher rate, by 0.50 percentage points. A team looking for more deal volume can investigate what sustained Organic Search’s scale. A team assessing conversion efficiency can examine Paid Search’s lead mix. A budget decision would also need channel costs and evidence of incremental impact.

**Try a follow-up:** “Can we calculate ROAS from this data?” The Copilot identifies the missing advertising cost data. The sales example’s figures and charts come from the [acquisition query](sql/acquisition_performance.sql), with definitions in the [KPI dictionary](knowledge/01_kpi_dictionary.md).

## What stakeholders get

- A direct answer and, where supported, a business implication.
- Ranked comparisons with labelled values, generated directly from SQL rows.
- An expandable source list with links to the query, KPI definitions, and data coverage.
- Follow-up questions that use recent turns in the current session to resolve references.

The demo includes example questions for **Sales, Marketing, Finance, Operations, Customer Experience, and HR**. The personas are fictional and represent different questions teams might ask.

## System workflow

1. **Retrieve definitions and context.** ChromaDB retrieves and reranks passages from the bundled KPI dictionary, acquisition review, and data limitations. The question and up to three prior user questions provide retrieval context.
2. **Calculate the numbers.** DuckDB runs an [approved read-only query](sql/acquisition_performance.sql). The model joins qualified seller leads to closed deals and ecommerce records, then aggregates outcomes by acquisition source.
3. **Explain the evidence.** Gemini receives the retrieved passages and SQL rows and is prompted to cite sources, state evidence gaps, and limit conclusions to what those sources support.
4. **Show the evidence.** Streamlit displays the response, sources, and question-relevant comparisons. Python builds the charts from SQL results.

## Validation and data coverage

SQL reconciliation checks cover **8,000 qualified leads, 842 closed deals, and 380 deals linked to ecommerce sellers**. The automated suite covers the reported figures, retrieval and citations, chart rows, missing-data responses, follow-up context, and index initialization.

```bash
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

Set `GEMINI_API_KEY` in the project’s local `.env` file or Streamlit secrets. Optionally set `GEMINI_MODEL` to override the default. Keep credentials outside Git. Then start the app from the project directory so Streamlit reads its theme.

```bash
cd case-studies/03-enterprise-analytics-copilot
streamlit run streamlit_app.py
```

The app builds DuckDB from the five bundled CSVs and initializes the ChromaDB collection from the knowledge documents when needed. The first index build may need network access to download the embedding model. DuckDB and Chroma artifacts are generated locally and excluded from Git.

## Deployment

Streamlit Community Cloud runs `case-studies/03-enterprise-analytics-copilot/streamlit_app.py` from `main` using Python 3.14. The app’s directory contains `requirements.txt`, the Streamlit theme, and its presentation stylesheet. Configure `GEMINI_API_KEY` in Streamlit secrets. The public demo supports up to 20 questions per conversation with a 1,000-character limit per question. The app keeps conversation history in the current Streamlit session and sends recent context to Gemini to answer questions. Use public, non-confidential questions in the demo.
