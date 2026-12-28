#!/usr/bin/env python3

import os

from lxml import etree

from .utils import stderr, ERROR

SCHEMA_PATH = os.path.join(os.path.dirname(__file__), "sitemap.xsd")
SITEINDEX_SCHEMA_PATH = os.path.join(os.path.dirname(__file__), "siteindex.xsd")


def get_schema(path: str = SCHEMA_PATH) -> etree.XMLSchema:
    return etree.XMLSchema(etree.parse(path))


def _validate(xml: str, path: str) -> bool:
    try:
        document = etree.fromstring(xml.encode("utf-8") if isinstance(xml, str) else xml)
    except etree.XMLSyntaxError as e:
        stderr(f"invalid XML: {e}", ERROR)
        return False

    schema = get_schema(path)
    if schema.validate(document):
        return True

    for error in schema.error_log:
        stderr(error.message, ERROR)
    return False


def validate_xml_schema(xml: str) -> bool:
    """Validate a sitemap against the official sitemap 0.9 XSD."""
    return _validate(xml, SCHEMA_PATH)


def validate_siteindex_schema(xml: str) -> bool:
    """Validate a sitemap index against the official siteindex 0.9 XSD."""
    return _validate(xml, SITEINDEX_SCHEMA_PATH)
