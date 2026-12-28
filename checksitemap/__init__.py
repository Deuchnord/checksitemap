#!/usr/bin/env python3

from xml.etree import ElementTree

from .fetcher import get_sitemap
from .exception import SitemapNotFoundError
from .utils import stderr, ERROR
from .sitemap import check_sitemap
from .schema import validate_xml_schema


def validate_sitemap(path: str) -> bool:
    xml = get_sitemap(path)
    try:
        tree = ElementTree.fromstring(xml)
    except ElementTree.ParseError as e:
        stderr(f"invalid XML: {e}", ERROR)
        return False

    sitemap_valid, n_urls, n_passed = check_sitemap(tree)
    # Only run the XSD check once the basic checks pass, so existing error
    # reports stay concise and are not duplicated by low-level schema errors.
    schema_valid = validate_xml_schema(xml) if sitemap_valid else True

    if not sitemap_valid:
        print()

    percentage = int(n_passed / n_urls * 100) if n_urls else 100
    print(f"{n_passed} of {n_urls} URLs ({percentage}%) passed.")

    return sitemap_valid and schema_valid
