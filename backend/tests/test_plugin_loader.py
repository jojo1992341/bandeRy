"""
tests/test_plugin_loader.py

Tests unitaires du système de plugins : chargement dynamique, exécution
des hooks, isolation des erreurs (un plugin cassé ne doit jamais
interrompre le pipeline principal).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from app.plugins.loader import PluginManager
from app.domain.models import Project, RythmoSegment, TranscriptWord


VALID_PLUGIN_SOURCE = '''
from app.plugins.base import RythmoPlugin, PluginMetadata

class UppercasePlugin(RythmoPlugin):
    metadata = PluginMetadata(name="uppercase_test", version="0.1")

    def on_segments_generated(self, project, segments):
        for seg in segments:
            for w in seg.words:
                w.text = w.text.upper()
        return segments
'''

BROKEN_PLUGIN_SOURCE = '''
from app.plugins.base import RythmoPlugin, PluginMetadata

class BrokenTestPlugin(RythmoPlugin):
    metadata = PluginMetadata(name="broken_test", version="0.1")

    def on_segments_generated(self, project, segments):
        raise RuntimeError("erreur volontaire de test")
'''


@pytest.fixture
def plugins_dir(tmp_path: Path) -> Path:
    d = tmp_path / "plugins"
    d.mkdir()
    return d


def test_discover_and_load_finds_valid_plugin(plugins_dir):
    (plugins_dir / "uppercase_plugin.py").write_text(VALID_PLUGIN_SOURCE)
    manager = PluginManager(plugins_dir)

    loaded = manager.discover_and_load()

    assert loaded == ["uppercase_test"]


def test_plugin_hook_transforms_segments(plugins_dir):
    (plugins_dir / "uppercase_plugin.py").write_text(VALID_PLUGIN_SOURCE)
    manager = PluginManager(plugins_dir)
    manager.discover_and_load()

    seg = RythmoSegment(words=[TranscriptWord(text="bonjour", start=0.0, end=0.5)])
    project = Project(name="Test")

    result = manager.run_on_segments_generated(project, [seg])

    assert result[0].words[0].text == "BONJOUR"


def test_broken_plugin_does_not_crash_pipeline(plugins_dir):
    (plugins_dir / "broken_plugin.py").write_text(BROKEN_PLUGIN_SOURCE)
    manager = PluginManager(plugins_dir)
    loaded = manager.discover_and_load()

    assert loaded == ["broken_test"]

    seg = RythmoSegment(words=[TranscriptWord(text="test", start=0.0, end=0.5)])
    project = Project(name="Test")

    # Ne doit pas lever d'exception malgré le plugin cassé.
    result = manager.run_on_segments_generated(project, [seg])

    assert result[0].words[0].text == "test"


def test_empty_plugins_directory_returns_empty_list(plugins_dir):
    manager = PluginManager(plugins_dir)
    assert manager.discover_and_load() == []


def test_nonexistent_plugins_directory_does_not_crash(tmp_path):
    manager = PluginManager(tmp_path / "does_not_exist")
    assert manager.discover_and_load() == []
