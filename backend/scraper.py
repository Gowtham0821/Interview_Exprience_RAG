"""Save text snapshots of public interview pages that you have permission to collect."""
import argparse
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.common.exceptions import WebDriverException
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait


def validate_url(url, allowed_hosts):
    parsed = urlsplit(url)
    if parsed.scheme != "https" or parsed.hostname not in allowed_hosts or parsed.username or parsed.password:
        raise ValueError("Expected HTTPS on an approved public host")


def extract_page(html):
    soup = BeautifulSoup(html, "html.parser")
    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    heading = soup.find("h1")
    for label in (title, heading.get_text(" ", strip=True) if heading else ""):
        if re.match(r"^(?:403|404|429|500|502|503)\b|^(?:access denied|page not found)\b", label, re.I):
            raise ValueError("Page reports an access or server error")
    for tag in soup.select("script, style, nav, footer, header, noscript, form, aside"):
        tag.decompose()
    main = soup.select_one("article, main, [role=main]") or soup.body
    if main is None or len(text := re.sub(r"\s+", " ", main.get_text(" ", strip=True))) < 80:
        raise ValueError("No readable article")
    return title, text


def scrape(driver, urls, allowed_hosts, output):
    output.mkdir(parents=True, exist_ok=True)
    saved = skipped = failed = 0
    for url in dict.fromkeys(urls):
        try:
            validate_url(url, allowed_hosts)
            driver.get(url)
            validate_url(driver.current_url, allowed_hosts)
            WebDriverWait(driver, 10).until(lambda browser: browser.find_elements(By.TAG_NAME, "body"))
            if driver.find_elements(By.CSS_SELECTOR, "input[type=password]"):
                raise ValueError("Authentication required")
            title, text = extract_page(driver.page_source)
            digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
            record = {"url": driver.current_url, "title": title, "text": text}
            try:
                with (output / f"{digest}.json").open("x", encoding="utf-8") as file:
                    json.dump(record, file, ensure_ascii=False, indent=2)
                saved += 1
            except FileExistsError:
                skipped += 1
        except (ValueError, WebDriverException, OSError) as error:
            print(f"Could not collect a page ({type(error).__name__})")
            failed += 1
    return saved, skipped, failed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("urls", nargs="+")
    parser.add_argument("--allow-host", action="append", required=True)
    parser.add_argument("--output", type=Path, default=Path("scraped"))
    args = parser.parse_args()
    hosts = {host.casefold() for host in args.allow_host}
    for url in args.urls:
        try:
            validate_url(url, hosts)
        except ValueError as error:
            parser.error(str(error))
    options = webdriver.EdgeOptions()
    options.add_argument("--headless=new")
    driver = webdriver.Edge(options=options)
    try:
        driver.set_page_load_timeout(20)
        saved, skipped, failed = scrape(driver, args.urls, hosts, args.output)
        print(f"Saved: {saved}. Duplicates: {skipped}. Failed: {failed}.")
        return bool(failed)
    finally:
        driver.quit()


if __name__ == "__main__":
    raise SystemExit(main())
