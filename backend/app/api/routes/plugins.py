"""
api/routes/plugins.py

Endpoint REST pour lister les plugins locaux détectés dans
data/plugins/. La gestion (installation/désinstallation) reste manuelle
(copie de fichiers par l'utilisateur), conformément à la contrainte
100% locale et sans téléchargement automatique de code tiers.
"""

from __future__ import annotations

from fastapi import APIRouter

from app.core.config import get_settings
from app.plugins.loader import PluginManager
from app.api.schemas import PluginOut

router = APIRouter(prefix="/api/plugins", tags=["plugins"])


@router.get("", response_model=list[PluginOut])
def list_plugins() -> list[PluginOut]:
    settings = get_settings()
    manager = PluginManager(settings.data_dir / "plugins")
    manager.discover_and_load()

    return [
        PluginOut(
            name=p.metadata.name,
            version=p.metadata.version,
            author=p.metadata.author,
            description=p.metadata.description,
        )
        for p in manager.loaded_plugins
    ]
