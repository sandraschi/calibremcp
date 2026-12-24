"""The installed app keeps to its own port and folder, and one version is used everywhere."""

import json
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

from calibre_mcp import runtime
from calibre_mcp._version import __version__
from calibre_mcp.config_discovery import CalibreConfigDiscovery
from calibre_mcp.library_paths import configured_library_path, discover_local_libraries

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def clean_env(monkeypatch):
    for name in ("PORT", "MCP_PORT", "WEB_PORT", "CALIBRE_TAURI", "CALIBRE_MCP_DATA_DIR"):
        monkeypatch.delenv(name, raising=False)
    return monkeypatch


def test_source_checkout_uses_the_dev_port_and_the_repo_folder(clean_env):
    assert runtime.backend_port() == 10720
    assert runtime.data_dir() == ROOT


def test_installed_copy_never_uses_the_dev_port_or_the_unpack_folder(clean_env, tmp_path):
    clean_env.setattr(sys, "frozen", True, raising=False)
    clean_env.setenv("LOCALAPPDATA", str(tmp_path))
    assert runtime.backend_port() == runtime.INSTALLED_PORT != 10720
    assert runtime.data_dir() == tmp_path / "calibre-mcp"


def test_desktop_app_port_wins_over_a_copied_env_file(clean_env):
    clean_env.setenv("PORT", "10720")
    clean_env.setenv("MCP_PORT", "11328")
    assert runtime.backend_port() == 10720
    clean_env.setenv("CALIBRE_TAURI", "1")
    assert runtime.backend_port() == 11328


def test_data_folder_can_be_set(clean_env, tmp_path):
    clean_env.setenv("CALIBRE_MCP_DATA_DIR", str(tmp_path))
    assert runtime.data_dir() == tmp_path


@pytest.mark.parametrize("value", ["", "  ", "${user_config.calibre_library_path}"])
def test_library_setting_left_empty_is_not_a_folder(monkeypatch, tmp_path, value):
    (tmp_path / "metadata.db").write_bytes(b"")
    monkeypatch.chdir(tmp_path)  # Path("") is the current folder
    monkeypatch.setenv("CALIBRE_LIBRARY_PATH", value)
    assert configured_library_path() is None
    assert discover_local_libraries() == {}
    assert CalibreConfigDiscovery()._discover_from_environment() == {}


@pytest.mark.asyncio
async def test_api_docs_point_at_this_copy(clean_env):
    from calibre_mcp.tools.system.manage_system import show_api_docs

    clean_env.setenv("PORT", "45678")
    result = await getattr(show_api_docs, "fn", show_api_docs)()
    assert result["backend_port"] == 45678
    assert result["swagger_ui"] == "http://localhost:45678/docs"
    assert result["webapp_url"].startswith("http://localhost:45678/")


def _version_in(rel: str) -> str:
    text = (ROOT / rel).read_text(encoding="utf-8")
    if rel.endswith("Cargo.toml"):
        return tomllib.loads(text)["package"]["version"]
    if rel.endswith(".toml"):
        return tomllib.loads(text)["project"]["version"]
    if rel == "glama.json":
        return re.search(r'"version":\s*"([^"]+)"', text).group(1)
    return json.loads(text)["version"]


@pytest.mark.parametrize(
    "rel",
    [
        "pyproject.toml",
        "manifest.json",
        "server.json",
        "glama.json",
        ".claude-plugin/plugin.json",
        "mcpb/manifest.json",
        "mcpb/pyproject.toml",
        "native/Cargo.toml",
        "native/package.json",
        "native/tauri.conf.json",
    ],
)
def test_every_file_names_the_same_version(rel):
    assert _version_in(rel) == __version__


def test_native_shell_uses_the_installed_port():
    source = (ROOT / "native/src/backend.rs").read_text(encoding="utf-8")
    assert f"BACKEND_PORT: u16 = {runtime.INSTALLED_PORT};" in source


def test_server_reports_its_own_version_and_the_manifests_list_its_tools():
    # A server of its own: other tests load beta tools into this process
    code = (
        "import asyncio, json; from calibre_mcp.server import mcp; from calibre_mcp.tools import register_tools; "
        "register_tools(mcp); tools = asyncio.run(mcp.list_tools()); "
        "print(json.dumps([mcp.version, [t.name for t in tools]]))"
    )
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src")}
    run = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, timeout=120)
    version, names = json.loads(run.stdout.strip().splitlines()[-1])
    assert version == __version__
    live = set(names)
    for rel in ("manifest.json", "mcpb/manifest.json"):
        manifest = json.loads((ROOT / rel).read_text(encoding="utf-8"))
        assert {tool["name"] for tool in manifest["tools"]} == live, rel
        env = manifest["server"]["mcp_config"]["env"]
        assert env["CALIBRE_LIBRARY_PATH"] == "${user_config.calibre_library_path}", rel
