"""Browser origins accepted by the local server and an optional HTTPS proxy."""

import os
import re
from urllib.parse import urlsplit

LOCAL_HOSTS = ("localhost", "127.0.0.1", "testserver")


def public_origin(value):
    if not value:
        return ""
    url = urlsplit(value.strip().lower())
    if (
        url.scheme != "https"
        or not re.fullmatch(r"[a-z0-9][a-z0-9.-]*(?::[0-9]+)?", url.netloc)
        or url.hostname in LOCAL_HOSTS
        or url.port == 0
        or url.path not in ("", "/")
        or url.query
        or url.fragment
    ):
        raise ValueError(
            "MOTIVE_PUBLIC_ORIGIN must be an HTTPS origin such as https://demo.example.org"
        )
    return f"https://{url.hostname}" + (
        f":{url.port}" if url.port not in (None, 443) else ""
    )


def configured_origin(env):
    # Render supplies the externally visible address even behind its HTTP proxy.
    value = env.get("MOTIVE_PUBLIC_ORIGIN") or env.get("RENDER_EXTERNAL_URL")
    if not value and env.get("RENDER_EXTERNAL_HOSTNAME"):
        value = "https://" + env["RENDER_EXTERNAL_HOSTNAME"]
    return public_origin(value)


PUBLIC_ORIGIN = configured_origin(os.environ)
ALLOWED_HOSTS = [*LOCAL_HOSTS]
if PUBLIC_ORIGIN:
    ALLOWED_HOSTS.append(urlsplit(PUBLIC_ORIGIN).hostname)


def expected_origin(connection):
    host = connection.headers.get("host", "").lower()
    if host.split(":")[0] in LOCAL_HOSTS:
        scheme = "https" if connection.url.scheme in ("https", "wss") else "http"
        return f"{scheme}://{host}"
    if PUBLIC_ORIGIN and f"https://{host}" == PUBLIC_ORIGIN:
        return PUBLIC_ORIGIN
    return None
