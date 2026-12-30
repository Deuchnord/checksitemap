#!/usr/bin/env python3

import sys
from unittest.mock import patch

import pytest
import requests
from aurornis import run

from checksitemap.__main__ import main
from checksitemap.exception import SitemapTooLargeError
from checksitemap.fetcher import (
    MAX_SITEMAP_SIZE_BYTES,
    check_sitemap_size,
    fetch_from_web,
)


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


def make_response(content: bytes, content_length=None) -> requests.Response:
    response = requests.Response()
    response.status_code = 200
    response.headers["content-type"] = "text/xml"
    response._content = content
    response._content_consumed = True
    if content_length is not None:
        response.headers["Content-Length"] = str(content_length)
    return response


def test_sitemap_size_limit_matches_protocol():
    assert MAX_SITEMAP_SIZE_BYTES == 52_428_800


def test_sitemap_size_at_limit_is_accepted():
    check_sitemap_size(MAX_SITEMAP_SIZE_BYTES)


def test_sitemap_size_above_limit_is_rejected():
    with pytest.raises(SitemapTooLargeError) as exc_info:
        check_sitemap_size(MAX_SITEMAP_SIZE_BYTES + 1)

    assert exc_info.value.msg == (
        f"sitemap is too large: {MAX_SITEMAP_SIZE_BYTES + 1} bytes, "
        f"maximum allowed size is {MAX_SITEMAP_SIZE_BYTES} bytes."
    )


def test_check_oversized_sitemap_from_local_file(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr("checksitemap.fetcher.MAX_SITEMAP_SIZE_BYTES", 10)
    sitemap = tmp_path / "oversized_sitemap.xml"
    sitemap.write_bytes(b"01234567890")
    monkeypatch.setattr(sys, "argv", ["checksitemap", str(sitemap)])

    with pytest.raises(SystemExit) as exc_info:
        main()

    assert exc_info.value.code == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.strip() == (
        "Error: sitemap is too large: 11 bytes, maximum allowed size is 10 bytes."
    )


def test_fetch_rejects_oversized_sitemap_from_content_length(monkeypatch):
    monkeypatch.setattr("checksitemap.fetcher.MAX_SITEMAP_SIZE_BYTES", 10)
    response = make_response(b"", content_length=11)

    with patch("checksitemap.fetcher.requests.get", return_value=response) as get:
        with pytest.raises(SitemapTooLargeError) as exc_info:
            fetch_from_web("https://example.com/sitemap.xml")

    assert exc_info.value.msg == (
        "sitemap is too large: 11 bytes, maximum allowed size is 10 bytes."
    )
    get.assert_called_once_with(
        "https://example.com/sitemap.xml", allow_redirects=False, stream=True
    )


def test_fetch_rejects_oversized_sitemap_without_content_length(monkeypatch):
    monkeypatch.setattr("checksitemap.fetcher.MAX_SITEMAP_SIZE_BYTES", 10)
    response = make_response(b"01234567890")

    with patch("checksitemap.fetcher.requests.get", return_value=response):
        with pytest.raises(SitemapTooLargeError) as exc_info:
            fetch_from_web("https://example.com/sitemap.xml")

    assert exc_info.value.msg == (
        "sitemap is too large: 11 bytes, maximum allowed size is 10 bytes."
    )


def test_fetch_accepts_sitemap_within_size_limit(monkeypatch):
    monkeypatch.setattr("checksitemap.fetcher.MAX_SITEMAP_SIZE_BYTES", 10)
    response = make_response(b"<urlset/>")

    with patch("checksitemap.fetcher.requests.get", return_value=response):
        assert fetch_from_web("https://example.com/sitemap.xml") == "<urlset/>"
