from math import isfinite

from flask import abort, request


def json_object():
    payload = request.get_json()
    if not isinstance(payload, dict):
        abort(400, "Send a JSON object.")
    return payload


def text_field(payload, key, label, limit, required=True):
    value = payload.get(key, "")
    if not isinstance(value, str) or len(value.strip()) > limit:
        abort(400, f"{label} must be at most {limit} characters.")
    value = value.strip()
    if required and not value:
        abort(400, f"{label} is required.")
    return value


def int_field(payload, key, label, minimum, maximum):
    value = payload.get(key)
    if type(value) is not int or not minimum <= value <= maximum:
        abort(400, f"{label} must be a whole number from {minimum} to {maximum}.")
    return value


def number_field(value, label, maximum):
    if type(value) not in (int, float) or not 0 <= value <= maximum or not isfinite(value):
        abort(400, f"{label} must be a number from 0 to {maximum}.")
    return value
