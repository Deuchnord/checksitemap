#!/usr/bin/env python3

import os

from lxml import etree

from .utils import stderr, ERROR

SCHEMA_PATH = os.path.join(os.path.dirname(__file__), "sitemap.xsd")


def get_schema() -> etree.XMLSchema:
    return etree.XMLSchema(etree.parse(SCHEMA_PATH))


def validate_xml_schema(xml: str) -> bool:
    """Validate an XML document against the official sitemap 0.9 XSD."""
    try:
        document = etree.fromstring(xml.encode("utf-8") if isinstance(xml, str) else xml)
    except etree.XMLSyntaxError as e:
        stderr(f"invalid XML: {e}", ERROR)
        return False

    schema = get_schema()
    if schema.validate(document):
        return True

    for error in schema.error_log:
        stderr(error.message, ERROR)
    return False
