#!/usr/bin/env python3

"""Regression tests for sitemap index (#5) and robots.txt (#4) support."""

from xml.etree import ElementTree

import pytest

import checksitemap
from checksitemap.index import (
    MAX_SITEMAPS,
    check_sitemap_index,
    collect_locs,
    is_sitemap_index,
)
from checksitemap.robots import (
    check_robots,
    declared_sitemap,
    is_disallowed,
    parse_disallow,
    parse_sitemaps,
    robots_url,
)
from checksitemap.schema import validate_siteindex_schema

NS = "http://www.sitemaps.org/schemas/sitemap/0.9"
Q = "{%s}" % NS

VALID_SITEMAP = open("test_assets/valid_sitemap.xml", encoding="utf-8").read()


def make_index(locs):
    root = ElementTree.Element(Q + "sitemapindex")
    for loc in locs:
        entry = ElementTree.SubElement(root, Q + "sitemap")
        ElementTree.SubElement(entry, Q + "loc").text = loc
    return root


def index_xml(locs):
    return '<?xml version="1.0" encoding="UTF-8"?>\n<sitemapindex xmlns="%s">%s</sitemapindex>' % (
        NS,
        "".join("<sitemap><loc>%s</loc></sitemap>" % loc for loc in locs),
    )


# --- robots.txt parsing (#4) ---

def test_robots_url():
    assert robots_url("https://example.com/blog/page?q=1") == "https://example.com/robots.txt"
    assert robots_url("http://example.com:8080/") == "http://example.com:8080/robots.txt"


def test_parse_sitemaps_and_declared_fallback():
    text = "User-agent: *\nDisallow: /private\nSitemap: https://example.com/sitemap.xml\nSitemap: https://example.com/news.xml\n"
    assert parse_sitemaps(text) == [
        "https://example.com/sitemap.xml",
        "https://example.com/news.xml",
    ]
    assert declared_sitemap(text, "https://example.com/fallback.xml") == "https://example.com/sitemap.xml"
    assert declared_sitemap("User-agent: *\n", "https://example.com/fallback.xml") == "https://example.com/fallback.xml"


def test_parse_disallow_only_generic_agent():
    text = "User-agent: *\nDisallow: /private\nDisallow: /tmp # comment\nUser-agent: BadBot\nDisallow: /secret\n"
    rules = parse_disallow(text)
    assert rules == ["/private", "/tmp"]
    assert is_disallowed("https://example.com/private/page", rules)
    assert not is_disallowed("https://example.com/public/page", rules)
    assert not is_disallowed("https://example.com/secret", rules)


def test_check_robots_reports_missing_declaration_and_disallowed(monkeypatch, capsys):
    monkeypatch.setattr(
        "checksitemap.robots.fetch_robots_txt",
        lambda url: "User-agent: *\nDisallow: /private\nSitemap: https://example.com/other.xml\n",
    )
    check_robots("https://example.com/sitemap.xml", ["https://example.com/private/page"])
    err = capsys.readouterr().err
    assert "not referenced in robots.txt" in err
    assert 'location "https://example.com/private/page" is listed in the sitemap but disallowed' in err


def test_check_robots_ignores_local_files(monkeypatch, capsys):
    monkeypatch.setattr("checksitemap.robots.fetch_robots_txt", lambda url: pytest.fail("should not fetch"))
    check_robots("test_assets/valid_sitemap.xml", [])
    assert capsys.readouterr().err == ""


# --- sitemap index (#5) ---

def test_is_sitemap_index():
    assert is_sitemap_index(make_index([]))
    assert not is_sitemap_index(ElementTree.Element(Q + "urlset"))


def test_siteindex_xsd():
    assert validate_siteindex_schema(index_xml(["https://example.com/a.xml"]))
    assert not validate_siteindex_schema(index_xml([]).replace("<loc", "<noloc"))


def test_check_sitemap_index_returns_locs():
    valid, locs = check_sitemap_index(make_index(["https://example.com/a.xml", "https://example.com/b.xml"]))
    assert valid
    assert locs == ["https://example.com/a.xml", "https://example.com/b.xml"]


def test_check_sitemap_index_missing_loc():
    root = make_index([])
    ElementTree.SubElement(root, Q + "sitemap")
    valid, locs = check_sitemap_index(root)
    assert not valid
    assert locs == []


def test_check_sitemap_index_limit():
    root = make_index(["https://example.com/%d.xml" % i for i in range(MAX_SITEMAPS + 1)])
    valid, _ = check_sitemap_index(root)
    assert not valid


def test_collect_locs():
    tree = ElementTree.fromstring(VALID_SITEMAP)
    assert len(collect_locs(tree)) == 3


def test_validate_sitemap_index_end_to_end(monkeypatch, capsys):
    """An index referencing one valid sitemap checks through to its URLs."""
    monkeypatch.setattr(
        "checksitemap.get_sitemap",
        lambda place: index_xml(["https://example.com/sitemap.xml"])
        if place == "index.xml"
        else VALID_SITEMAP,
    )
    monkeypatch.setattr("checksitemap.sitemap.validate_url", lambda url: True)
    monkeypatch.setattr("checksitemap.robots.fetch_robots_txt", lambda url: "")

    assert checksitemap.validate_sitemap("index.xml")
    out = capsys.readouterr().out
    assert "Sitemap index references 1 sitemap(s)." in out
    assert "3 of 3 URLs checked through the index." in out


def test_validate_sitemap_index_reports_broken_child(monkeypatch, capsys):
    monkeypatch.setattr(
        "checksitemap.get_sitemap",
        lambda place: index_xml(["https://example.com/sitemap.xml"])
        if place == "index.xml"
        else "<broken",
    )
    monkeypatch.setattr("checksitemap.robots.fetch_robots_txt", lambda url: "")

    assert not checksitemap.validate_sitemap("index.xml")
    assert "could not check sitemap" in capsys.readouterr().err
