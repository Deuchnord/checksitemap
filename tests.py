#!/usr/bin/env python3

from aurornis import run
from requests import Response

from checksitemap import validate_sitemap
from checksitemap.sitemap import XML_NAMESPACE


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


def mock_sitemaps(monkeypatch, documents):
    def get(url, **kwargs):
        response = Response()
        response.url = url
        response.status_code = 200 if url in documents else 404
        response.headers["content-type"] = "application/xml"
        response._content = documents.get(url, "").encode()
        return response

    monkeypatch.setattr("checksitemap.fetcher.requests.get", get)
    monkeypatch.setattr("checksitemap.sitemap.validate_url", lambda url: True)


def test_sitemap_index_totals(monkeypatch, capsys):
    index = "https://example.org/index.xml"
    first = "https://example.org/one.xml"
    second = "https://example.org/two.xml"
    url = "<url><loc>https://example.org/page</loc></url>"
    mock_sitemaps(
        monkeypatch,
        {
            index: f'<sitemapindex xmlns="{XML_NAMESPACE}">'
            f"<sitemap><loc>{first}</loc><lastmod>2021-10-08</lastmod></sitemap>"
            f"<sitemap><loc>{second}</loc></sitemap></sitemapindex>",
            first: f'<urlset xmlns="{XML_NAMESPACE}">{url}</urlset>',
            second: f'<urlset xmlns="{XML_NAMESPACE}">{url}{url}</urlset>',
        },
    )

    assert validate_sitemap(index)
    assert capsys.readouterr().out == "3 of 3 URLs (100%) passed.\n"


def test_sitemap_index_continues_after_errors(monkeypatch, capsys):
    index = "https://example.org/index.xml"
    mock_sitemaps(
        monkeypatch,
        {
            index: f'<sitemapindex xmlns="{XML_NAMESPACE}">'
            "<sitemap><loc>https://example.org/missing.xml</loc></sitemap>"
            "<sitemap><loc>https://example.org/broken.xml</loc></sitemap>"
            "<sitemap><loc>https://example.org/pages.xml</loc></sitemap></sitemapindex>",
            "https://example.org/broken.xml": "<urlset>",
            "https://example.org/pages.xml": f'<urlset xmlns="{XML_NAMESPACE}">'
            "<url/><url><loc>https://example.org/</loc></url></urlset>",
        },
    )

    assert not validate_sitemap(index)
    output = capsys.readouterr()
    assert "missing.xml" in output.err
    assert "broken.xml" in output.err
    assert "1 of 2 URLs (50%) passed." in output.out


def test_sitemap_index_rejects_invalid_locations_and_nested_indexes(
    monkeypatch, capsys
):
    index = "https://example.org/index.xml"
    xml = f'<sitemapindex xmlns="{XML_NAMESPACE}">'
    mock_sitemaps(
        monkeypatch,
        {
            index: xml
            + "<sitemap/><sitemap><loc>file:///local.xml</loc></sitemap>"
            + "<sitemap><loc>https://other.example/map.xml</loc></sitemap>"
            + f"<sitemap><loc>{index}</loc></sitemap></sitemapindex>",
        },
    )

    assert not validate_sitemap(index)
    output = capsys.readouterr()
    assert output.err.count("invalid <loc>") == 3
    assert "expected <urlset>" in output.err
    assert "0 of 0 URLs (0%) passed." in output.out


def test_empty_local_sitemap_index(tmp_path, capsys):
    index = tmp_path / "index.xml"
    index.write_text(f'<sitemapindex xmlns="{XML_NAMESPACE}"/>')

    assert not validate_sitemap(str(index))
    output = capsys.readouterr()
    assert "empty sitemap index" in output.err
    assert "0 of 0 URLs (0%) passed." in output.out
