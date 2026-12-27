#!/usr/bin/env python3

from unittest.mock import patch
from xml.etree import ElementTree

import pytest
from aurornis import run

from checksitemap import fetcher, sitemap
from checksitemap.exception import InvalidSitemapError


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


def test_local_sitemap_byte_limit(tmp_path, monkeypatch):
    monkeypatch.setattr(fetcher, "MAX_SITEMAP_BYTES", 4)
    path = tmp_path / "sitemap.xml"
    path.write_bytes("éé".encode())
    assert fetcher.get_sitemap(str(path)) == "éé"

    path.write_bytes("éé!".encode())
    with pytest.raises(InvalidSitemapError, match="4 bytes"):
        fetcher.get_sitemap(str(path))


def test_remote_sitemap_byte_limit(monkeypatch):
    monkeypatch.setattr(fetcher, "MAX_SITEMAP_BYTES", 4)

    def chunks():
        yield b"1234"
        yield b"5"
        pytest.fail("continued reading an oversized sitemap")

    with patch("checksitemap.fetcher.requests.get") as get:
        response = get.return_value
        response.headers = {"content-type": "text/xml"}
        response.iter_content.return_value = chunks()
        with pytest.raises(InvalidSitemapError, match="4 bytes"):
            fetcher.get_sitemap("https://example.org/sitemap.xml")
        assert get.call_args.kwargs["stream"]
        response.__exit__.assert_called_once()


def test_sitemap_url_limit(monkeypatch):
    monkeypatch.setattr(sitemap, "MAX_SITEMAP_URLS", 2)
    xml = ElementTree.fromstring(
        f'<urlset xmlns="{sitemap.XML_NAMESPACE}"><url/><url/></urlset>'
    )
    with patch("checksitemap.sitemap.is_url_correct", return_value=True) as check:
        assert sitemap.check_sitemap(xml) == (True, 2, 2)
        check.reset_mock()
        ElementTree.SubElement(xml, sitemap.XML_ETREE_NAMESPACE + "url")
        with pytest.raises(InvalidSitemapError, match="2 URLs"):
            sitemap.check_sitemap(xml)
        check.assert_not_called()
