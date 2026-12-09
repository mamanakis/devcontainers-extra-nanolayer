import pytest

from nanolayer.installers.apk.apk_installer import ApkInstaller
from nanolayer.utils.invoker import Invoker
from nanolayer.utils.linux_information_desk import LinuxInformationDesk


def test_apk_installer_delete_invokes_apk_del_on_alpine(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    invoked: list[str] = []
    monkeypatch.setattr(
        LinuxInformationDesk,
        "get_release_id",
        classmethod(
            lambda cls, id_like=False: LinuxInformationDesk.LinuxReleaseID.alpine
        ),
    )
    monkeypatch.setattr(
        Invoker,
        "invoke",
        staticmethod(lambda command, **kwargs: invoked.append(command) or 0),
    )

    ApkInstaller.delete(["jq", "curl"])
    assert invoked == ["apk del jq curl"]


def test_apk_installer_delete_rejects_non_alpine(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        LinuxInformationDesk,
        "get_release_id",
        classmethod(
            lambda cls, id_like=False: LinuxInformationDesk.LinuxReleaseID.debian
        ),
    )

    with pytest.raises(AssertionError, match="alpine"):
        ApkInstaller.delete(["jq"])
