#!/usr/bin/env python3

from xml.etree import ElementTree

import pytest
from aurornis import run

from checksitemap.exception import InvalidSitemapError
from checksitemap.fetcher import MAX_SITEMAP_BYTES, check_sitemap_size
from checksitemap.sitemap import MAX_URLS, check_sitemap


def run_cmd(xml: str):
    return run(["checksitemap", xml], normalize_carriage_return=True)


def test_check_valid_sitemap_from_local_file():
    result = run_cmd("test_assets/valid_sitemap.xml")
    assert result.successful
    assert result.stderr == ""
    assert result.stdout == "3 of 3 URLs (100%) passed.\n"


def test_check_invalid_sitemap_from_local_file_missing_namespace():
    result = run_cmd(f"test_assets/invalid_sitemap_missing_namespace.xml")
    assert not result.successful
    assert (
        result.stderr == "Warning: missing XML namespace on <urlset> tag: "
        'add the xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" attribute.\n'
    )
    assert result.stdout == "\n3 of 3 URLs (100%) passed.\n"


def test_check_invalid_sitemap_from_local_file_invalid_tag():
    result = run_cmd(f"test_assets/invalid_sitemap_invalid_tag.xml")
    assert not result.successful
    assert result.stderr == "Error: invalid <is_a_cool_page> tag for URL n°1!\n"
    assert result.stdout == "\n2 of 3 URLs (66%) passed.\n"


def test_check_invalid_sitemap_from_local_file_missing_loc():
    result = run_cmd(f"test_assets/invalid_sitemap_missing_loc.xml")
    assert not result.successful
    assert result.stderr == "Error: URL n°1 has no mandatory <loc> tag!\n"
    assert result.stdout == "\n2 of 3 URLs (66%) passed.\n"


def test_check_invalid_sitemap_from_local_file_invalid_priority():
    result = run_cmd(f"test_assets/invalid_sitemap_invalid_priority.xml")
    assert not result.successful
    assert (
        result.stderr
        == 'Warning: invalid value "42" for <priority> tag, must be a number between 0 and 1\n'
    )
    assert result.stdout == "\n2 of 3 URLs (66%) passed.\n"


def test_check_invalid_sitemap_from_local_file_changefreq():
    result = run_cmd(f"test_assets/invalid_sitemap_changefreq.xml")
    assert not result.successful
    assert (
        result.stderr
        == "Warning: invalid value for <changefreq> tag, must be one of the following values: "
        "always, hourly, daily, weekly, monthly, yearly, never\n"
    )
    assert result.stdout == "\n2 of 3 URLs (66%) passed.\n"


def test_check_sitemap_containing_404_error_from_local_file():
    result = run_cmd("test_assets/sitemap_with_404.xml")
    assert not result.successful
    assert (
        result.stderr
        == 'Error: location "https://deuchnord.fr/blog/foo" returns an HTTP 404 status code.\n'
    )
    assert result.stdout == "\n3 of 4 URLs (75%) passed.\n"


def test_check_sitemap_on_non_existing_site():
    result = run_cmd("https://thissitedoesnotexist.dns")
    assert not result.successful
    assert (
        result.stderr
        == "Error: resource not found at https://thissitedoesnotexist.dns.\n"
    )


def test_xml_schema_validation_rejects_invalid_lastmod(tmp_path):
    valid = """<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
   <url><loc>https://example.com/</loc><lastmod>2026-01-01</lastmod></url>
</urlset>"""
    invalid = valid.replace("2026-01-01", "not-a-date")

    good_file = tmp_path / "good.xml"
    good_file.write_text(valid)
    assert run_cmd(str(good_file)).successful

    bad_file = tmp_path / "bad.xml"
    bad_file.write_text(invalid)
    result = run_cmd(str(bad_file))
    assert not result.successful
    assert "Error:" in result.stderr


def test_sitemap_size_limit():
    check_sitemap_size(MAX_SITEMAP_BYTES, "example.xml")
    with pytest.raises(InvalidSitemapError):
        check_sitemap_size(MAX_SITEMAP_BYTES + 1, "example.xml")


def test_sitemap_url_limit(monkeypatch):
    monkeypatch.setattr("checksitemap.sitemap.validate_url", lambda url: True)
    ns = "http://www.sitemaps.org/schemas/sitemap/0.9"
    root = ElementTree.Element(f"{{{ns}}}urlset")
    for _ in range(MAX_URLS + 1):
        url = ElementTree.SubElement(root, f"{{{ns}}}url")
        ElementTree.SubElement(url, f"{{{ns}}}loc").text = "https://example.com/"
    valid, _, _ = check_sitemap(root)
    assert not valid
