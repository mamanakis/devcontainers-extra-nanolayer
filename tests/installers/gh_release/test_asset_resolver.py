from types import SimpleNamespace
from typing import Optional

import pytest

from nanolayer.installers.gh_release.resolvers.asset_resolver import AssetResolver
from nanolayer.utils.linux_information_desk import LinuxInformationDesk

STARSHIP_ASSETS = [
    "starship-aarch64-unknown-linux-musl.tar.gz",
    "starship-aarch64-unknown-linux-musl.tar.gz.sha256",
    "starship-arm-unknown-linux-musleabihf.tar.gz",
    "starship-arm-unknown-linux-musleabihf.tar.gz.sha256",
    "starship-x86_64-unknown-linux-gnu.tar.gz",
    "starship-x86_64-unknown-linux-musl.tar.gz",
    "starship-x86_64-apple-darwin.tar.gz",
]

RIPGREP_ASSETS = [
    "ripgrep-16.0.0-aarch64-apple-darwin.tar.gz",
    "ripgrep-16.0.0-aarch64-unknown-linux-gnu.tar.gz",
    "ripgrep-16.0.0-aarch64-unknown-linux-gnu.tar.gz.sha256",
    "ripgrep-16.0.0-armv7-unknown-linux-gnueabihf.tar.gz",
    "ripgrep-16.0.0-i686-unknown-linux-gnu.tar.gz",
    "ripgrep-16.0.0-powerpc64-unknown-linux-gnu.tar.gz",
    "ripgrep-16.0.0-riscv64gc-unknown-linux-gnu.tar.gz",
    "ripgrep-16.0.0-s390x-unknown-linux-gnu.tar.gz",
    "ripgrep-16.0.0-x86_64-apple-darwin.tar.gz",
    "ripgrep-16.0.0-x86_64-pc-windows-gnu.zip",
    "ripgrep-16.0.0-x86_64-pc-windows-msvc.zip",
    "ripgrep-16.0.0-x86_64-unknown-linux-musl.tar.gz",
    "ripgrep_16.0.0-1_amd64.deb",
]

PROTOC_ASSETS = [
    "protoc-29.3-linux-aarch_64.zip",
    "protoc-29.3-linux-ppcle_64.zip",
    "protoc-29.3-linux-s390_64.zip",
    "protoc-29.3-linux-x86_32.zip",
    "protoc-29.3-linux-x86_64.zip",
    "protoc-29.3-osx-aarch_64.zip",
    "protoc-29.3-osx-universal_binary.zip",
    "protoc-29.3-osx-x86_64.zip",
    "protoc-29.3-win32.zip",
    "protoc-29.3-win64.zip",
]

UV_ASSETS = [
    "uv-aarch64-unknown-linux-gnu.tar.gz",
    "uv-aarch64-unknown-linux-musl.tar.gz",
    "uv-arm-unknown-linux-musleabihf.tar.gz",
    "uv-armv7-unknown-linux-gnueabihf.tar.gz",
    "uv-powerpc64le-unknown-linux-gnu.tar.gz",
    "uv-riscv64gc-unknown-linux-gnu.tar.gz",
    "uv-s390x-unknown-linux-gnu.tar.gz",
    "uv-x86_64-unknown-linux-gnu.tar.gz",
    "uv-x86_64-unknown-linux-musl.tar.gz",
]


def _mock_env(
    monkeypatch: pytest.MonkeyPatch,
    arch: LinuxInformationDesk.Architecture,
    asset_names: list[str],
    distro: Optional[
        LinuxInformationDesk.LinuxReleaseID
    ] = LinuxInformationDesk.LinuxReleaseID.debian,
) -> None:
    monkeypatch.setattr(
        LinuxInformationDesk, "get_architecture", classmethod(lambda cls: arch)
    )
    monkeypatch.setattr(
        LinuxInformationDesk,
        "get_bitness",
        classmethod(lambda cls: LinuxInformationDesk.Bitness.B64BIT),
    )
    monkeypatch.setattr(
        LinuxInformationDesk,
        "get_release_id",
        classmethod(lambda cls, id_like=False: distro),
    )
    monkeypatch.setattr(
        AssetResolver,
        "_get_release_assets",
        classmethod(
            lambda cls, repo, release_version: [
                SimpleNamespace(name=n) for n in asset_names
            ]
        ),
    )


def test_arm64_prefers_aarch64_over_32bit_arm_eabihf(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _mock_env(monkeypatch, LinuxInformationDesk.Architecture.ARM64, STARSHIP_ASSETS)

    resolved = AssetResolver.resolve(
        repo="starship/starship",
        release_version="v1.27.0",
        binary_names=["starship"],
    )
    assert resolved.name == "starship-aarch64-unknown-linux-musl.tar.gz"


def test_x86_64_excludes_aarch64_assets(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _mock_env(
        monkeypatch,
        LinuxInformationDesk.Architecture.x86_64,
        [
            "starship-aarch64-unknown-linux-musl.tar.gz",
            "starship-x86_64-unknown-linux-gnu.tar.gz",
        ],
    )

    resolved = AssetResolver.resolve(
        repo="starship/starship",
        release_version="v1.27.0",
        binary_names=["starship"],
    )
    assert resolved.name == "starship-x86_64-unknown-linux-gnu.tar.gz"


def test_arm64_falls_back_to_generic_arm_when_no_arm64_asset(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _mock_env(
        monkeypatch,
        LinuxInformationDesk.Architecture.ARM64,
        [
            "tool-linux-arm.tar.gz",
            "tool-linux-amd64.tar.gz",
        ],
    )

    resolved = AssetResolver.resolve(
        repo="example/tool",
        release_version="v1.0.0",
        binary_names=["tool"],
    )
    assert resolved.name == "tool-linux-arm.tar.gz"

def test_arm64_selects_aarch64_and_excludes_riscv64_and_powerpc64(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _mock_env(monkeypatch, LinuxInformationDesk.Architecture.ARM64, RIPGREP_ASSETS)

    resolved = AssetResolver.resolve(
        repo="BurntSushi/ripgrep",
        release_version="16.0.0",
        binary_names=["rg"],
    )
    assert resolved.name == "ripgrep-16.0.0-aarch64-unknown-linux-gnu.tar.gz"


def test_arm64_rejects_foreign_architectures_when_arm64_asset_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _mock_env(
        monkeypatch,
        LinuxInformationDesk.Architecture.ARM64,
        [
            "tool-x86_64-unknown-linux-gnu.tar.gz",
            "tool-riscv64gc-unknown-linux-gnu.tar.gz",
            "tool-loongarch64-unknown-linux-gnu.tar.gz",
            "tool-powerpc64le-unknown-linux-gnu.tar.gz",
            "tool-armeb-unknown-linux-gnueabi.tar.gz",
            "tool-aarch64-unknown-freebsd.tar.gz",
        ],
    )

    with pytest.raises(AssetResolver.AssetResolverError, match="No matches found"):
        AssetResolver.resolve(
            repo="example/tool",
            release_version="v1.0.0",
            binary_names=["tool"],
        )


def test_protoc_underscore_arch_and_platform_filtering(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _mock_env(monkeypatch, LinuxInformationDesk.Architecture.ARM64, PROTOC_ASSETS)
    resolved_arm64 = AssetResolver.resolve(
        repo="protocolbuffers/protobuf",
        release_version="v29.3",
        binary_names=["protoc"],
    )
    assert resolved_arm64.name == "protoc-29.3-linux-aarch_64.zip"

    _mock_env(monkeypatch, LinuxInformationDesk.Architecture.x86_64, PROTOC_ASSETS)
    resolved_x86_64 = AssetResolver.resolve(
        repo="protocolbuffers/protobuf",
        release_version="v29.3",
        binary_names=["protoc"],
    )
    assert resolved_x86_64.name == "protoc-29.3-linux-x86_64.zip"


def test_arm64_prefers_gnu_on_debian_and_musl_on_alpine(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _mock_env(
        monkeypatch,
        LinuxInformationDesk.Architecture.ARM64,
        UV_ASSETS,
        distro=LinuxInformationDesk.LinuxReleaseID.debian,
    )
    resolved_debian = AssetResolver.resolve(
        repo="astral-sh/uv",
        release_version="0.6.0",
        binary_names=["uv"],
    )
    assert resolved_debian.name == "uv-aarch64-unknown-linux-gnu.tar.gz"

    _mock_env(
        monkeypatch,
        LinuxInformationDesk.Architecture.ARM64,
        UV_ASSETS,
        distro=LinuxInformationDesk.LinuxReleaseID.alpine,
    )
    resolved_alpine = AssetResolver.resolve(
        repo="astral-sh/uv",
        release_version="0.6.0",
        binary_names=["uv"],
    )
    assert resolved_alpine.name == "uv-aarch64-unknown-linux-musl.tar.gz"
