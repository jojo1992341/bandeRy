"""
plugins/loader.py

Découvre et charge dynamiquement les plugins Python placés dans
data/plugins/. Chargement 100% local (importlib sur des fichiers du
disque), aucun téléchargement ni exécution de code distant.

Sécurité : un plugin est du code Python arbitraire exécuté avec les
mêmes privilèges que l'application. Ce n'est acceptable QUE parce que
l'utilisateur les place lui-même manuellement dans son dossier local
(comme les plugins Blender/Photoshop) — il n'y a jamais de plugin
téléchargé/exécuté automatiquement depuis une source distante.
"""

from __future__ import annotations

import importlib.util
import inspect
import logging
from pathlib import Path

from app.plugins.base import RythmoPlugin

logger = logging.getLogger(__name__)


class PluginLoadError(Exception):
    pass


class PluginManager:
    """Charge et orchestre l'exécution des plugins utilisateur."""

    def __init__(self, plugins_dir: Path) -> None:
        self._plugins_dir = plugins_dir
        self._plugins: list[RythmoPlugin] = []

    @property
    def loaded_plugins(self) -> list[RythmoPlugin]:
        return list(self._plugins)

    def discover_and_load(self) -> list[str]:
        """
        Scanne le dossier de plugins, charge chaque fichier .py trouvé,
        et instancie toute classe héritant de RythmoPlugin qui y est définie.

        :return: liste des noms de plugins chargés avec succès
        """
        self._plugins.clear()
        loaded_names: list[str] = []

        if not self._plugins_dir.exists():
            return loaded_names

        for py_file in sorted(self._plugins_dir.glob("*.py")):
            if py_file.name.startswith("_"):
                continue
            try:
                plugin_instances = self._load_file(py_file)
            except Exception as exc:  # noqa: BLE001 — un plugin cassé ne doit jamais planter l'app
                logger.warning("Échec du chargement du plugin %s: %s", py_file.name, exc)
                continue

            for plugin in plugin_instances:
                self._plugins.append(plugin)
                loaded_names.append(plugin.metadata.name)

        return loaded_names

    def _load_file(self, py_file: Path) -> list[RythmoPlugin]:
        module_name = f"rythmo_plugin_{py_file.stem}"
        spec = importlib.util.spec_from_file_location(module_name, py_file)
        if spec is None or spec.loader is None:
            raise PluginLoadError(f"Impossible de charger le module: {py_file}")

        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

        instances: list[RythmoPlugin] = []
        for _, obj in inspect.getmembers(module, inspect.isclass):
            if issubclass(obj, RythmoPlugin) and obj is not RythmoPlugin:
                instances.append(obj())

        return instances

    # ------------------------------------------------------------------ #
    # Exécution des hooks (chaque plugin cassé est isolé : une exception
    # dans un plugin n'interrompt jamais le traitement des autres, ni le
    # pipeline principal de l'application).
    # ------------------------------------------------------------------ #

    def run_on_segments_generated(self, project, segments):
        result = segments
        for plugin in self._plugins:
            try:
                result = plugin.on_segments_generated(project, result)
            except Exception as exc:  # noqa: BLE001
                logger.warning("Erreur dans le plugin %s (on_segments_generated): %s", plugin.metadata.name, exc)
        return result

    def run_on_before_export(self, project) -> None:
        for plugin in self._plugins:
            try:
                plugin.on_before_export(project)
            except Exception as exc:  # noqa: BLE001
                logger.warning("Erreur dans le plugin %s (on_before_export): %s", plugin.metadata.name, exc)

    def run_on_word_edited(self, project, word):
        result = word
        for plugin in self._plugins:
            try:
                result = plugin.on_word_edited(project, result)
            except Exception as exc:  # noqa: BLE001
                logger.warning("Erreur dans le plugin %s (on_word_edited): %s", plugin.metadata.name, exc)
        return result
