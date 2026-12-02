import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import chart_evidence
import knowledge_search
from rag_answer import (
    answer_question,
    build_retrieval_query,
    format_conversation_context,
    format_retrieved_sources,
    retrieve_passages,
)
from sql_evidence import get_acquisition_evidence


class FakeCollection:
    def __init__(self, documents, metadatas):
        self.documents = documents
        self.metadatas = metadatas
        self.query_texts = None

    def count(self):
        return len(self.documents)

    def query(self, query_texts, n_results):
        self.query_texts = query_texts
        return {
            "documents": [self.documents[:n_results]],
            "metadatas": [self.metadatas[:n_results]],
        }


class EvidencePipelineTests(unittest.TestCase):
    def test_retrieval_preserves_source_metadata_and_sql_citation_path(self):
        collection = FakeCollection(
            [
                "Email has few closed deals.",
                "Paid Search has a 12.30% lead-to-win rate.",
                "Organic Search generated the most closed deals.",
            ],
            [
                {"source": "03_data_sources_and_limitations.md", "section": "Email"},
                {"source": "02_acquisition_performance_review.md", "section": "Paid Search"},
                {"source": "02_acquisition_performance_review.md", "section": "Organic Search"},
            ],
        )

        passages = retrieve_passages(
            "Compare Organic Search and Paid Search closed deals.",
            collection,
        )

        self.assertEqual(passages[0]["section"], "Organic Search")
        self.assertIn("02_acquisition_performance_review.md", passages[0]["source"])
        source_list = format_retrieved_sources(passages)
        self.assertIn("[1] 02_acquisition_performance_review.md — Organic Search", source_list)
        self.assertIn("[SQL1] sql/acquisition_performance.sql", source_list)

    def test_sql_results_match_reconciled_historical_values(self):
        rows = json.loads(get_acquisition_evidence())["rows"]
        organic = next(row for row in rows if row["acquisition_source"] == "organic_search")
        paid = next(row for row in rows if row["acquisition_source"] == "paid_search")

        self.assertEqual((organic["qualified_leads"], organic["closed_deals"]), (2296, 271))
        self.assertEqual(organic["lead_to_win_rate_pct"], 11.8)
        self.assertEqual((paid["qualified_leads"], paid["closed_deals"]), (1586, 195))
        self.assertEqual(paid["lead_to_win_rate_pct"], 12.3)
        self.assertEqual(organic["delivered_item_value_after_win_brl"], "204509.79")

    def test_chart_rows_are_filtered_and_derived_from_sql_values(self):
        charts = chart_evidence.build_charts(
            "Compare Organic Search and Paid Search closed deals and conversion rate."
        )

        deals = next(chart for chart in charts if chart["metric"] == "closed_deals")
        self.assertEqual(
            deals["rows"],
            [
                {"Channel": "Organic Search", "Closed deals": 271.0},
                {"Channel": "Paid Search", "Closed deals": 195.0},
            ],
        )
        self.assertEqual(deals["source"], "sql/acquisition_performance.sql")

    def test_chart_labels_keep_sql_values_and_percentage_units(self):
        charts = chart_evidence.build_charts(
            "Compare Organic Search and Paid Search closed deals and lead-to-win rate."
        )
        labels = [
            [row["label"] for row in chart_evidence.chart_spec(chart)["data"]["values"]]
            for chart in charts
        ]
        self.assertEqual(labels, [["271", "195"], ["12.30%", "11.80%"]])

    def test_non_numeric_question_does_not_get_an_unrelated_chart(self):
        with patch.object(chart_evidence, "get_acquisition_evidence") as sql:
            self.assertEqual(chart_evidence.build_charts("What does the data cover?"), [])
        sql.assert_not_called()

    def test_known_unsupported_questions_do_not_call_gemini(self):
        self.assertIn("do not include advertising", answer_question("Can we calculate ROAS?"))
        self.assertIn("no employee or workforce records", answer_question("What is staff headcount?"))

    def test_follow_up_reuses_only_current_session_question_context(self):
        history = [
            {"role": "user", "content": "Compare Organic Search and Paid Search."},
            {"role": "assistant", "content": "Paid Search had the higher rate."},
        ]
        self.assertIn(
            "Compare Organic Search and Paid Search.",
            build_retrieval_query("What about the second one?", history),
        )
        self.assertIn("Assistant: Paid Search had the higher rate.", format_conversation_context(history))

        collection = FakeCollection(
            ["Paid Search has a 12.30% lead-to-win rate.", "Email has a 3.04% rate."],
            [
                {"source": "02_acquisition_performance_review.md", "section": "Paid Search"},
                {"source": "02_acquisition_performance_review.md", "section": "Email"},
            ],
        )
        retrieve_passages("What about the second one?", collection, history)
        self.assertIn("Paid Search", collection.query_texts[0])

    def test_missing_knowledge_index_is_built_before_access(self):
        collection = FakeCollection(["evidence"], [{"source": "k.md", "section": "KPI"}])

        class FakeClient:
            def list_collections(self):
                return []

            def get_collection(self, name):
                self.assert_collection_name = name
                return collection

        client = FakeClient()
        with (
            patch.object(knowledge_search.chromadb, "PersistentClient", return_value=client),
            patch.object(knowledge_search, "build_index") as build_index,
        ):
            result = knowledge_search.get_collection()

        build_index.assert_called_once_with()
        self.assertIs(result, collection)


if __name__ == "__main__":
    unittest.main()
