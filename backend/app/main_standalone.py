"""
app/main_standalone.py

Point d'entrée utilisé pour l'empaquetage PyInstaller : lance uvicorn de
façon programmatique (plutôt que via la CLI `uvicorn app.main:app`, qui
ne fonctionne pas telle quelle une fois gelée en exécutable autonome).

C'est ce fichier — et non app/main.py — que scripts/build_backend.sh
compile en binaire.
"""

from __future__ import annotations

import uvicorn

from app.main import app
from app.core.config import get_settings


def run() -> None:
    settings = get_settings()
    uvicorn.run(app, host=settings.host, port=settings.port, log_level="info")


if __name__ == "__main__":
    run()
