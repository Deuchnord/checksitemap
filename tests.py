#!/usr/bin/env python3

import os
from xml.etree import ElementTree

import pytest
from aurornis import run

from checksitemap.exception import SitemapTooLargeError
from checksitemap.fetcher import MAX_SITEMAP_SIZE, check_sitemap_size, fetch_from_web
from checksitemap.sitemap import MAX_URLS, XML_NAMESPACE, check_sitemap


def run_cmd(xml: str):
    return run(["checksitemap", xml])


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


class _FakeResponse:
    def __init__(self, content: bytes, headers=None):
        self.content = content
        self.text = content.decode()
        self.headers = headers if headers is not None else {"content-type": "text/xml"}
        self.url = "https://example.com/sitemap.xml"

    def raise_for_status(self):
        pass


def _make_sitemap_with_urls(n_urls: int):
    sitemap = ElementTree.Element(f"{{{XML_NAMESPACE}}}urlset")
    for i in range(n_urls):
        url = ElementTree.SubElement(sitemap, f"{{{XML_NAMESPACE}}}url")
        loc = ElementTree.SubElement(url, f"{{{XML_NAMESPACE}}}loc")
        loc.text = f"https://example.com/{i}"
    return sitemap


def test_protocol_limits():
    assert MAX_URLS == 50000
    assert MAX_SITEMAP_SIZE == 52428800


def test_check_sitemap_with_maximum_number_of_urls_is_valid(monkeypatch, capsys):
    monkeypatch.setattr("checksitemap.sitemap.validate_url", lambda url: True)
    sitemap = _make_sitemap_with_urls(MAX_URLS)

    valid, n_urls, n_passed = check_sitemap(sitemap)

    assert valid
    assert n_urls == MAX_URLS
    assert n_passed == MAX_URLS
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == ""


def test_check_sitemap_with_too_many_urls_is_invalid(monkeypatch, capsys):
    monkeypatch.setattr("checksitemap.sitemap.validate_url", lambda url: True)
    sitemap = _make_sitemap_with_urls(MAX_URLS + 1)

    valid, n_urls, n_passed = check_sitemap(sitemap)

    assert not valid
    assert n_urls == MAX_URLS + 1
    assert n_passed == MAX_URLS + 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == (
        "Error: sitemap has %d URLs, but it must not have more than %d URLs.\n"
        % (MAX_URLS + 1, MAX_URLS)
    )


def test_check_sitemap_size_accepts_sitemap_at_limit():
    check_sitemap_size(MAX_SITEMAP_SIZE)


def test_check_sitemap_size_rejects_sitemap_over_limit():
    with pytest.raises(SitemapTooLargeError) as exc_info:
        check_sitemap_size(MAX_SITEMAP_SIZE + 1)

    assert exc_info.value.msg == (
        "sitemap is %d bytes, but it must not be larger than %d bytes (50MB)."
        % (MAX_SITEMAP_SIZE + 1, MAX_SITEMAP_SIZE)
    )


def test_fetch_from_web_rejects_too_large_sitemap(monkeypatch):
    monkeypatch.setattr("checksitemap.fetcher.MAX_SITEMAP_SIZE", 10)
    monkeypatch.setattr(
        "checksitemap.fetcher.requests.get",
        lambda *args, **kwargs: _FakeResponse(b"0123456789A"),
    )

    with pytest.raises(SitemapTooLargeError) as exc_info:
        fetch_from_web("https://example.com/sitemap.xml")

    assert exc_info.value.msg == (
        "sitemap is 11 bytes, but it must not be larger than 10 bytes (50MB)."
    )


def test_fetch_from_web_accepts_sitemap_at_limit(monkeypatch):
    monkeypatch.setattr("checksitemap.fetcher.MAX_SITEMAP_SIZE", 10)
    monkeypatch.setattr(
        "checksitemap.fetcher.requests.get",
        lambda *args, **kwargs: _FakeResponse(b"0123456789"),
    )

    assert fetch_from_web("https://example.com/sitemap.xml") == "0123456789"


def test_check_too_large_sitemap_from_local_file(tmp_path):
    sitemap_path = tmp_path / "too_large_sitemap.xml"
    with open(sitemap_path, "wb") as file:
        file.write(
            b'<?xml version="1.0" encoding="UTF-8"?>\n'
            b'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            b"<!-- "
        )
        file.write(b"x" * MAX_SITEMAP_SIZE)
        file.write(b" -->\n</urlset>\n")

    size = os.path.getsize(sitemap_path)
    assert size > MAX_SITEMAP_SIZE

    result = run_cmd(str(sitemap_path))

    assert not result.successful
    assert result.stdout == ""
    assert result.stderr.replace("\r\n", "\n") == (
        "Error: sitemap is %d bytes, but it must not be larger than %d bytes (50MB).\n"
        % (size, MAX_SITEMAP_SIZE)
    )
