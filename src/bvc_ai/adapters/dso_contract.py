"""Pinned official Ontsluiten 2.13.1 contract; no runtime schema download."""
from datetime import date, datetime
import hashlib
import json
import re
from pathlib import Path
from bvc_ai.adapters.dso_diagnostics import mark, validation_error

CONTRACT_URL = 'https://service.omgevingswet.overheid.nl/publiek/omgevingsinformatie/api/ontsluiten/v2/openapi.json'
CONTRACT_VERSION = '2.13.1'
CONTRACT_SHA256 = '4b2c33dc2a91a8c9073042978636f5222802395c3f1664b82c0c425eb126e0b4'


# Officiele DSO-regel (functionele documentatie Presenteren v8, 16 april 2025):
# alle niet-alfanumerieke tekens worden een underscore. Besluit Seth 8 december 2026.
# De letterlijke identificatie blijft bewaard; dit is alleen een padsegment.
def uri_identificatie(identity):
    if type(identity) is not str or not identity:
        reject('DOCUMENT_IDENTITY')
    return re.sub(r'[^A-Za-z0-9]', '_', identity)


def reject(code='UNKNOWN'):
    raise validation_error(ValueError('Invalid or unsupported DSO contract data'), code)


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False,
                      separators=(',', ':'), allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def date_value(value, *, timestamp=False):
    if type(value) is not str:
        reject('VALUE_CONSTRAINT')
    if timestamp and not re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,9})?(?:Z|[+-]\d{2}:\d{2})', value):
        reject('VALUE_CONSTRAINT')
    try:
        parsed = datetime.fromisoformat(value) if timestamp else date.fromisoformat(value)
        valid = (parsed.tzinfo is not None and 'T' in value) if timestamp else parsed.isoformat() == value
    except (ValueError, TypeError):
        reject('VALUE_CONSTRAINT')
    if not valid:
        reject('VALUE_CONSTRAINT')
    return parsed


def read_json(body):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                reject()
            result[key] = value
        return result
    def constant(_):
        reject()
    try:
        return json.loads(body, object_pairs_hook=unique, parse_constant=constant)
    except (ValueError, UnicodeError, RecursionError):
        raise validation_error(ValueError('Invalid DSO JSON'), 'RESPONSE_STRUCTURE') from None


def contract():
    path = Path(__file__).resolve().parents[3] / 'docs/contracts/dso/ontsluiten-v2.openapi.json'
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != CONTRACT_SHA256:
        raise mark(ValueError('Changed pinned DSO contract'), 'validatie', 'CONTRACT_VERSION_MISMATCH')
    return json.loads(raw)


def validate(value, schema, spec):
    """Strict supported object subset of the pinned OAS (no remote refs).

    Unknown properties fail closed even where OAS leaves them open. The discovery
    response uses refs, objects, arrays, scalar types, enums and date formats only.
    """
    if '$ref' in schema:
        ref = schema['$ref'].split('/')
        if ref[:3] != ['#', 'components', 'schemas']:
            reject()
        return validate(value, spec['components']['schemas'][ref[3]], spec)
    if value is None and schema.get('nullable'):
        return
    kind = schema.get('type', 'object' if 'properties' in schema else None)
    if kind == 'object':
        if type(value) is not dict or not set(schema.get('required', [])) <= value.keys():
            reject('RESPONSE_STRUCTURE' if type(value) is not dict else 'REQUIRED_FIELD')
        properties = schema.get('properties', {})
        for key, item in value.items():
            child = properties.get(key, schema.get('additionalProperties'))
            if type(child) is not dict:
                reject('UNKNOWN_PROPERTY')
            validate(item, child, spec)
    elif kind == 'array':
        if type(value) is not list or len(value) < schema.get('minItems', 0):
            reject('RESPONSE_STRUCTURE' if type(value) is not list else 'VALUE_CONSTRAINT')
        if schema.get('uniqueItems') and len({canonical(v) for v in value}) != len(value):
            reject('VALUE_CONSTRAINT')
        for item in value:
            validate(item, schema['items'], spec)
    elif kind == 'string':
        if type(value) is not str or not value.strip():
            reject('RESPONSE_STRUCTURE' if type(value) is not str else 'EMPTY_STRING')
        if schema.get('format') in ('date', 'date-time'):
            date_value(value, timestamp=schema['format'] == 'date-time')
    elif kind == 'integer':
        if type(value) is not int:
            reject('RESPONSE_STRUCTURE')
    elif kind == 'boolean':
        if type(value) is not bool:
            reject('RESPONSE_STRUCTURE')
    else:
        reject()
    if 'enum' in schema and value not in schema['enum']:
        reject('VALUE_CONSTRAINT')
