#!/usr/bin/env python3

"""Sitemap index support (issue #5)."""

from .utils import stderr, ERROR, NOTICE
from .sitemap import XML_NAMESPACE, XML_ETREE_NAMESPACE, MAX_URLS

MAX_SITEMAPS = MAX_URLS  # the protocol allows 50,000 <sitemap> entries too
INDEX_TAG = XML_ETREE_NAMESPACE + "sitemapindex"
SITEMAP_TAG = XML_ETREE_NAMESPACE + "sitemap"


def is_sitemap_index(tree) -> bool:
    """Whether the parsed document is a ``<sitemapindex>``."""
    return tree.tag == INDEX_TAG


def check_sitemap_index(tree):
    """Validate a sitemap index and return ``(valid, locs)``.

    Each ``<sitemap>`` must carry a ``<loc>``. Per the protocol an index may
    reference at most 50,000 sitemaps.
    """
    valid = True
    locs = []
    n_sitemaps = 0

    if not tree.tag.startswith(XML_ETREE_NAMESPACE):
        stderr(
            f'missing XML namespace on <sitemapindex> tag: add the xmlns="{XML_NAMESPACE}" attribute.'
        )
        valid = False

    for entry in tree:
        n_sitemaps += 1
        if n_sitemaps > MAX_SITEMAPS:
            stderr(
                f"too many sitemaps: index contains more than {MAX_SITEMAPS} "
                "entries (maximum allowed by the sitemap protocol).",
                ERROR,
            )
            return False, locs

        if entry.tag != SITEMAP_TAG:
            stderr(
                "invalid tag <%s>, expected <sitemap>"
                % entry.tag.replace(XML_ETREE_NAMESPACE, ""),
                ERROR,
            )
            valid = False
            continue

        loc = None
        for prop in entry:
            tag = prop.tag.replace(XML_ETREE_NAMESPACE, "")
            if tag == "loc":
                loc = (prop.text or "").strip()
            elif tag not in ["lastmod"]:
                stderr("invalid <%s> tag in <sitemap> entry!" % tag, ERROR)
                valid = False

        if not loc:
            stderr("sitemap entry n°%d has no mandatory <loc> tag!" % n_sitemaps, ERROR)
            valid = False
        else:
            locs.append(loc)

    return valid, locs


def collect_locs(tree):
    """Return every ``<loc>`` of a regular sitemap (for robots checks)."""
    locs = []
    for item in tree:
        for prop in item:
            if prop.tag.replace(XML_ETREE_NAMESPACE, "") == "loc" and prop.text:
                locs.append(prop.text.strip())
    return locs
