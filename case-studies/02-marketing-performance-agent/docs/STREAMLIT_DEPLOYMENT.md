# Flavie — Streamlit Community Cloud deployment

Project 02 is a recruiter-facing synthetic-data demonstration. Public Demo Mode has no Gemini, BigQuery or Google-authentication requirement. The private local Live Mode remains available separately. This guide prepares publication; it does not authorize a commit, push or deployment.

## Exact application configuration

| Setting | Value |
| --- | --- |
| Repository | `malahkhai/analytics-ai-portfolio` |
| Branch | `main` |
| Main file path | `case-studies/02-marketing-performance-agent/streamlit_app.py` |
| Python | `3.14` (audited locally on Python 3.14.2) |
| Requirements | `case-studies/02-marketing-performance-agent/requirements.txt` |
| Secrets | None; leave empty for the public demo |
| Mode | Default `demo` when `FLAVIE_MODE` is unset |
| Custom build/start command | None |
| App URL | Choose/record only during actual deployment; currently unverified |

Create a new app for Project 02. Do not change Project 01's entrypoint, settings, requirements or secrets. Community Cloud discovers requirements beside the selected entrypoint. The existing requirement `streamlit>=1.55,<2` supports the stateful tabs and `.open` behavior used by the working app; SDK package installation does not enable Live Mode or require public credentials.

## Required deployment package

Paths below are relative to `case-studies/02-marketing-performance-agent/`:

- `streamlit_app.py`, `requirements.txt`, and its imported `src/` modules.
- `data/campaigns.csv` — 30 records.
- `data/campaign_daily.csv` — 5,400 records.
- `data/crm_leads.csv` — 4,808 records.
- `data/crm_opportunities.csv` — 844 records.
- `artifacts/response_calibration.json` — 30 campaign fits; the packaged copy matches the validated local output.
- Seven files in `artifacts/flavie_snapshots/`: `executive_overview.json`, `campaign_paid_search.json`, `campaign_paid_social.json`, `campaign_retail_media.json`, `campaign_affiliate.json`, `campaign_programmatic_display.json`, and `campaign_online_video.json`.

All seven snapshots must load against the current evidence and pass schema/numerical validation. Online Video is analyst-authored and evidence-checked; the other six are human-reviewed Gemini assessments. No unapproved draft is a public snapshot.

**Packaging gate:** check that the selected Git commit includes the artifacts, helper modules, stylesheet and four CSV datasets. The application prefers `artifacts/response_calibration.json`; the ignored local `outputs/` fallback is not required by deployment. Do not regenerate or alter validated data/model artifacts during publication.

## Mode and secret behavior

- Demo Mode is the default. Historical assessments are loaded from snapshots; current budget explanations are computed dynamically in Python from saved scenario results. Neither path calls Gemini.
- Private Live Mode requires an explicit `FLAVIE_MODE=live` process environment setting and either a private Gemini API key or the existing Vertex AI/ADC configuration. Do not add those credentials to the public demo.
- Local `.env` files are not automatically read by the app. Do not assume local credentials transfer to Community Cloud.
- Missing/stale historical snapshots produce an informative evidence fallback; they must not trigger live generation.
- `.env`, `.streamlit/secrets.toml`, development `outputs/`, unapproved drafts, virtual environments and caches are ignored. Review the staged file list before publishing; never use `git add .` for the whole portfolio because Project 01 has an unrelated local SQL modification.

## Verification before approval

From this case-study directory, with the existing virtual environment active:

```bash
python -m py_compile streamlit_app.py
python -m unittest discover -s tests -q
git diff --check
```

Then launch from the repository root to confirm nested paths:

```bash
FLAVIE_MODE=demo case-studies/02-marketing-performance-agent/.venv/bin/python \
  -m streamlit run case-studies/02-marketing-performance-agent/streamlit_app.py
```

Check the overview, all six channel selections, and the Budget Simulator with no credentials configured. Save the default €50,000 Scenario A, compare saved scenarios, verify the dynamic Python assessment, and download an Excel result. Check that a horizon beyond one month cannot run comparisons. Do not invoke live snapshot-generation or data-calibration commands as part of public deployment.

## Publish only after owner approval

The current branch is `main`. From the portfolio root, after approval:

```bash
git status --short
git add -- README.md case-studies/02-marketing-performance-agent/
git diff --cached --stat
git diff --cached --check
git diff --cached --name-only
# Confirm no Project 01 files, credentials or local outputs are staged.
git commit -m "Finalize Flavie demo deployment and portfolio documentation"
git push origin main
```

These commands include Project 02's existing functional changes and its packaged artifacts, not just documentation. Review the full staged diff before committing. Do not stage Project 01's SQL change.

After the approved push, sign into [Streamlit Community Cloud](https://share.streamlit.io), create the Project 02 app using the exact configuration above, and wait for the build. Check all three views, all six historical assessments, budget scenario comparison and Excel download. Only after successful verification should the actual public URL be added to both READMEs in a separately reviewed change. There is no required external README-updater script.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Missing calibration or CSV | Confirm the required files are in the published Git commit, not only the local filesystem or ignored `outputs/` |
| No saved assessment / outdated snapshot | Verify all seven snapshot files and their evidence fingerprints; do not bypass validation or enable Gemini |
| Missing Python module | Confirm Cloud selected Project 02's adjacent requirements file rather than Project 01's dependencies |
| `st.tabs` argument/`.open` errors | Confirm Streamlit 1.55 or later is installed from the correct requirements file |
| Scenario comparison disabled | Save current valid inputs; use a one-month horizon, eligible channels, and allocations within the shared budget and supported capacities |
| Local Live Mode not configured | Configure private process environment/ADC locally; public Demo Mode needs no such setup |

References: [Cloud deployment and Python selection](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy), [Dependency discovery](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies), [Nested file organization](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/file-organization), [Stateful tabs](https://docs.streamlit.io/develop/api-reference/layout/st.tabs).
