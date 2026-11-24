from flask import jsonify

def success_response(data=None, meta=None, status_code=200):
    """
    Standard LittleCare API success response wrapper.
    Conforms to specification §8.0:
    {
        "data": [...],
        "meta": { "page": 1, "page_size": 20, "total": 1248 }
    }
    """
    payload = {}
    if data is not None:
        payload["data"] = data
    if meta is not None:
        payload["meta"] = meta
    return jsonify(payload), status_code

def error_response(code="INTERNAL_ERROR", message="An error occurred", details=None, status_code=500):
    """
    Standard LittleCare API error response wrapper.
    Conforms to specification §8.0:
    {
        "error": {
            "code": "FORBIDDEN",
            "message": "...",
            "details": {...}
        }
    }
    """
    error_payload = {
        "error": {
            "code": code,
            "message": message,
            "details": details or {}
        }
    }
    return jsonify(error_payload), status_code
