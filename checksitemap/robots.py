#!/usr/bin/env python3

"""Helpers for the ``robots.txt``-related checks (issue #4)."""

import re
from urllib.parse import urlparse, urlunparse

import requests

from .utils import stderr, NOTICE

SITEMAP_DIRECTIVE = re.compile(r"^\s*sitemap\s*:\s*(\S+)\s*$", re.IGNORECASE)
USER_AGENT_DIRECTIVE = re.compile(r"^\s*user-agent\s*:\s*(.*?)\s*$", re.IGNORECASE)
DISALLOW_DIRECTIVE = re.compile(r"^\s*disallow\s*:\s*(.*?)\s*$", re.IGNORECASE)


def robots_url(url: str) -> str:
    """Return the ``/robots.txt`` URL for any URL of the same origin."""
    parsed = urlparse(url)
    return urlunparse((parsed.scheme, parsed.netloc, "/robots.txt", "", "", ""))


def fetch_robots_txt(url: str) -> str:
    """Fetch ``/robots.txt`` for the origin of ``url``.

    Returns an empty string when it is unavailable; robots checks are advisory
    and must never turn a working sitemap validation into a failure.
    """
    try:
        response = requests.get(robots_url(url), timeout=10)
        if response.status_code != 200:
            return ""
        return response.text
    except requests.exceptions.RequestException:
        return ""


def parse_sitemaps(text: str) -> list:
    """Return the URLs declared through ``Sitemap:`` directives."""
    sitemaps = []
    for line in text.splitlines():
        match = SITEMAP_DIRECTIVE.match(line)
        if match:
            sitemaps.append(match.group(1))
    return sitemaps


def parse_disallow(text: str) -> list:
    """Return ``Disallow`` prefixes applying to the generic ``User-agent: *``."""
    rules = []
    applies = False
    saw_agent = False
    for line in text.splitlines():
        agent = USER_AGENT_DIRECTIVE.match(line)
        if agent:
            applies = agent.group(1).strip() == "*"
            saw_agent = True
            continue
        disallow = DISALLOW_DIRECTIVE.match(line)
        if disallow and (applies or not saw_agent):
            prefix = disallow.group(1).split("#", 1)[0].strip()
            if prefix:
                rules.append(prefix)
    return rules


def is_disallowed(url: str, rules: list) -> bool:
    """Whether ``url`` matches one of the ``Disallow`` prefixes."""
    path = urlparse(url).path or "/"
    return any(path.startswith(prefix) for prefix in rules)


def declared_sitemap(text: str, fallback_url: str) -> str:
    """First ``Sitemap:`` URL, falling back to the historical sitemap.xml URL."""
    declared = parse_sitemaps(text)
    return declared[0] if declared else fallback_url


def check_robots(sitemap_url: str, locs: list) -> None:
    """Report sitemap declarations and disallowed sitemap URLs (issue #4).

    All findings are advisory (Notice / Warning); they never change the exit
    code of the validation.
    """
    if not re.match(r"^https?://", sitemap_url):
        return

    text = fetch_robots_txt(sitemap_url)
    if not text:
        return

    declared = parse_sitemaps(text)
    if declared and not any(sitemap_url.rstrip("/") == d.rstrip("/") for d in declared):
        stderr(
            "sitemap is not referenced in robots.txt (declared: %s)."
            % ", ".join(declared),
            NOTICE,
        )
    elif not declared:
        stderr("no Sitemap directive found in robots.txt.", NOTICE)

    rules = parse_disallow(text)
    for loc in locs:
        if is_disallowed(loc, rules):
            stderr(
                'location "%s" is listed in the sitemap but disallowed by robots.txt.'
                % loc,
            )
