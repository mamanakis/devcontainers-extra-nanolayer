import os
import urllib.error
import urllib.request
from pathlib import Path
from typing import Optional

GITHUB_TOKEN_ENV_VARS = ("GITHUB_TOKEN", "GH_TOKEN")
GITHUB_TOKEN_SECRET_PATHS = (
    "/run/secrets/GITHUB_TOKEN",
    "/run/secrets/GH_TOKEN",
    "/run/secrets/github_token",
)


def resolve_github_token() -> Optional[str]:
    for env_name in GITHUB_TOKEN_ENV_VARS:
        value = os.environ.get(env_name, "").strip()
        if value:
            return value

    for secret_file in GITHUB_TOKEN_SECRET_PATHS:
        secret_path = Path(secret_file)
        try:
            if secret_path.is_file():
                value = secret_path.read_text(encoding="utf-8").strip()
                if value:
                    return value
        except OSError:
            continue

    return None


def get_github_headers(
    extra_headers: Optional[dict[str, str]] = None,
    include_auth: bool = True,
) -> dict[str, str]:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "nanolayer",
    }
    if include_auth:
        token = resolve_github_token()
        if token:
            headers["Authorization"] = f"Bearer {token}"
    if extra_headers:
        headers.update(extra_headers)
    return headers


def github_urlopen(url: str, extra_headers: Optional[dict[str, str]] = None):
    headers = get_github_headers(extra_headers, include_auth=True)
    request = urllib.request.Request(url=url, headers=headers)
    try:
        return urllib.request.urlopen(request)  # nosec
    except urllib.error.HTTPError as exc:
        if exc.code == 401 and "Authorization" in headers:
            fallback_headers = get_github_headers(extra_headers, include_auth=False)
            fallback_req = urllib.request.Request(url=url, headers=fallback_headers)
            return urllib.request.urlopen(fallback_req)  # nosec
        raise
