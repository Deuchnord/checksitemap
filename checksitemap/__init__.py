#!/usr/bin/env python3

from typing import Tuple
from urllib.parse import urlparse
from xml.etree import ElementTree

from requests.exceptions import RequestException

from .exception import InvalidSitemapError, SitemapNotFoundError
from .fetcher import fetch_from_web, get_sitemap
from .utils import stderr, ERROR
from .sitemap import XML_ETREE_NAMESPACE as NS, check_sitemap


def check_sitemap_index(index, path: str) -> Tuple[bool, int, int]:
    host = urlparse(str(path)).netloc.lower()
    valid = True
    total = passed = 0

    if not len(index):
        stderr("empty sitemap index.", ERROR)
        return False, 0, 0

    for number, entry in enumerate(index, 1):
        if entry.tag != NS + "sitemap":
            stderr(f"expected <sitemap> at index entry {number}.", ERROR)
            valid = False
            continue

        locations = entry.findall(NS + "loc")
        loc = (locations[0].text or "").strip() if len(locations) == 1 else ""
        try:
            target = urlparse(loc)
            if (
                not loc.startswith(("http://", "https://"))
                or not target.hostname
                or target.username is not None
                or (host and host != target.netloc.lower())
            ):
                raise InvalidSitemapError("invalid <loc>")

            if not host:  # Local index files have no host of their own.
                host = target.netloc.lower()

            # An index must point directly to URL sets, never to another index.
            child = ElementTree.fromstring(fetch_from_web(loc, discover=False))
            if child.tag != NS + "urlset" or not len(child):
                raise InvalidSitemapError("expected <urlset> with at least one URL")

            ok, count, successes = check_sitemap(child)
            total += count
            passed += successes
            if not ok or successes != count:
                valid = False
        except (
            ElementTree.ParseError,
            RequestException,
            InvalidSitemapError,
            ValueError,
        ) as error:
            stderr(f"sitemap {number} ({loc}): {error}", ERROR)
            valid = False

    return valid, total, passed


def validate_sitemap(path: str) -> bool:
    try:
        xml = ElementTree.fromstring(get_sitemap(path))
    except ElementTree.ParseError as error:
        raise InvalidSitemapError(f"invalid XML in {path}: {error}") from error

    if xml.tag == NS + "sitemapindex":
        sitemap_valid, n_urls, n_passed = check_sitemap_index(xml, path)
    elif xml.tag in (NS + "urlset", "urlset"):
        sitemap_valid, n_urls, n_passed = check_sitemap(xml)
        if not n_urls:
            raise InvalidSitemapError("empty URL set.")
    else:
        raise InvalidSitemapError(
            "expected <urlset> or <sitemapindex> in the sitemap namespace."
        )

    if not sitemap_valid:
        print()

    percent = int(n_passed / n_urls * 100) if n_urls else 0
    print(f"{n_passed} of {n_urls} URLs ({percent}%) passed.")

    return sitemap_valid
