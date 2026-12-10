"""Upload a rankings JSON document to a configurable HTTP API."""

import json
import re
import urllib.error
import urllib.request
from urllib.parse import urlsplit


class RankingsUploadError(Exception):
    """Raised when a rankings upload cannot be completed."""


def upload_rankings_json(url, method, document, headers=None, timeout=20):
    """Send rankings JSON to an HTTP(S) endpoint and return its status and body."""

    if not isinstance(url, str):
        raise ValueError("Enter a valid website API URL.")
    parsed_url = urlsplit(url.strip())
    if (
        parsed_url.scheme not in ("http", "https")
        or not parsed_url.netloc
        or not parsed_url.hostname
        or parsed_url.username is not None
        or parsed_url.password is not None
    ):
        raise ValueError("The API URL must be a valid HTTP or HTTPS URL.")

    if not isinstance(method, str) or method.upper() not in ("POST", "PUT", "PATCH"):
        raise ValueError("Choose POST, PUT, or PATCH as the upload method.")
    method = method.upper()

    if headers is None:
        headers = {}
    if not isinstance(headers, dict):
        raise ValueError("Custom headers must be a JSON object.")

    request_headers = {
        "Accept": "application/json",
        "Content-Type": "application/json; charset=utf-8"
    }
    # urllib controls these transport headers; allowing overrides can corrupt requests.
    restricted_headers = {
        "connection", "content-length", "host", "transfer-encoding"
    }
    for name, value in headers.items():
        if (
            not isinstance(name, str)
            or not re.fullmatch(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+", name)
        ):
            raise ValueError("Every custom header must have a valid name.")
        if not isinstance(value, str) or "\r" in value or "\n" in value:
            raise ValueError(f"Header '{name}' must have a single-line text value.")
        if name.casefold() in restricted_headers:
            raise ValueError(f"The '{name}' header is managed by the uploader.")
        request_headers[name] = value

    try:
        payload = json.dumps(
            document,
            ensure_ascii=False,
            allow_nan=False
        ).encode("utf-8")
    except (TypeError, ValueError) as error:
        raise ValueError(f"The rankings document is not valid JSON: {error}") from error

    request = urllib.request.Request(
        parsed_url.geturl(),
        data=payload,
        headers=request_headers,
        method=method
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            # Keep unexpected server responses useful without showing an unbounded body.
            body = response.read(4096).decode("utf-8", errors="replace")
            if not 200 <= response.status < 300:
                detail = f": {body.strip()}" if body.strip() else ""
                raise RankingsUploadError(
                    f"The website returned an unexpected HTTP status "
                    f"({response.status}){detail}"
                )
            return response.status, body
    # HTTPError is a URLError subclass, so handle it first to retain the status and body.
    except urllib.error.HTTPError as error:
        body = error.read(4096).decode("utf-8", errors="replace").strip()
        detail = f": {body}" if body else ""
        raise RankingsUploadError(
            f"The website rejected the upload (HTTP {error.code}){detail}"
        ) from error
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        raise RankingsUploadError(f"Could not upload rankings: {error}") from error
