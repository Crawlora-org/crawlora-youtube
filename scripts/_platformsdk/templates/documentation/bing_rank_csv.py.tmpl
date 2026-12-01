"""Record the first Bing web result for a domain within the first three pages."""

import argparse
import csv
import os
import sys
from urllib.parse import urlsplit

from crawlora_bing import BingClient


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query")
    parser.add_argument("domain")
    args = parser.parse_args()
    domain = args.domain.lower().rstrip(".")
    if not domain or "/" in domain:
        parser.error("domain must be a hostname, such as example.com")
    if not (key := os.environ.get("CRAWLORA_API_KEY")):
        parser.error("set CRAWLORA_API_KEY before running this example")

    country, lang, count = "us", "en-us", 10
    rank, match_url, checked_pages = "", "", 0
    page = 1
    with BingClient(api_key=key) as client:
        for _ in range(3):
            response = client.search(q=args.query, country=country, lang=lang, count=count, page=page)
            data = response["data"]
            checked_pages += 1
            for item in data.get("results", []):
                url = item.get("url") or ""
                hostname = (urlsplit(url).hostname or "").lower().rstrip(".")
                position = item.get("position")
                if isinstance(position, int) and (hostname == domain or hostname.endswith("." + domain)):
                    rank = (page - 1) * count + position
                    match_url = url
                    break
            next_page = data.get("pagination", {}).get("next_page")
            if match_url or not isinstance(next_page, int) or next_page <= page:
                break
            page = next_page

    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(("query", "domain", "country", "language", "pages_checked", "rank", "url"))
    writer.writerow((args.query, domain, country, lang, checked_pages, rank, match_url))


if __name__ == "__main__":
    main()
