import json
import pwd
from pathlib import Path
from typing import Union

import pytest

from nanolayer.installers.devcontainer_feature.models.devcontainer_feature import (
    Feature,
)
from nanolayer.installers.devcontainer_feature.oci_feature import OCIFeature
from nanolayer.installers.devcontainer_feature.oci_feature_installer import (
    OCIFeatureInstaller,
)
from nanolayer.utils.invoker import Invoker
from nanolayer.utils.linux_information_desk import LinuxInformationDesk

SAMPLE_FEATURE_JSON = {
    "id": "sample-feature",
    "version": "1.2.3",
    "name": "Sample Feature",
    "options": {
        "greeting": {
            "type": "string",
            "default": "hello",
            "proposals": ["hello", "hi"],
        },
        "choice": {
            "type": "string",
            "default": "alpha",
            "enum": ["alpha", "beta"],
        },
        "enabled": {
            "type": "boolean",
            "default": True,
        },
    },
    "containerEnv": {
        "SAMPLE_ENV": "sample_val",
    },
    "entrypoint": "/usr/local/share/sample-init.sh",
}


def test_oci_feature_loads_json_and_resolves_default_options(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    def _fake_extract(oci_feature_ref: str, output_dir: Union[str, Path]) -> None:
        Path(output_dir, OCIFeature.DEVCONTAINER_JSON_FILENAME).write_text(
            json.dumps(SAMPLE_FEATURE_JSON), encoding="utf-8"
        )

    monkeypatch.setattr(OCIFeature, "download_and_extract", staticmethod(_fake_extract))

    feature_obj = OCIFeature.get_devcontainer_feature_obj(
        "ghcr.io/example/features/sample-feature:1"
    )
    assert isinstance(feature_obj, Feature)
    assert feature_obj.id == "sample-feature"

    resolved = OCIFeatureInstaller._resolve_options(
        feature_obj=feature_obj,
        options={"choice": "beta", "greeting": ""},
    )
    assert resolved == {
        "greeting": "hello",
        "choice": "beta",
        "enabled": True,
    }


def test_oci_feature_installer_writes_profile_env_and_invokes_entrypoint(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    feature_obj = Feature.model_validate(SAMPLE_FEATURE_JSON)
    profile_dir = tmp_path / "profile.d"
    invoked_commands: list[str] = []

    monkeypatch.setattr(OCIFeatureInstaller, "_PROFILE_DIR", str(profile_dir))
    monkeypatch.setattr(
        LinuxInformationDesk, "has_root_privileges", staticmethod(lambda: True)
    )
    monkeypatch.setattr(
        OCIFeature,
        "get_devcontainer_feature_obj",
        staticmethod(lambda oci_feature_ref: feature_obj),
    )
    monkeypatch.setattr(
        OCIFeature,
        "download_and_extract",
        staticmethod(
            lambda oci_feature_ref, output_dir: Path(output_dir, "install.sh").write_text(
                "#!/bin/sh\nexit 0\n", encoding="utf-8"
            )
        ),
    )
    monkeypatch.setattr(
        OCIFeatureInstaller,
        "_resolve_remote_user",
        classmethod(
            lambda cls, remote_user_name=None: pwd.struct_passwd(
                ("vscode", "x", 1000, 1000, "", "/home/vscode", "/bin/bash")
            )
        ),
    )
    monkeypatch.setattr(
        Invoker,
        "invoke",
        staticmethod(lambda command, **kwargs: invoked_commands.append(command) or 0),
    )

    OCIFeatureInstaller.install(
        feature_ref="ghcr.io/example/features/sample-feature:1",
        options={},
        remote_user="vscode",
        invoke_entrypoint=True,
    )

    assert len(invoked_commands) == 2
    assert 'GREETING="hello"' in invoked_commands[0]
    assert 'ENABLED="true"' in invoked_commands[0]
    assert '_REMOTE_USER="vscode"' in invoked_commands[0]
    assert invoked_commands[1] == "/usr/local/share/sample-init.sh"

    profile_script = profile_dir / "nanolayer-sample-feature.sh"
    assert profile_script.is_file()
    assert "export SAMPLE_ENV=sample_val" in profile_script.read_text(encoding="utf-8")
