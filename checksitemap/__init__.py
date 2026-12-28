#!/usr/bin/env python3

from xml.etree import ElementTree

from .fetcher import get_sitemap
from .exception import SitemapNotFoundError
from .utils import stderr, ERROR
from .sitemap import check_sitemap
from .schema import validate_xml_schema, validate_siteindex_schema
from .index import is_sitemap_index, check_sitemap_index, collect_locs
from .robots import check_robots

MAX_INDEX_DEPTH = 2


def validate_sitemap(path: str) -> bool:
    xml = get_sitemap(path)
    try:
        tree = ElementTree.fromstring(xml)
    except ElementTree.ParseError as e:
        stderr(f"invalid XML: {e}", ERROR)
        return False

    if is_sitemap_index(tree):
        return validate_sitemap_index(tree, xml, path)

    sitemap_valid, n_urls, n_passed = check_sitemap(tree)
    # Only run the XSD check once the basic checks pass, so existing error
    # reports stay concise and are not duplicated by low-level schema errors.
    schema_valid = validate_xml_schema(xml) if sitemap_valid else True

    if not sitemap_valid:
        print()

    percentage = int(n_passed / n_urls * 100) if n_urls else 100
    print(f"{n_passed} of {n_urls} URLs ({percentage}%) passed.")

    # Advisory robots.txt checks; they never change the exit code.
    check_robots(path, collect_locs(tree))

    return sitemap_valid and schema_valid


def validate_sitemap_index(tree, xml: str, path: str, depth: int = 0) -> bool:
    """Validate a sitemap index and every sitemap it references (issue #5)."""
    if depth > MAX_INDEX_DEPTH:
        stderr("sitemap index nesting is too deep, stopping at depth %d." % depth, ERROR)
        return False

    valid, locs = check_sitemap_index(tree)
    schema_valid = validate_siteindex_schema(xml) if valid else True
    print(f"Sitemap index references {len(locs)} sitemap(s).")

    n_urls = 0
    n_passed = 0
    for loc in locs:
        try:
            child_xml = get_sitemap(loc)
            child_tree = ElementTree.fromstring(child_xml)
        except (SitemapNotFoundError, ElementTree.ParseError) as e:
            stderr('could not check sitemap "%s": %s' % (loc, e), ERROR)
            valid = False
            continue

        if is_sitemap_index(child_tree):
            if not validate_sitemap_index(child_tree, child_xml, loc, depth + 1):
                valid = False
            continue

        child_valid, n, passed = check_sitemap(child_tree)
        schema_ok = validate_xml_schema(child_xml) if child_valid else True
        if not (child_valid and schema_ok):
            valid = False
        n_urls += n
        n_passed += passed

    print(f"{n_passed} of {n_urls} URLs checked through the index.")
    check_robots(path, locs)
    return valid and schema_valid
