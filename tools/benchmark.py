"""Measure local inference against the existing index with cloud agents stubbed."""
import logging
import subprocess
from threading import Event, Thread
from time import perf_counter
from unittest.mock import patch

import psutil

from backend.pipeline import answer_question


def sample():
    values = {"system_ram_mib": psutil.virtual_memory().used // 2**20}
    ollama = 0
    for process in psutil.process_iter(["name", "memory_info"], ad_value=None):
        if "ollama" in (process.info["name"] or "").lower() and process.info["memory_info"]:
            ollama += process.info["memory_info"].rss
    values["ollama_rss_mib"] = ollama // 2**20
    try:
        reading = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
            timeout=3, text=True, stderr=subprocess.DEVNULL,
        )
        values["gpu_used_mib"] = max(int(line) for line in reading.splitlines())
    except (OSError, subprocess.SubprocessError, ValueError):
        pass
    return values


def monitor(stop, peak):
    while not stop.wait(0.7):
        for key, value in sample().items():
            peak[key] = max(peak.get(key, 0), value)


def main():
    logging.basicConfig(level=logging.INFO, format="%(name)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    interpretation = {
        "status": "ready", "intent": "topic_analysis", "companies": ["KLA"], "years": ["2023"],
        "roles": ["SDE"], "topics": ["coding"], "comparison_dimensions": [],
        "relative_period": None, "requires_prediction": False,
    }
    initial = sample()
    peak = dict(initial)
    stop = Event()
    sampler = Thread(target=monitor, args=(stop, peak), daemon=True)
    sampler.start()
    started = perf_counter()
    try:
        with patch("backend.pipeline.understand_query", return_value=interpretation), patch(
            "backend.agents.planner.complete",
            return_value={"search_queries": ["coding round programming questions algorithms data structures"]},
        ):
            result = answer_question("What coding topics did KLA SDE candidates report in 2023?")
    finally:
        stop.set()
        sampler.join()
    print(f"Elapsed seconds: {perf_counter() - started:.2f}")
    print(f"Status: {result['status']}; validation: {result['validation']}")
    print(f"Baseline MiB: {initial}")
    print(f"Peak sampled MiB: {peak}")
    try:
        subprocess.run(["ollama", "ps"], check=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        pass
    return result["status"] != "answered"


if __name__ == "__main__":
    raise SystemExit(main())
