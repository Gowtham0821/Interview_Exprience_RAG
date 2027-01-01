"""Exercise orchestration independently of Flask."""
import json
import unittest
from contextlib import ExitStack
from unittest.mock import patch

import httpx
import requests

from backend.agents import cloud
from backend.pipeline import PipelineProviderError, run_pipeline

QUESTION = "Compare coding topics across years at FixtureCo."
PRIVATE_TEXT = "Private fixture: the candidate reported graph traversal."
PRIVATE_SOURCE = "private/fixture.pdf"
PARSED = {
    "status": "ready", "intent": "year_analysis", "companies": ["FixtureCo"],
    "years": [], "roles": [], "topics": ["coding"], "comparison_dimensions": ["year"],
    "relative_period": None, "requires_prediction": False,
}
CLAIM = {"text": "The candidate reported graph traversal.", "source_ids": ["S1"]}


def as_reply(parsed):
    return {"message": {"content": json.dumps(parsed)}}


def review(supported):
    return as_reply({
        "reviews": [{"supported": supported, "relevant": True, "contradicts": False}],
        "missing_information": [],
    })


def retrieve_fixture(plan):
    groups = []
    for index, task in enumerate(plan["retrieval_tasks"]):
        chunks = []
        if index == 0:
            chunks.append({"id": "one", "text": PRIVATE_TEXT, "metadata": {
                "source": PRIVATE_SOURCE, "year": task["year"], "page_number": 1,
            }, "distance": 0.1})
        groups.append(task | {"chunks": chunks})
    return {"retrieval_results": groups}


class OrchestrationTests(unittest.TestCase):
    def setUp(self):
        patches = ExitStack()
        self.addCleanup(patches.close)
        patches.enter_context(patch("backend.pipeline.indexed_catalog", return_value={"year": ["2001", "2002"]}))
        self.retrieve = patches.enter_context(
            patch("backend.pipeline.execute_retrieval_plan", side_effect=retrieve_fixture)
        )
        self.http = patches.enter_context(patch.object(cloud.requests, "post"))
        self.http.side_effect = [self.cloud_reply(PARSED), self.cloud_reply({"search_queries": ["coding"]})]
        patches.enter_context(patch.dict("os.environ", {"NVIDIA_API_KEY": "fixture-key"}))
        self.ollama = patches.enter_context(patch("backend.local.client.chat"))
        self.ollama.side_effect = [as_reply({"claims": [CLAIM]}), review(True)]

    @staticmethod
    def cloud_reply(data):
        response = requests.Response()
        response.status_code = 200
        response.encoding = "utf-8"
        response._content = json.dumps({"choices": [{"message": {"content": json.dumps(data)}}]}).encode()
        return response

    def test_success_tracks_state_and_limits_cloud_payloads(self):
        state = run_pipeline(QUESTION)
        self.assertEqual(state["original_query"], QUESTION)
        self.assertEqual(state["understanding"]["intent"], "year_analysis")
        self.assertEqual(state["understanding"]["companies"], ["FixtureCo"])
        self.assertEqual(len(state["retrieval_plan"]["retrieval_tasks"]), 2)
        self.assertEqual(state["retrieved_documents"]["retrieval_results"][0]["chunks"][0]["text"], PRIVATE_TEXT)
        self.assertEqual(state["generated_answer"], [CLAIM])
        self.assertTrue(state["validation_results"]["passed"])
        self.assertEqual(state["retry_count"], 0)
        self.assertEqual(state["final_response"]["claims"], [CLAIM])
        self.assertEqual(self.http.call_count, 2)
        for call in self.http.call_args_list:
            sent = json.dumps(call.kwargs["json"])
            for local_only in (PRIVATE_TEXT, PRIVATE_SOURCE, "2001", "2002"):
                self.assertNotIn(local_only, sent)
        for call in self.ollama.call_args_list:
            self.assertIn(PRIVATE_TEXT, call.kwargs["messages"][1]["content"])

    def test_empty_retrieval_never_calls_ollama(self):
        self.retrieve.side_effect = lambda plan: {"retrieval_results": [
            task | {"chunks": []} for task in plan["retrieval_tasks"]
        ]}
        state = run_pipeline(QUESTION)
        self.assertEqual(state["final_response"]["status"], "insufficient_evidence")
        self.assertNotIn("generated_answer", state)
        self.ollama.assert_not_called()

    def test_missing_metadata_keeps_evidence_without_fabricating_fields(self):
        def missing_metadata(plan):
            result = retrieve_fixture(plan)
            result["retrieval_results"][0]["chunks"][0]["metadata"] = {}
            return result

        self.retrieve.side_effect = missing_metadata
        source = run_pipeline(QUESTION)["final_response"]["sources"][0]
        self.assertEqual(source["excerpt"], PRIVATE_TEXT)
        self.assertIsNone(source["source"])
        self.assertIsNone(source["page_number"])

    def test_invalid_local_json_and_validation_failure_can_use_second_regeneration(self):
        self.ollama.side_effect = [
            {"message": {"content": "invalid"}},
            as_reply({"claims": [CLAIM]}), review(False),
            as_reply({"claims": [CLAIM]}), review(True),
        ]
        state = run_pipeline(QUESTION)
        self.assertEqual(state["retry_count"], 2)
        self.assertEqual(state["final_response"]["validation"]["attempts"], 3)
        self.assertEqual(state["final_response"]["claims"], [CLAIM])
        self.assertIn("previous_validation_issues", self.ollama.call_args_list[3].kwargs["messages"][1]["content"])

    def test_failed_regenerations_stop_after_three_drafts(self):
        self.ollama.side_effect = [item for _ in range(3) for item in (as_reply({"claims": [CLAIM]}), review(False))]
        state = run_pipeline(QUESTION)
        self.assertEqual(state["retry_count"], 2)
        self.assertEqual(state["final_response"]["status"], "insufficient_evidence")
        self.assertEqual(state["final_response"]["claims"], [])
        self.assertEqual(self.ollama.call_count, 6)

    def test_invalid_cloud_output_stops_before_retrieval(self):
        self.http.side_effect = [self.cloud_reply(PARSED), self.cloud_reply({"search_queries": []})]
        with self.assertRaises(PipelineProviderError) as raised:
            run_pipeline(QUESTION)
        self.assertEqual(raised.exception.stage, "planning")
        self.retrieve.assert_not_called()
        self.ollama.assert_not_called()

    def test_cloud_api_failure_and_timeout(self):
        for failure in (requests.HTTPError("upstream failure"), requests.Timeout()):
            with self.subTest(failure=type(failure)):
                self.http.side_effect = failure
                with self.assertRaises(PipelineProviderError) as raised:
                    run_pipeline(QUESTION)
                self.assertEqual(raised.exception.stage, "understanding")
                self.assertEqual(raised.exception.timed_out, isinstance(failure, requests.Timeout))
        self.retrieve.assert_not_called()
        self.ollama.assert_not_called()

    def test_ollama_connection_failure_does_not_regenerate(self):
        self.ollama.side_effect = httpx.ConnectError("loopback unavailable")
        with self.assertRaises(PipelineProviderError) as raised:
            run_pipeline(QUESTION)
        self.assertEqual(raised.exception.stage, "generation")
        self.assertFalse(raised.exception.timed_out)
        self.ollama.assert_called_once()
