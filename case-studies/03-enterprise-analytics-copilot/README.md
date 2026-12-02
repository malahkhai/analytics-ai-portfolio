# Project 03 — Enterprise Analytics Copilot

**Status:** Free, independent educational Streamlit demonstration

**[Data attribution and license notice](DATA_LICENSE.md)**

An evidence-grounded analytics assistant for fictional Sales, Marketing, Finance, Operations, Customer Experience, and HR stakeholders. It answers questions from a small knowledge base and approved DuckDB SQL, then shows source references and SQL-derived charts in the conversation.

## Business problem

Stakeholders need quick answers from operational and marketing data, but generic chat models can invent metrics, blur observed results with causal claims, or conceal where a number came from. This demo demonstrates a constrained alternative: define the available evidence, use SQL for metrics, retrieve documented methodology, and state when the data cannot answer.

## Architecture and RAG pipeline

1. **Knowledge documents:** Three Markdown files in `knowledge/` define KPIs, summarize findings, and document source limitations.
2. **ChromaDB:** `scripts/knowledge_search.py` splits those documents into overlapping word chunks and stores source filename and section metadata. On first use, the app builds a missing or empty index from the bundled Markdown files. The generated index is local/ephemeral and is not required in Git.
3. **Contextual retrieval:** The current question and up to three prior user questions from the current Streamlit session form the retrieval query. Up to three passages are reranked by exact topic matches. Earlier turns are passed to Gemini only to resolve short references; they are explicitly not factual evidence.
4. **DuckDB evidence:** `scripts/sql_evidence.py` runs the fixed query in `sql/acquisition_performance.sql` against `data/processed/olist_analytics.duckdb`. If the ignored database is missing, it is rebuilt from the required raw CSVs by `scripts/build_analytics.py`.
5. **Gemini answer:** The server sends the question, bounded current-session context, retrieved passages, and verified SQL rows to Gemini. The prompt requires source citations, prohibits invented figures and causal claims, and says to identify evidence gaps.
6. **Presentation:** SQL-backed charts use query results directly. The answer's displayed source list maps `[1]`, `[2]`, and `[3]` to knowledge-document sections and `[SQL1]` to `sql/acquisition_performance.sql`.

The app does not add accounts, store conversation history, export reports, or create share links. Conversation messages live only in `st.session_state` and are sent to Gemini as context for the current request.

## Olist data sources and licensing

Both official Kaggle dataset listings currently identify **CC BY-NC-SA 4.0**:

- Olist, [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), version 2.
- Olist, [Marketing Funnel by Olist](https://www.kaggle.com/datasets/olistbr/marketing-funnel-olist), version 2.
- License text: [Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International](https://creativecommons.org/licenses/by-nc-sa/4.0/).

**Attribution for this demo:** “Data from Olist, *Brazilian E-Commerce Public Dataset by Olist* and *Marketing Funnel by Olist*, Kaggle dataset versions 2; licensed under CC BY-NC-SA 4.0.” The source links and license are also shown in the app sidebar. This project is an independent portfolio analysis and is not affiliated with or endorsed by Olist or Kaggle.

### Derived data and transformations

The app does not require the prebuilt DuckDB file. On first SQL use, `scripts/build_analytics.py` reads five original CSVs, joins marketing-qualified leads to closed deals by `mql_id`, then joins won sellers to seller records, order items, and orders. It creates a one-row-per-lead `seller_outcomes` table, filters post-win outcomes to delivered orders purchased on or after `won_date`, sums item prices, and aggregates the results by lead origin into `acquisition_by_source`. The approved SQL query calculates lead-to-win percentages and returns the chart/answer rows. These joined and aggregated tables and reported metrics are derived data, not original Olist tables; the app discloses the transformations and does not treat item value as platform revenue.

The Chroma index is generated from this project's Markdown knowledge documents rather than from raw CSVs; the analysis review and index include Olist-derived facts. Treat the review, index, and any distributed extracts as derived material subject to the same license review. The database and vector index are rebuilt locally and should not be staged.

### Application-code license

The Olist data license applies to the source datasets and relevant adaptations; it does **not** license this application's source code. No code `LICENSE` file is present in this repository, so the application code has no explicit reuse license. Do not infer that it is CC BY-NC-SA. Add a separate code license only if you intend to grant code-reuse permissions.

### Intended use

This is a free, independent educational portfolio demonstration. No paid access or commercial service is offered. Attribution and transformation disclosures are provided here, in [DATA_LICENSE.md](DATA_LICENSE.md), and in the app sidebar. Keep the CC BY-NC-SA 4.0 attribution and share-alike terms with any distributed adaptations; reassess the license terms if the purpose or distribution changes.

All records are historical and anonymized as described by the source pages. Marketing-funnel records describe prospective sellers, not ecommerce shoppers.

## SQL analytical model

`scripts/build_analytics.py` reads five source tables and builds:

- `seller_outcomes`: one row per marketing-qualified lead, joined to closed deals, sellers, order items, and orders. It counts only delivered orders purchased on or after the recorded won date.
- `acquisition_by_source`: aggregates qualified leads, closed deals, lead-to-win rate inputs, linked sellers, post-win delivered-order counts, and post-win delivered item value by acquisition origin.

The build asserts 8,000 leads, 842 closed deals, and 380 deals linked to ecommerce sellers. The approved query returns acquisition-source rows ordered by closed deals. The dashboard does not use arbitrary user-written SQL.

**Example historical results:** Organic Search had 2,296 qualified leads, 271 closed deals, and an 11.80% lead-to-win rate; Paid Search had 1,586 leads, 195 deals, and a 12.30% rate. These are descriptive funnel comparisons, not evidence that a channel caused the outcomes. Post-win item value is merchandise value in BRL, not Olist revenue, profit, or marketing-attributed value.

## Example stakeholder questions

- **Sales:** Compare Organic Search and Paid Search. Which generated more closed deals and which had the higher lead-to-win rate?
- **Marketing:** Which acquisition sources generated the most closed deals, and how do their conversion rates compare?
- **Finance:** Can we calculate ROAS or customer acquisition cost from the available Olist data?
- **Operations:** Which acquisition sources have the most sellers with delivered orders after their won dates?
- **Customer Experience:** What can we confidently conclude about post-win seller performance, and what are the main limitations?
- **HR:** Can these datasets answer questions about employee headcount or staff retention?

Known unsupported asks about advertising costs and employee/workforce records receive a deterministic explanation rather than a Gemini-generated estimate.

## Evaluation results

The focused automated suite has six tests covering:

- Retrieval ranking, knowledge-document source metadata, and the `[SQL1]` source path.
- Reconciled SQL values for Organic Search and Paid Search, including the BRL measure.
- Chart filtering, ordering, and values derived from the SQL output.
- Unsupported ROAS and headcount questions.
- Follow-up retrieval using only earlier user turns and assistant responses in the current session.
- Building a missing Chroma collection from the local knowledge base.

The SQL build also contains reconciliation assertions for the 8,000 / 842 / 380 lead, deal, and linked-seller totals. Run the exact suite and current results with:

```bash
python -m unittest discover -s case-studies/03-enterprise-analytics-copilot/tests -v
```

These are deterministic data-contract and behavior tests, not a human-rated answer-quality benchmark. Live Gemini quality and deployment latency have not been independently evaluated.

## Known limitations and safeguards

- No advertising-cost data means no ROAS, CAC, or cost-efficiency result. No employee data means no workforce answer.
- Funnel source attribution is observational. The data do not establish channel incrementality or causal marketing impact.
- The item-value metric is not company revenue or profit; dates and coverage are inherited from the historical sources.
- Chroma uses its default embedding function. Creating the index for the first time may download its embedding model; the deployment needs outbound network access.
- Gemini calls are made server-side. The API key must be supplied as a secret; questions, recent session context, retrieved text, and SQL evidence are sent to Google's Gemini service. Do not submit confidential or personal information.
- The demo caps a question at 1,000 characters and a browser session at 20 questions. These are basic per-session safeguards, not authentication or abuse-proof global rate limits; a public deployment owner must monitor and cap Gemini usage at the provider level.
- Conversations are not stored by the app, but Streamlit hosting, browser infrastructure, and the Gemini provider have their own operational policies.
- Fictional personas do not authenticate or authorize users.

## Installation and local run

Use Python **3.14** (the project was inspected in a Python 3.14.2 environment). Install the project's pinned runtime dependencies:

```bash
python3.14 -m venv .venv
source .venv/bin/activate
python -m pip install -r case-studies/03-enterprise-analytics-copilot/requirements.txt
```

Create `case-studies/03-enterprise-analytics-copilot/.env` locally, never commit it, and add:

```dotenv
GEMINI_API_KEY="your-key"
# Optional:
GEMINI_MODEL="gemini-3.8-flash"
```

Run the app from the repository root:

```bash
streamlit run case-studies/03-enterprise-analytics-copilot/streamlit_app.py
```

The DuckDB database is built automatically on the first SQL-backed question if it is absent. The Chroma collection is built automatically on the first retrieval if it is absent or empty. To prepare either artifact manually:

```bash
python case-studies/03-enterprise-analytics-copilot/scripts/build_analytics.py
python case-studies/03-enterprise-analytics-copilot/scripts/knowledge_search.py --build
```

The runtime data files must be present in their documented `data/raw/` paths. Generated DuckDB and Chroma files are ignored by Git and can be rebuilt from the raw CSVs and Markdown.

## Deployment input files

Only these five original CSVs are required to rebuild the SQL database:

- `data/raw/Marketing_Funnel_Olist/olist_marketing_qualified_leads_dataset.csv`
- `data/raw/Marketing_Funnel_Olist/olist_closed_deals_dataset.csv`
- `data/raw/Ecommerce_PublicDataset_Olist/olist_sellers_dataset.csv`
- `data/raw/Ecommerce_PublicDataset_Olist/olist_order_items_dataset.csv`
- `data/raw/Ecommerce_PublicDataset_Olist/olist_orders_dataset.csv`

Do not stage the other six raw CSVs: the application and builder do not read them. Do not stage derived `data/processed/olist_analytics.duckdb` or `artifacts/chroma/`; both are generated from the five CSVs and the three `knowledge/*.md` files, respectively. The knowledge Markdown, SQL, runtime scripts, app, `requirements.txt`, Streamlit config, tests, and README are project files rather than original Olist CSVs.

## Streamlit Community Cloud publishing steps

The two source datasets and derived analytical material are documented under CC BY-NC-SA 4.0 in [DATA_LICENSE.md](DATA_LICENSE.md). Preserve its attribution and license notices when publishing the free educational demonstration.

1. After license review, run this from the repository root on branch `main`. It stages the portfolio changes plus only the Project 03 runtime files, focused tests, documentation, and five required CSVs. Do not use `git add .`; Projects 01 and 02 have unrelated worktree changes.

   ```bash
   git add -- .gitignore README.md \
     case-studies/03-enterprise-analytics-copilot/.streamlit/config.toml \
     case-studies/03-enterprise-analytics-copilot/DATA_LICENSE.md \
     case-studies/03-enterprise-analytics-copilot/README.md \
     case-studies/03-enterprise-analytics-copilot/requirements.txt \
     case-studies/03-enterprise-analytics-copilot/streamlit_app.py \
     case-studies/03-enterprise-analytics-copilot/knowledge/01_kpi_dictionary.md \
     case-studies/03-enterprise-analytics-copilot/knowledge/02_acquisition_performance_review.md \
     case-studies/03-enterprise-analytics-copilot/knowledge/03_data_sources_and_limitations.md \
     case-studies/03-enterprise-analytics-copilot/scripts/build_analytics.py \
     case-studies/03-enterprise-analytics-copilot/scripts/chart_evidence.py \
     case-studies/03-enterprise-analytics-copilot/scripts/knowledge_search.py \
     case-studies/03-enterprise-analytics-copilot/scripts/rag_answer.py \
     case-studies/03-enterprise-analytics-copilot/scripts/sql_evidence.py \
     case-studies/03-enterprise-analytics-copilot/sql/acquisition_performance.sql \
     case-studies/03-enterprise-analytics-copilot/tests/test_evidence_pipeline.py \
     case-studies/03-enterprise-analytics-copilot/data/raw/Marketing_Funnel_Olist/olist_marketing_qualified_leads_dataset.csv \
     case-studies/03-enterprise-analytics-copilot/data/raw/Marketing_Funnel_Olist/olist_closed_deals_dataset.csv \
     case-studies/03-enterprise-analytics-copilot/data/raw/Ecommerce_PublicDataset_Olist/olist_sellers_dataset.csv \
     case-studies/03-enterprise-analytics-copilot/data/raw/Ecommerce_PublicDataset_Olist/olist_order_items_dataset.csv \
     case-studies/03-enterprise-analytics-copilot/data/raw/Ecommerce_PublicDataset_Olist/olist_orders_dataset.csv
   git diff --cached --check
   git diff --cached --name-only
   git diff --cached --stat
   ```

   Confirm the staged names include `DATA_LICENSE.md` and no `.env`, `.streamlit/secrets.toml`, DuckDB database, Chroma index, six unused raw CSVs, or `scripts/audit_olist.py`.
2. After reviewing the staged diff and rerunning tests, manually commit and push:

   ```bash
   git commit -m "Finalize Project 03 public demo"
   git push origin main
   ```

   No commit, push, or deployment is performed by this guide.
3. In [Streamlit Community Cloud](https://share.streamlit.io/), choose **Create app**, then select repository `malahkhai/analytics-ai-portfolio`, branch `main`, and entrypoint `case-studies/03-enterprise-analytics-copilot/streamlit_app.py`. The dependency file is beside the entrypoint.
4. In **Advanced settings**, choose Python 3.14 and set the secret:

   ```toml
   GEMINI_API_KEY = "your-key"
   # Optional:
   GEMINI_MODEL = "gemini-3.8-flash"
   ```

5. Deploy from the Streamlit interface. Confirm that the app can build its local DuckDB and Chroma artifacts on first use, test SQL citations/charts and unsupported questions, then monitor Gemini usage and errors in the provider and Streamlit dashboards.

The app has no separate database service. Cloud rebuilds generated artifacts from the checked-in source files; first-use RAG initialization requires outbound access to the default embedding model.
