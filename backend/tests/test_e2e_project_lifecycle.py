"""
tests/test_e2e_project_lifecycle.py

Test d'intégration end-to-end : simule le parcours complet d'un
utilisateur via l'API HTTP réelle (TestClient FastAPI, pas de mocks) :
création de projet -> upload vidéo réelle -> extraction audio réelle ->
injection de segments -> édition -> génération bande rythmo -> export
vidéo avec incrustation réelle -> téléchargement.

Nécessite ffmpeg/ffprobe installés (skip automatique sinon).
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app
import app.infrastructure.database as dbmod
from app.infrastructure.project_repository import ProjectRepository
from app.domain.models import TranscriptWord, RythmoSegment


def _ffmpeg_available() -> bool:
    return shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None


@pytest.fixture
def test_video(tmp_path: Path) -> Path:
    """Génère une courte vidéo de test réelle avec ffmpeg (mire + son)."""
    output = tmp_path / "e2e_test.mp4"
    subprocess.run(
        [
            "ffmpeg", "-f", "lavfi", "-i", "testsrc=duration=1:size=64x64:rate=5",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=1",
            "-shortest", str(output), "-y",
        ],
        capture_output=True, check=True,
    )
    return output


@pytest.mark.skipif(not _ffmpeg_available(), reason="ffmpeg/ffprobe non disponibles dans cet environnement")
def test_full_project_lifecycle(test_video: Path):
    client = TestClient(app)

    # 1. Création du projet
    r = client.post("/api/projects", json={"name": "E2E Lifecycle Test"})
    assert r.status_code == 201
    project_id = r.json()["id"]
    assert r.json()["status"] == "created"

    # 2. Upload vidéo réelle
    with open(test_video, "rb") as f:
        r = client.post(f"/api/projects/{project_id}/video", files={"file": ("e2e.mp4", f, "video/mp4")})
    assert r.status_code == 201
    assert r.json()["duration_seconds"] > 0
    assert r.json()["codec"] == "h264"

    # 3. Extraction audio réelle
    r = client.post(f"/api/projects/{project_id}/extract-audio")
    assert r.status_code == 201
    assert r.json()["sample_rate"] == 16000
    assert r.json()["channels"] == 1

    # 4. Streaming vidéo et audio
    r = client.get(f"/api/projects/{project_id}/video/stream")
    assert r.status_code == 200
    assert len(r.content) > 0

    r = client.get(f"/api/projects/{project_id}/audio/stream")
    assert r.status_code == 200
    assert len(r.content) > 0

    # 5. Injection de segments (simulation du pipeline de transcription,
    #    non testable en CI sans GPU/modèles lourds — voir README)
    session = dbmod._SessionLocal()
    repo = ProjectRepository(session)
    project = repo.get(project_id)
    w1 = TranscriptWord(text="Bonjour", start=0.0, end=0.4)
    w2 = TranscriptWord(text="monde", start=0.5, end=0.9)
    seg = RythmoSegment(words=[w1, w2])
    seg.recompute_bounds()
    project.segments = [seg]
    repo.save(project)
    segment_id = seg.id
    session.close()

    # 6. Génération de la bande rythmo
    r = client.get(f"/api/projects/{project_id}/rythmo-band")
    assert r.status_code == 200
    assert len(r.json()["cues"]) == 1
    assert r.json()["cues"][0]["text"] == "Bonjour monde"

    # 7. Édition manuelle : modification de mots
    r = client.patch(
        f"/api/projects/{project_id}/segments/{segment_id}/words",
        json={"words": [{"text": "Salut", "start": 0.0, "end": 0.4}, {"text": "terre", "start": 0.5, "end": 0.9}]},
    )
    assert r.status_code == 200
    assert [w["text"] for w in r.json()["words"]] == ["Salut", "terre"]

    # 8. Décalage temporel
    r = client.patch(f"/api/projects/{project_id}/segments/{segment_id}/shift", json={"delta_seconds": 0.2})
    assert r.status_code == 200
    assert r.json()["start"] == pytest.approx(0.2, abs=0.01)

    # 9. Export vidéo avec bande rythmo incrustée (FFmpeg/libass réel)
    r = client.post(f"/api/projects/{project_id}/export", json={})
    assert r.status_code == 201
    assert r.json()["file_size_bytes"] > 0

    # 10. Téléchargement de l'export
    r = client.get(f"/api/projects/{project_id}/export/download")
    assert r.status_code == 200
    assert r.headers["content-type"] == "video/mp4"
    assert len(r.content) > 0

    # 11. État final cohérent
    r = client.get(f"/api/projects/{project_id}")
    assert r.status_code == 200
    assert r.json()["status"] == "ready"

    # Nettoyage
    r = client.delete(f"/api/projects/{project_id}")
    assert r.status_code == 204
