"""Run a real headless Edge browser against Flask with fixture answers."""
from threading import Thread
from unittest.mock import patch

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from werkzeug.serving import make_server

from backend.app import create_app
from backend.pipeline import result


def main():
    app = create_app()
    server = make_server("127.0.0.1", 0, app)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    options = webdriver.EdgeOptions()
    options.add_argument("--headless=new")
    options.add_argument("--window-size=420,850")
    reply = result(
        "answered", "Graphs",
        claims=[{"text": "- **Graphs**\n- `BFS`\n- <script>fixture</script>", "source_ids": ["S1"]}],
        sources=[{"id": "S1", "company": "FixtureCo", "year": "2023", "role": "SDE",
                  "page_number": 2, "source": "fixture.pdf", "excerpt": "Graph traversal was asked."}],
    )
    try:
        with patch("backend.app.answer_question", return_value=reply) as answer, webdriver.Edge(options=options) as browser:
            wait = WebDriverWait(browser, 10)
            browser.get(f"http://127.0.0.1:{server.server_port}")
            browser.find_element(By.CSS_SELECTOR, "[data-example]").click()
            browser.find_element(By.ID, "send").click()
            assert browser.find_element(By.ID, "form-status").is_displayed()
            answer.assert_not_called()
            browser.find_element(By.ID, "consent").click()
            browser.find_element(By.ID, "send").click()
            wait.until(lambda driver: driver.find_elements(By.CSS_SELECTOR, ".citations button"))
            assert browser.find_element(By.CSS_SELECTOR, ".assistant strong").text == "Graphs"
            assert browser.find_element(By.CSS_SELECTOR, ".assistant code").text == "BFS"
            assert not browser.find_elements(By.CSS_SELECTOR, ".assistant script")
            browser.find_element(By.CSS_SELECTOR, ".citations button").click()
            assert "Graph traversal" in browser.find_element(By.TAG_NAME, "blockquote").text
            browser.refresh()
            wait.until(lambda driver: driver.find_elements(By.CSS_SELECTOR, ".assistant strong"))
            browser.find_element(By.ID, "clear").click()
            assert not browser.find_elements(By.CLASS_NAME, "message")
            answer.assert_called_once()
            print("Browser smoke passed")
    finally:
        server.shutdown()
        thread.join()
        server.server_close()


if __name__ == "__main__":
    main()
