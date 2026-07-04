# Architecture technique — Rythmo Studio

## Vue d'ensemble

Rythmo Studio est composé de deux applications distinctes communiquant en
HTTP local (jamais sur le réseau externe) :

```
┌─────────────────────────┐         HTTP (127.0.0.1:8000)         ┌──────────────────────────┐
│   Frontend (Electron)   │ ─────────────────────────────────────▶│   Backend (FastAPI)      │
│   React + TypeScript    │◀───────────────────────────────────── │   Python 3.12            │
└─────────────────────────┘                                       └──────────────────────────┘
                                                                              │
                                                                              ▼
                                                          ┌───────────────────────────────────┐
                                                          │  Traitement local uniquement :     │
                                                          │  - FFmpeg/FFprobe (vidéo/audio)    │
                                                          │  - Faster-Whisper (transcription)  │
                                                          │  - WhisperX (alignement forcé)     │
                                                          │  - llama.cpp (IA texte locale)      │
                                                          │  - SQLite (persistance)             │
                                                          └───────────────────────────────────┘
```

Aucune donnée ne quitte jamais la machine de l'utilisateur.

## Backend — Clean Architecture / DDD

```
backend/app/
├── domain/          # Entités métier pures (aucune dépendance framework)
│   └── models.py     Project, VideoAsset, AudioAsset, RythmoSegment, TranscriptWord
├── infrastructure/  # Persistance (SQLAlchemy/SQLite), détails techniques
│   ├── database.py
│   └── project_repository.py
├── services/        # Logique métier (un service = une responsabilité)
│   ├── video_import_service.py       Import + métadonnées ffprobe
│   ├── audio_extraction_service.py   Extraction ffmpeg
│   ├── transcription_service.py      Faster-Whisper
│   ├── alignment_service.py          WhisperX (Forced Alignment)
│   ├── segmentation_service.py       Regroupement mots -> segments
│   ├── pipeline_service.py           Orchestrateur (compose les services ci-dessus)
│   ├── segment_editing_service.py    Édition manuelle + recalcul timing
│   ├── rythmo_band_service.py        Segments -> représentation d'affichage
│   ├── ass_subtitle_service.py       Génération sous-titres .ass
│   ├── video_export_service.py       Burn-in FFmpeg/libass
│   ├── llm_service.py                Intégration llama.cpp
│   └── user_settings_service.py      Paramètres utilisateur persistés
├── plugins/         # Système d'extension
│   ├── base.py        Interface RythmoPlugin
│   └── loader.py       Découverte/chargement dynamique + isolation d'erreurs
└── api/
    ├── schemas.py      Modèles Pydantic (requêtes/réponses)
    └── routes/         Un fichier de routes par domaine fonctionnel
```

### Pourquoi cette séparation ?

- **`domain/`** ne dépend de rien d'autre : les entités (`Project`,
  `RythmoSegment`...) sont de simples dataclasses. Elles restent valides
  même si on change de base de données ou de framework web demain.
- **`services/`** contiennent toute la logique métier, testable sans
  FastAPI ni base de données (voir `tests/`, qui instancient les services
  directement, sans TestClient, pour la majorité des cas).
- **`api/`** ne fait que traduire HTTP <-> appels de service. Aucune
  logique métier n'y vit — une route ne fait jamais de calcul, elle
  délègue toujours à un service.
- **`infrastructure/`** est la seule couche qui connaît SQLAlchemy. Si on
  remplaçait SQLite par PostgreSQL, seul ce dossier changerait.

## Frontend — structure

```
frontend/src/
├── api/client.ts            Client HTTP typé vers le backend local
├── types/api.ts              Types TS reflétant les schémas Pydantic
├── store/historyStore.ts     Undo/redo (pattern Memento, pur, testable)
├── hooks/
│   ├── useSyncedPlayback.ts  Synchro vidéo <-> bande rythmo (60fps)
│   ├── useUndoRedo.ts        Wrapper React de historyStore
│   ├── useKeyboardShortcuts.ts
│   └── useWaveformData.ts    Décodage audio local (Web Audio API)
├── rendering/
│   └── webglWaveformRenderer.ts   Moteur de rendu GPU (WebGL brut)
├── components/
│   ├── VideoPlayer.tsx
│   ├── RythmoBand.tsx        Bande rythmo défilante
│   └── Timeline.tsx          Timeline pro : waveform GPU, zoom, drag&drop
└── pages/
    ├── EditorPage.tsx        Assemble tous les composants ci-dessus
    └── SettingsPage.tsx
```

## Flux de données principal (pipeline de transcription)

```
Vidéo importée
      │
      ▼ ffprobe (métadonnées)
VideoAsset persisté
      │
      ▼ ffmpeg (extraction WAV mono 16kHz)
AudioAsset persisté
      │
      ▼ Faster-Whisper (transcription, VAD)
Segments bruts (texte + timing approximatif par phrase)
      │
      ▼ WhisperX (Forced Alignment)
Mots individuels avec timing précis
      │
      ▼ SegmentationService (heuristique silence/longueur)
RythmoSegment groupés
      │
      ▼ PluginManager.run_on_segments_generated (hooks utilisateur)
RythmoSegment finaux, persistés
      │
      ▼ (édition manuelle itérative dans l'éditeur)
      │
      ▼ AssSubtitleService + FFmpeg/libass
Vidéo exportée avec bande rythmo incrustée
```

## Pourquoi ASS plutôt que `drawtext` pour l'export ?

Le filtre `drawtext` de FFmpeg est adapté à du texte statique ou à de
très simples animations, mais devient rapidement ingérable pour des
centaines de cues avec des timings précis à la frame près : chaque cue
nécessiterait sa propre instance de filtre, ce qui explose le temps de
build de la commande FFmpeg et devient illisible/non maintenable. Le
format ASS, nativement supporté par FFmpeg via `libass`, est conçu
précisément pour ce cas d'usage (c'est le format utilisé par l'immense
majorité des groups de fansub et de sous-titrage professionnel) :
timing par ligne, styles réutilisables, rendu optimisé.

## Sécurité et confidentialité

- Le serveur backend n'écoute que sur `127.0.0.1` — jamais `0.0.0.0`.
- CORS restreint aux origines locales du frontend (`localhost:5173` en
  dev, `app://.` en Electron packagé).
- Les plugins sont du code Python arbitraire : ils ne sont **jamais**
  téléchargés ni exécutés automatiquement — l'utilisateur doit les copier
  lui-même dans `data/plugins/`, comme n'importe quel plugin
  Blender/Photoshop/VSCode.
- Aucune clé API, aucun compte, aucune télémétrie.

## Tests

- `backend/tests/` : tests unitaires (services purs, sans FastAPI) +
  1 test d'intégration end-to-end (`test_e2e_project_lifecycle.py`) qui
  exerce l'API HTTP réelle avec de vrais fichiers vidéo/audio générés à
  la volée par FFmpeg.
- Lancer : `cd backend && pytest tests/ -v`
- Frontend : `cd frontend && npx tsc --noEmit && npx vite build` (voir
  section "Prochaine étape" du README principal pour les tests e2e
  frontend, non encore implémentés).

## Limites connues de cette version

- La transcription/alignement (Faster-Whisper/WhisperX) n'a pas pu être
  testée avec un vrai modèle dans l'environnement de développement
  utilisé pour générer ce projet (pas de GPU, modèles trop volumineux).
  Le code suit fidèlement les API officielles de ces bibliothèques.
- L'inférence llama.cpp n'a pas pu être testée avec un vrai modèle GGUF
  pour la même raison. Dégradation propre vérifiée (erreurs explicites).
- Le rendu WebGL et l'expérience Electron n'ont pas pu être vérifiés
  visuellement (pas de navigateur/GPU dans l'environnement sandbox).
- Les scripts de packaging Windows/macOS n'ont pas pu être exécutés
  (nécessitent respectivement Windows et macOS) ; seul le packaging
  Linux (PyInstaller) a été testé et validé avec un exécutable réel qui
  démarre et répond aux requêtes HTTP.
