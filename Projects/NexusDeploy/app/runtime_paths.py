import os
import sys
from pathlib import Path


APP_NAME = "NexusDeploy"


def is_frozen():
    return bool(getattr(sys, "frozen", False))


def project_dir():
    return Path(__file__).resolve().parents[1]


def resource_path(*parts):
    root = (
        Path(getattr(sys, "_MEIPASS"))
        if is_frozen() and getattr(sys, "_MEIPASS", None)
        else project_dir()
    )
    return root.joinpath(*parts)


def data_dir():
    override = os.environ.get("NEXUSDEPLOY_DATA_DIR")
    if override:
        root = Path(override).expanduser().resolve()
    elif is_frozen():
        local_app_data = os.environ.get("LOCALAPPDATA")
        base = Path(local_app_data) if local_app_data else Path.home() / "AppData" / "Local"
        root = base / APP_NAME
    else:
        root = project_dir()

    root.mkdir(parents=True, exist_ok=True)
    return root


def database_path():
    data_dir().mkdir(parents=True, exist_ok=True)
    return data_dir() / "nexusdeploy.db"


def package_dir():
    path = data_dir() / "uploads" / "packages"
    path.mkdir(parents=True, exist_ok=True)
    return path


def baseline_dir():
    path = data_dir() / "data" / "deployment_baselines"
    path.mkdir(parents=True, exist_ok=True)
    return path


def psexec_path():
    return resource_path("tools", "PsExec64.exe")
