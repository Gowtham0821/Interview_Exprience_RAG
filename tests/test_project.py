import json
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import Mock, patch

import chromadb
import pymupdf
import requests

from backend.agents import cloud, generator, planner, query, validator
from backend.app import create_app
from backend.injection import embed, injection, retrieval
from backend.injection.chroma import store_chunk
from backend.injection.chunk import create_chunk
from backend.injection.parser import create_text
from backend.pipeline import answer_question
from backend.scraper import extract_page, scrape, validate_url


def understanding(**overrides):
    return {
        "status": "ready", "intent": "factual", "companies": ["TestCo"], "years": ["2022"],
        "roles": ["SDE"], "topics": ["graphs"], "comparison_dimensions": [],
        "requires_prediction": False, "relative_period": None,
    } | overrides


def stored_chunk(identity, company="TestCo", year="2022", page=1, text="The coding round covered graphs."):
    return {
        "chunk_id": identity, "company": company, "year": year, "role": "SDE",
        "source": f"{year}/{company}/SDE/interview.pdf", "page_number": page, "text": text,
    }


class IngestionTests(unittest.TestCase):
    def test_pdf_and_chunk_page_numbers(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sample.pdf"
            with pymupdf.open() as pdf:
                pdf.new_page()
                pdf.new_page().insert_text((72, 72), "The second page mentions graphs.")
                pdf.save(path)
            pages = create_text(path)
            self.assertEqual(pages[0]["page_number"], 2)
            self.assertEqual(len(pages), 1)
            chunks = create_chunk(pages, "sample.pdf", ch_s=18, over=4)
            self.assertEqual(chunks[0]["chunk_id"], "sample.pdf_p2_c0")
            self.assertEqual(chunks[0]["text"][-4:], chunks[1]["text"][:4])
            with self.assertRaises(ValueError):
                create_chunk(pages, "sample.pdf", ch_s=4, over=4)

    def test_embedding_shape(self):
        vector = [0.01] * 1024
        with patch.object(embed.client, "embed", return_value={"embeddings": [vector]}) as inference:
            self.assertEqual(embed.generate_query_embed("graphs"), vector)
            self.assertEqual(inference.call_args.kwargs["model"], "qwen3-embedding:0.6b")
        with patch.object(embed.client, "embed", return_value={"embeddings": [[0, 1]]}):
            with self.assertRaises(ValueError):
                embed.generate_query_embed("graphs")

    def test_dry_run_and_repeat_ingestion(self):
        target = chromadb.EphemeralClient().get_or_create_collection("ingestion_fixture")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pdf_path = root / "2026" / "TestCo" / "SDE" / "experience.pdf"
            pdf_path.parent.mkdir(parents=True)
            with pymupdf.open() as pdf:
                pdf.new_page().insert_text((72, 72), "An interview with graph questions.")
                pdf.save(pdf_path)
            with patch.object(injection, "collection", return_value=target), patch.object(
                injection, "generate_embed", return_value=[[1.0, 0.0]]
            ) as infer:
                self.assertEqual(injection.ingest_document(root), 0)
                infer.assert_not_called()
                injection.ingest_document(root, apply=True)
                injection.ingest_document(root, apply=True)
                infer.assert_called_once()
                self.assertEqual(target.count(), 1)


class RetrievalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.target = chromadb.EphemeralClient().get_or_create_collection("retrieval_fixture")
        overlap = "graph traversal and edge weights " * 5
        chunks = [
            stored_chunk("one", "JP Morgan", text="The first round used " + overlap),
            stored_chunk("two", "JP Morgan", text=overlap + " before a technical discussion."),
            stored_chunk("three", "JPM", "2023"),
            stored_chunk("four", "SampleCo"),
        ]
        store_chunk(chunks, [[1.0, 0.0]] * len(chunks), cls.target)

    def test_filters_overlap_cache_and_empty_group(self):
        tasks = [
            {"company": "jpmc", "year": "2022", "role": "sde", "search_query": "graphs", "top_k": 3},
            {"company": "JPM", "year": "2023", "search_query": "graphs", "top_k": 3},
            {"company": "ExampleCo", "search_query": "example", "top_k": 3},
            {"company": "SampleCo", "year": "2023", "search_query": "graphs", "top_k": 3},
        ]
        with patch.object(retrieval, "collection", return_value=self.target), patch.object(
            retrieval, "indexed_catalog", return_value=retrieval.read_catalog(self.target)
        ), patch.object(retrieval, "generate_query_embeddings", return_value=[[1.0, 0.0]]) as embedder:
            result = retrieval.execute_retrieval_plan({"retrieval_tasks": tasks})["retrieval_results"]
        embedder.assert_called_once_with(["graphs"])
        self.assertEqual([len(group["chunks"]) for group in result], [1, 1, 0, 0])
        self.assertIn("technical discussion", result[0]["chunks"][0]["text"])
        self.assertEqual(result[1]["chunks"][0]["metadata"]["year"], "2023")

    def test_existing_database_contract(self):
        from backend.config import DB_PATH
        import sqlite3

        database = DB_PATH / "chroma.sqlite3"
        if not database.is_file():
            self.skipTest("existing private collection is unavailable")
        with closing(sqlite3.connect(f"{database.as_uri()}?mode=ro", uri=True)) as connection:
            result = connection.execute(
                "select dimension from collections where name=?", ("interview_experiences",)
            ).fetchone()
        self.assertEqual(result, (1024,))

    def test_retrieval_keeps_documents_without_metadata(self):
        target = chromadb.EphemeralClient().get_or_create_collection("missing_metadata_fixture")
        target.add(ids=["one"], documents=["Graphs were reported."], embeddings=[[1.0, 0.0]])
        with patch.object(retrieval, "collection", return_value=target), patch.object(
            retrieval, "indexed_catalog", return_value=retrieval.read_catalog(target)
        ), patch.object(retrieval, "generate_query_embed", return_value=[1.0, 0.0]):
            chunks = retrieval.retrieve_chunks("graph questions")
        self.assertEqual(chunks[0]["text"], "Graphs were reported.")
        self.assertEqual(chunks[0]["metadata"], {})


class AgentTests(unittest.TestCase):
    def test_cloud_payload_scope_and_invalid_json(self):
        response = Mock(ok=True, is_redirect=False)
        response.json.return_value = {"choices": [{"message": {"content": '{"status":"ready"}'}}]}
        with patch.dict("os.environ", {"NVIDIA_API_KEY": "fixture-key"}), patch.object(
            cloud.requests, "post", return_value=response
        ) as post:
            self.assertEqual(
                cloud.complete("classify", "synthetic question", schema=query.QUERY_SCHEMA),
                {"status": "ready"},
            )
            self.assertEqual(post.call_args.kwargs["json"]["messages"], [
                {"role": "system", "content": "classify"},
                {"role": "user", "content": "synthetic question"},
            ])
            response_format = post.call_args.kwargs["json"]["response_format"]
            self.assertEqual(response_format["type"], "json_schema")
            self.assertEqual(response_format["json_schema"]["schema"], query.QUERY_SCHEMA)
            self.assertFalse(post.call_args.kwargs["allow_redirects"])
            response.json.return_value = {"choices": [{"message": {"content": "not JSON"}}]}
            with self.assertRaises(cloud.InvalidAgentResponse):
                cloud.complete("classify", "synthetic question")

    def test_agent_one_status_and_json(self):
        with patch.object(query, "complete", return_value=understanding(years=[])):
            self.assertEqual(query.understand_query("TestCo graphs")["years"], [])
        with patch.object(query, "complete", return_value=understanding(years=["all"])):
            with self.assertRaises(ValueError):
                query.understand_query("TestCo graphs")
        with patch.object(query, "complete", return_value={"status": "clarification_required"}):
            self.assertEqual(query.understand_query("What about them?"), {"status": "clarification_required"})

    def test_two_companies_multiple_years_and_private_catalog(self):
        parsed = understanding(
            companies=["TestCo", "SampleCo"], years=[], comparison_dimensions=["year", "company"]
        )
        with patch.object(planner, "complete", return_value={"search_queries": ["first", "second"]}) as cloud:
            result = planner.plan_retrieval("Compare the companies across years", parsed, ["2019", "2023"])
        self.assertNotIn("2019", cloud.call_args.args[1])
        self.assertEqual(
            [(item["company"], item["year"]) for item in result["retrieval_tasks"]],
            [("TestCo", "2019"), ("TestCo", "2023"), ("SampleCo", "2019"), ("SampleCo", "2023")],
        )
        with patch.object(planner, "complete") as cloud:
            result = planner.plan_retrieval(
                "Last year", parsed | {"relative_period": "last_1_years"}, ["2019"]
            )
        self.assertTrue(result["outside_period"])
        cloud.assert_not_called()

    def test_private_sources_only_local_and_invalid_citations(self):
        sources = [{"id": "S1", "excerpt": "Private report", "source": "private-name.pdf"}]
        with patch("backend.local.client.chat", return_value={
            "message": {"content": json.dumps({"claims": [{"text": "Graphs", "source_ids": ["fake"]}]})},
        }) as chat:
            with self.assertRaises(ValueError):
                generator.generate_response("What topics?", sources, [])
        arguments = chat.call_args.kwargs
        self.assertIn("Private report", arguments["messages"][1]["content"])
        self.assertNotIn("private-name.pdf", arguments["messages"][1]["content"])
        self.assertFalse(arguments["think"])

    def test_validator_rejects_unsupported_claims(self):
        claims = [{"text": "Graph algorithms were reported.", "source_ids": ["S1"]}]
        report = {
            "reviews": [{"supported": False, "relevant": True, "contradicts": True}],
            "missing_information": [],
        }
        with patch.object(validator, "local_json", return_value=report) as infer:
            reviewed = validator.validate_response("What topics?", claims, [], [])
            self.assertFalse(reviewed["passed"])
            self.assertEqual(reviewed["unsupported_claims"], [1])
            self.assertEqual(reviewed["contradictions"], [1])
            review_array = infer.call_args.kwargs["schema"]["properties"]["reviews"]
            self.assertEqual((review_array["minItems"], review_array["maxItems"]), (1, 1))
        with patch.object(validator, "local_json", return_value=report | {"reviews": []}):
            with self.assertRaises(ValueError):
                validator.validate_response("What topics?", claims, [], [])


class PipelineTests(unittest.TestCase):
    def test_real_api_entry_with_mock_cloud_and_local_and_real_chroma(self):
        target = chromadb.EphemeralClient().get_or_create_collection("pipeline_fixture")
        store_chunk([stored_chunk("pipeline")], [[1.0, 0.0]], target)
        generator_reply = {"claims": [{"text": "The report mentions **graphs**.", "source_ids": ["S1"]}]}
        validator_reply = {
            "reviews": [{"supported": True, "relevant": True, "contradicts": False}],
            "missing_information": [],
        }
        cases = [
            ("What graph topics were asked at TestCo?", understanding(), ["graph topics"], "answered"),
            ("Compare TestCo in 2022 and 2023", understanding(years=["2022", "2023"]),
             ["graph topics", "graph topics"], "answered"),
            ("Compare TestCo with MissingCo", understanding(companies=["TestCo", "MissingCo"]),
             ["graph topics", "graph topics"], "answered"),
            ("Which interviews asked about graphs?", understanding(companies=[], years=[], roles=[]),
             ["graph topics"], "answered"),
            ("What did MissingCo ask?", understanding(companies=["MissingCo"]), ["graph topics"],
             "insufficient_evidence"),
            ("What about that company?", {"status": "clarification_required"}, [], "clarification_required"),
        ]
        api = create_app().test_client()
        for question_text, parsed, plans, expected in cases:
            with self.subTest(question=question_text), patch.object(query, "complete", return_value=parsed), patch.object(
                planner, "complete", return_value={"search_queries": plans}
            ) as cloud, patch.object(retrieval, "collection", return_value=target), patch(
                "backend.pipeline.indexed_catalog", return_value=retrieval.read_catalog(target)
            ), patch.object(retrieval, "indexed_catalog", return_value=retrieval.read_catalog(target)), patch.object(
                retrieval, "generate_query_embeddings", return_value=[[1.0, 0.0]]
            ), patch.object(generator, "local_json", return_value=generator_reply), patch.object(
                validator, "local_json", return_value=validator_reply
            ) as local_audit:
                response = api.post("/api/chat", json={"question": question_text, "cloud_consent": True})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json["status"], expected)
                self.assertEqual(local_audit.called, expected == "answered")
                if cloud.called:
                    self.assertNotIn("interview.pdf", cloud.call_args.args[1])
                if expected == "answered":
                    self.assertEqual(response.json["sources"][0]["page_number"], 1)
                    if "Compare" in question_text:
                        self.assertIn("No evidence was retrieved", " ".join(response.json["limitations"]))

    def test_retry_rejects_llm_claims_when_validation_keeps_failing(self):
        group = {"company": "TestCo", "chunks": [{
            "text": "Graphs", "metadata": stored_chunk("one"), "id": "one", "distance": 0.0,
        }]}
        validation = {"passed": False, "supported_claims": [], "missing_information": []}
        with patch("backend.pipeline.understand_query", return_value=understanding()), patch(
            "backend.pipeline.indexed_catalog", return_value={"year": ["2022"]}
        ), patch("backend.pipeline.plan_retrieval"), patch(
            "backend.pipeline.execute_retrieval_plan", return_value={"retrieval_results": [group]}
        ), patch("backend.pipeline.generate_response", return_value=[{"text": "Made up"}]) as generate, patch(
            "backend.pipeline.validate_response", return_value=validation
        ):
            result = answer_question("What topics?")
        self.assertEqual(generate.call_count, 3)
        self.assertEqual(generate.call_args.args[-1]["rejected_claims"], ["Made up"])
        self.assertFalse(result["validation"]["passed"])
        self.assertEqual(result["validation"]["attempts"], 3)
        self.assertEqual(result["claims"], [])
        self.assertEqual(result["sources"], [])

    def test_partial_answer_keeps_only_independently_supported_claims(self):
        group = {"company": "TestCo", "chunks": [{
            "text": "Graphs", "metadata": stored_chunk("one"), "id": "one", "distance": 0.0,
        }]}
        good = {"text": "Graphs were reported.", "source_ids": ["S1"]}
        bad = {"text": "A second round was reported.", "source_ids": ["S1"]}
        with patch("backend.pipeline.understand_query", return_value=understanding()), patch(
            "backend.pipeline.indexed_catalog", return_value={"year": ["2022"]}
        ), patch("backend.pipeline.plan_retrieval"), patch(
            "backend.pipeline.execute_retrieval_plan", return_value={"retrieval_results": [group]}
        ), patch("backend.pipeline.generate_response", return_value=[good, bad]), patch(
            "backend.pipeline.validate_response",
            return_value={"passed": False, "supported_claims": [1], "missing_information": []},
        ):
            answer = answer_question("What topics?")
        self.assertEqual(answer["claims"], [good])
        self.assertTrue(answer["validation"]["partial"])

    def test_api_schema_failure_timeout_and_assets(self):
        api = create_app().test_client()
        with api.get('/') as response:
            self.assertIn(b'/script.js', response.data)
        for path in ("/style.css", "/script.js"):
            with api.get(path) as response:
                self.assertEqual(response.status_code, 200)
        self.assertEqual(api.get("/api/health").json["status"], "ok")
        self.assertEqual(api.post("/api/chat", data="oops").status_code, 415)
        self.assertEqual(api.post("/api/chat", json={"question": ""}).status_code, 400)
        self.assertEqual(api.post("/api/chat", json={"question": "test"}).status_code, 403)
        self.assertEqual(api.post("/api/chat", json={"question": "x" * 9000}).status_code, 413)
        with patch("backend.pipeline.understand_query", side_effect=requests.Timeout):
            response = api.post("/api/chat", json={"question": "test", "cloud_consent": True})
            self.assertEqual(response.status_code, 504)


class ScraperTests(unittest.TestCase):
    def test_extract_and_reject_disallowed_or_empty_page(self):
        text = "An interview report discussing coding and system design. " * 4
        title, result = extract_page(f"<title>Test</title><main>{text}<script>noise</script></main>")
        self.assertEqual(title, "Test")
        self.assertNotIn("noise", result)
        with self.assertRaises(ValueError):
            extract_page("<body>empty</body>")
        with self.assertRaises(ValueError):
            validate_url("https://user@public.example", {"public.example"})

    def test_duplicate_content_and_malformed_page(self):
        text = "An interview report discussing coding and system design. " * 4
        driver = Mock()

        def navigate(url):
            driver.current_url = url
            driver.page_source = "<body>short</body>" if url.endswith("empty") else f"<main>{text}</main>"

        driver.get.side_effect = navigate
        driver.find_elements.side_effect = lambda by, value: [object()] if value == "body" else []
        with tempfile.TemporaryDirectory() as output:
            result = scrape(driver, ["https://public.example/one", "https://public.example/two",
                                     "https://public.example/empty"], {"public.example"}, Path(output))
            self.assertEqual(result, (1, 1, 1))
            self.assertEqual(len(list(Path(output).glob("*.json"))), 1)


