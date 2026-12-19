import json
import shlex
from pathlib import Path
from types import SimpleNamespace

import pytest

from nanolayer.installers.devcontainer_feature.oci_feature import OCIFeature
from nanolayer.installers.devcontainer_feature.oci_feature_installer import (
    OCIFeatureInstaller,
)
from nanolayer.utils.invoker import Invoker
from nanolayer.utils.linux_information_desk import LinuxInformationDesk


def test_installer_reads_and_runs_the_same_staged_feature(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    feature_ref = "registry.example.invalid/example/features/demo:1.0.0"
    calls: list[Path] = []
    profile_dir = tmp_path / "profile.d"
    script = "#!/bin/sh\necho stored artifact\n"

    def download_and_extract(oci_feature_ref: str, output_dir: str) -> None:
        assert oci_feature_ref == feature_ref
        stage = Path(output_dir)
        calls.append(stage)
        assert len(calls) == 1, "The feature must not be fetched again after parsing"
        (stage / "devcontainer-feature.json").write_text(
            json.dumps(
                {
                    "id": "demo",
                    "version": "1.0.0",
                    "options": {"enabled": {"type": "boolean", "default": True}},
                    "containerEnv": {"NANOLAYER_FIXTURE": "staged"},
                    "entrypoint": "echo fixture-entrypoint",
                }
            ),
            encoding="utf-8",
        )
        (stage / "install.sh").write_text(script, encoding="utf-8")

    invoked: list[str] = []

    def invoke(command: str) -> int:
        if not invoked:
            assert shlex.split(command)[:2] == ["cd", str(calls[0])]
            assert (calls[0] / "install.sh").read_text(encoding="utf-8") == script
            assert 'ENABLED="true"' in command and command.endswith("./install.sh")
        invoked.append(command)
        return 0

    monkeypatch.setattr(
        OCIFeature, "download_and_extract", staticmethod(download_and_extract)
    )
    monkeypatch.setattr(
        LinuxInformationDesk, "has_root_privileges", staticmethod(lambda: True)
    )
    monkeypatch.setattr(
        OCIFeatureInstaller,
        "_resolve_remote_user",
        classmethod(lambda cls, name: SimpleNamespace(pw_name="root", pw_dir="/root")),
    )
    monkeypatch.setattr(OCIFeatureInstaller, "_PROFILE_DIR", profile_dir)
    monkeypatch.setattr(Invoker, "invoke", staticmethod(invoke))

    OCIFeatureInstaller.install(feature_ref, invoke_entrypoint=True)

    assert len(calls) == 1 and not calls[0].exists()
    assert len(invoked) == 2 and invoked[1] == "echo fixture-entrypoint"
    assert "export NANOLAYER_FIXTURE=staged" in (
        profile_dir / "nanolayer-demo.sh"
    ).read_text(encoding="utf-8")
