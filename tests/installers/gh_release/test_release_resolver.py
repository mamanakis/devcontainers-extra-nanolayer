import io
import json
from contextlib import contextmanager
from urllib.error import HTTPError

import pytest

from nanolayer.installers.gh_release.resolvers import release_resolver
from nanolayer.installers.gh_release.resolvers.release_resolver import ReleaseResolver


@pytest.mark.parametrize(
    "tags,expected",
    [
        # Mixed v-prefixed and unprefixed tags (e.g., astral-sh/ruff, issue #16)
        (["v0.4.10", "0.5.0", "0.15.13"], "0.15.13"),
        # Latest tag keeps its original 'v' prefix (regression guard against PR #17)
        (["0.4.10", "v0.15.13"], "v0.15.13"),
        # Uppercase 'V' prefix handled the same way
        (["V0.4.10", "0.15.13"], "0.15.13"),
    ],
)
def test_get_latest_git_version_tag_mixed_v_prefix(
    monkeypatch: pytest.MonkeyPatch, tags: list[str], expected: str
) -> None:
    monkeypatch.setattr(
        ReleaseResolver,
        "get_version_tags",
        classmethod(lambda cls, repo, release_tag_regex=None: tags),
    )

    assert ReleaseResolver.get_latest_git_version_tag("astral-sh/ruff") == expected

def test_get_latest_git_version_tag_skips_prereleases_by_default(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tags = ["v32.0", "v32.1", "v33.0-rc1", "v33.0-rc2", "v31.0-beta.1"]
    monkeypatch.setattr(
        ReleaseResolver,
        "get_version_tags",
        classmethod(lambda cls, repo, release_tag_regex=None: tags),
    )

    assert (
        ReleaseResolver.get_latest_git_version_tag("protocolbuffers/protobuf")
        == "v32.1"
    )
    assert (
        ReleaseResolver.get_latest_git_version_tag(
            "protocolbuffers/protobuf", prerelease=True
        )
        == "v33.0-rc2"
    )


def test_get_latest_release_tag_skips_prerelease_and_draft_entries(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    payload = [
        {"tag_name": "v33.0-draft", "prerelease": False, "draft": True},
        {"tag_name": "v33.0-rc1", "prerelease": True, "draft": False},
        {"tag_name": "v32.1", "prerelease": False, "draft": False},
        {"tag_name": "v31.0", "prerelease": False, "draft": False},
    ]

    @contextmanager
    def _fake_urlopen(url: str):
        yield io.BytesIO(json.dumps(payload).encode("utf-8"))

    monkeypatch.setattr(release_resolver, "github_urlopen", _fake_urlopen)

    assert (
        ReleaseResolver.get_latest_release_tag("protocolbuffers/protobuf") == "v32.1"
    )
    assert (
        ReleaseResolver.get_latest_release_tag(
            "protocolbuffers/protobuf", prerelease=True
        )
        == "v33.0-rc1"
    )


def test_resolve_pinned_version_without_git_uses_github_api(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(ReleaseResolver, "_git_exists", classmethod(lambda cls: False))

    @contextmanager
    def _fake_urlopen(url: str):
        if url.endswith("/releases/tags/v1.2.3"):
            yield io.BytesIO(b'{"tag_name": "v1.2.3"}')
            return
        raise HTTPError(url, 404, "Not Found", hdrs=None, fp=None)

    monkeypatch.setattr(release_resolver, "github_urlopen", _fake_urlopen)

    assert ReleaseResolver.resolve("1.2.3", "example/repo") == "v1.2.3"
    with pytest.raises(ReleaseResolver.ReleaseResolverError):
        ReleaseResolver.resolve("9.9.9", "example/repo")
