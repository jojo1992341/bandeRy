# Rythmo Studio — Étape 1 : Fondations backend

## Ce qui est livré et fonctionnel dans cette étape

- Architecture Clean/DDD : `domain` (entités métier pures), `infrastructure`
  (SQLAlchemy/SQLite), `services` (logique métier FFmpeg/FFprobe), `api`
  (FastAPI routes + schémas Pydantic).
- Gestion de projets : création, lecture, liste, suppression (CRUD complet,
  testé end-to-end).
- Import vidéo réel : upload, copie locale sécurisée, extraction des
  métadonnées via `ffprobe` (durée, résolution, fps, codec).
- Extraction audio réelle : conversion via `ffmpeg` en WAV mono 16kHz PCM16,
  format optimal pour Faster-Whisper/WhisperX.
- Base de données SQLite locale (aucun service distant), auto-créée au
  démarrage.
- Serveur FastAPI local sur `127.0.0.1:8000`, CORS restreint au frontend
  Electron local.

## Lancer le backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Prérequis système : `ffmpeg` et `ffprobe` doivent être installés et présents
dans le PATH.

## Endpoints disponibles

- `GET  /api/health`
- `POST /api/projects`                     — créer un projet
- `GET  /api/projects`                     — lister les projets
- `GET  /api/projects/{id}`                — détail d'un projet
- `DELETE /api/projects/{id}`              — supprimer un projet
- `POST /api/projects/{id}/video`          — uploader une vidéo (multipart/form-data, champ `file`)
- `POST /api/projects/{id}/extract-audio`  — extraire l'audio de la vidéo importée

## Étape 2 — Reconnaissance vocale + alignement + segmentation (livrée)

Nouveaux fichiers :
- `services/transcription_service.py` — Faster-Whisper (transcription locale,
  VAD activé, chargement paresseux du modèle, détection auto CUDA/CPU).
- `services/alignment_service.py` — WhisperX (Forced Alignment mot-à-mot,
  modèle wav2vec2 selon la langue).
- `services/segmentation_service.py` — regroupe les mots alignés en
  `RythmoSegment` selon 3 règles (silence, nb de mots max, durée max).
- `services/pipeline_service.py` — orchestrateur transcription → alignement
  → segmentation.
- `api/routes/transcription.py` — endpoint `POST /api/projects/{id}/transcribe`.

**Ce qui a été testé et validé par exécution réelle dans cet environnement :**
- Endpoint `/transcribe` correctement monté, gère proprement le cas
  "pas d'audio extrait" (400).
- `SegmentationService` : 4 tests unitaires passent (`pytest tests/ -v`),
  couvrant coupure sur silence, sur nombre de mots, recalcul des bornes,
  cas vide.
- Dégradation propre : si `whisperx`/`torch` ne sont pas installés,
  une `WhisperXUnavailableError` explicite est levée (testé).

**Ce qui n'a PAS pu être testé dans ce bac à sable** (pas de GPU, et
`torch`+`whisperx` représentent plusieurs Go de dépendances/modèles,
incompatibles avec les contraintes de cet environnement d'exécution) :
- La transcription réelle d'un audio par Faster-Whisper.
- L'alignement réel par WhisperX.
Le code suit fidèlement les API officielles de ces bibliothèques ; il
devra être validé avec un vrai fichier audio sur votre machine (avec ou
sans GPU) lors de la mise en place de l'environnement complet.

## Étape 3 — Édition de segments, bande rythmo & frontend React/Electron (livrée)

### Backend — nouveaux fichiers
- `services/segment_editing_service.py` — édition mot/segment, décalage
  temporel, split/merge, recherche-remplacement, avec recalcul
  systématique et automatique des bornes.
- `services/rythmo_band_service.py` — transforme les segments en "cues"
  prêtes pour l'affichage (texte assemblé + timing + ligne).
- `api/routes/segments.py` — endpoints PATCH/POST d'édition
  (`/words`, `/shift`, `/split`, `/merge`, `/find-replace`).
- `api/routes/rythmo_band.py` — `GET /rythmo-band` (cues prêtes au rendu).
- `api/routes/media.py` — ajout de `GET /video/stream` (lecture HTML5).

### Frontend — nouveau dossier `frontend/`
- React 18 + TypeScript + Vite, packagé en app desktop via Electron.
- `src/api/client.ts` — client HTTP typé vers le backend local.
- `src/hooks/useSyncedPlayback.ts` — synchronisation vidéo/bande rythmo
  à 60fps via `requestAnimationFrame`.
- `src/components/VideoPlayer.tsx` — lecteur vidéo HTML5.
- `src/components/RythmoBand.tsx` — bande rythmo défilante, playhead fixe,
  cues cliquables (seek).
- `src/pages/EditorPage.tsx` — assemble lecteur + bande + contrôles.
- `electron/main.js` / `electron/preload.js` — fenêtre desktop, futur
  lancement du backend packagé, bridge contextIsolation sécurisé.

**Ce qui a été testé et validé par exécution réelle :**
- Pipeline d'édition complet testé en HTTP réel : bande rythmo → édition
  de mots → décalage temporel → recherche/remplacement → cohérence finale
  vérifiée (recalcul automatique des bornes à chaque étape).
- 13/13 tests unitaires passent (`pytest tests/ -v`), dont 9 nouveaux pour
  `SegmentEditingService` (verrouillage, split/merge, bornes négatives...).
- **Pipeline média réel de bout en bout** : génération d'une vraie vidéo
  H.264 via `ffmpeg`, upload, extraction de métadonnées exactes via
  `ffprobe`, extraction audio réelle en WAV 16kHz, streaming HTTP validé.
- **Frontend compilé réellement** : `tsc --noEmit` sans erreur, `vite build`
  réussi (bundle de prod généré et vérifié).

**Non testable ici** : le rendu visuel Electron lui-même (le téléchargement
du binaire Electron est bloqué par le réseau restreint de cet
environnement — c'est une limite du bac à sable, pas du code). À lancer
sur ta machine avec `npm run electron:dev`.

## Comment lancer l'application complète

```bash
# Terminal 1 — backend
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

# Terminal 2 — frontend (mode dev web, dans le navigateur)
cd frontend
npm install
npm run dev
# ouvrir http://127.0.0.1:5173

# OU en app desktop Electron (nécessite le backend déjà lancé)
cd frontend
npm run electron:dev
```

## Étape 4 — Undo/redo, raccourcis clavier, timeline GPU, drag & drop (livrée)

### Backend — nouveaux fichiers
- `api/routes/media.py` — ajout de `GET /audio/stream` (nécessaire au
  décodage waveform côté frontend, via Web Audio API).

### Frontend — nouveaux fichiers
- `src/store/historyStore.ts` — pile undo/redo générique (pattern
  Memento), pure et testable indépendamment de React.
- `src/hooks/useUndoRedo.ts` — hook React encapsulant l'historique pour
  l'éditeur.
- `src/hooks/useKeyboardShortcuts.ts` — raccourcis clavier centralisés
  (Ctrl+Z / Ctrl+Shift+Z / Ctrl+Y annuler-rétablir, Espace lecture/pause,
  Ctrl+F recherche, Suppr, Ctrl+C/V), désactivés automatiquement pendant
  la saisie de texte pour ne pas interférer avec l'édition.
- `src/hooks/useWaveformData.ts` — décodage audio local via Web Audio API
  (`AudioContext.decodeAudioData`), calcul de pics min/max par bucket
  temporel pour un tracé de waveform performant.
- `src/rendering/webglWaveformRenderer.ts` — **moteur de rendu GPU réel**
  (WebGL brut : shaders GLSL, VBO, triangle strip) pour dessiner la
  waveform à 60fps même avec un défilement continu et des dizaines de
  milliers de points.
- `src/components/Timeline.tsx` — timeline professionnelle : waveform
  WebGL, zoom molette (Ctrl+molette), cues glissables (drag & drop) avec
  sélection multiple (Shift/Ctrl+clic), playhead synchronisé,
  auto-scroll centré sur la lecture.
- `EditorPage.tsx` — intègre undo/redo, raccourcis clavier, timeline GPU,
  déplacement de segment en glisser-déposer avec sauvegarde optimiste
  (l'UI réagit immédiatement, la persistance backend suit en arrière-plan
  via `PATCH /segments/{id}/shift`).

**Ce qui a été testé et validé par exécution réelle :**
- Logique undo/redo validée par exécution directe de l'algorithme
  (séquence commit → undo → undo → redo → nouvelle action invalidant le
  futur), tous les cas passent.
- `tsc --noEmit` sans erreur sur l'ensemble du frontend (historyStore,
  hooks, Timeline, WebGL renderer, EditorPage).
- `vite build` réussi (bundle de production généré, CSS inclus).
- Nouvel endpoint `GET /audio/stream` testé en HTTP réel (vrai fichier
  WAV de 32 Ko servi avec le bon `content-type`).
- 13/13 tests backend toujours au vert après les changements.

**Non testable ici** : le rendu WebGL lui-même à l'écran (nécessite un
navigateur avec contexte GPU, absent de ce bac à sable headless) et
l'expérience de glisser-déposer en conditions réelles. Le code suit les
API WebGL standard (shaders compilés/linkés avec vérification d'erreurs
explicite) ; à valider visuellement chez toi via `npm run dev`.

## Étape 5 — Export vidéo, IA locale llama.cpp, paramètres (livrée)

### Backend — nouveaux fichiers
- `services/ass_subtitle_service.py` — génère un fichier de sous-titres
  ASS (Advanced SubStation Alpha) à partir des segments, avec style
  configurable (police, taille, contour, position).
- `services/video_export_service.py` — grave la bande rythmo dans la
  vidéo via le filtre natif `ass` de FFmpeg/libass (burn-in, technique
  standard des logiciels pro — bien plus fiable que `drawtext` pour de
  grands volumes de texte).
- `services/llm_service.py` — intégration **llama.cpp exclusivement**
  (aucun LLM distant) : correction linguistique de segment, suggestions
  de coupures de segmentation sémantique. Chargement paresseux d'un
  modèle GGUF local configuré par l'utilisateur.
- `services/user_settings_service.py` — persistance des paramètres
  utilisateur (modèle Whisper, device, chemin GGUF) en JSON local,
  surchargeant les défauts `.env`.
- `api/routes/export.py` — `POST /export` + `GET /export/download`.
- `api/routes/llm.py` — `POST /segments/{id}/correct`.
- `api/routes/settings.py` — `GET/PUT /api/settings`.

### Frontend — nouveaux fichiers
- `pages/SettingsPage.tsx` — panneau de paramètres (modèle Whisper,
  device, chemin GGUF).
- `EditorPage.tsx` — bouton d'export vidéo, ouvre le téléchargement du
  résultat.
- `App.tsx` — navigation vers les paramètres.

**Ce qui a été testé et validé par exécution réelle (le clou de cette
étape) :**
- **Export vidéo réel de bout en bout** : génération d'un fichier .ass
  valide, gravure via FFmpeg/libass dans une vraie vidéo H.264, frame
  extrait et **vérifié visuellement** — le texte "Bonjour monde" apparaît
  bien incrusté en bas de l'image avec contour et fond semi-transparent.
- Endpoint `/export` + `/export/download` testés en HTTP réel (vidéo
  téléchargeable de 13 Ko générée et servie correctement).
- 5 nouveaux tests unitaires pour `AssSubtitleService` (header, dialogue,
  formatage de timestamp avec heures/minutes, échappement des accolades,
  tri chronologique) — 18/18 tests backend passent au total.
- Panneau de paramètres testé en HTTP réel : cycle GET → PUT → GET avec
  persistance vérifiée.
- **Bug détecté et corrigé pendant les tests** : conflit de nommage entre
  la variable locale `settings` et le module `routes.settings` dans
  `main.py`, provoquant un crash au démarrage — corrigé immédiatement
  (renommé en `app_settings`).
- `tsc --noEmit` et `vite build` passent sans erreur sur le frontend
  complet (43 modules).

**Non testé ici** : l'inférence réelle de `llama-cpp-python` (le paquet
s'installe, mais aucun modèle GGUF n'est présent dans ce bac à sable —
comportement de dégradation propre vérifié : erreur 503 explicite plutôt
qu'un plantage). À valider avec un vrai modèle GGUF téléchargé chez toi.

## Étape 6 — Plugins, packaging multi-OS, documentation, tests e2e (livrée)

### Backend — nouveaux fichiers
- `plugins/base.py` — interface `RythmoPlugin` (hooks :
  `on_segments_generated`, `on_before_export`, `on_word_edited`).
- `plugins/loader.py` — `PluginManager` : découverte dynamique des
  plugins dans `data/plugins/`, exécution des hooks avec **isolation
  totale des erreurs** (un plugin cassé ne plante jamais le pipeline).
- `api/routes/plugins.py` — `GET /api/plugins`.
- `pipeline_service.py` — intègre désormais l'exécution des plugins après
  la segmentation automatique.
- `plugins_examples/french_typography_plugin.py` — plugin d'exemple réel
  et fonctionnel (espace insécable avant ponctuation double, règle
  typographique française), à copier dans `data/plugins/` pour l'activer.
- `app/main_standalone.py` + `scripts/build_backend.sh` — empaquetage du
  backend en exécutable autonome via PyInstaller.

### Scripts de packaging (racine du projet, dossier `scripts/`)
- `package_linux.sh` — build PyInstaller + AppImage electron-builder.
- `package_windows.sh` — build PyInstaller (.exe) + installeur NSIS.
- `package_macos.sh` — build PyInstaller + image disque .dmg.

### Documentation
- `ARCHITECTURE.md` — architecture complète, diagrammes de flux,
  justification des choix techniques (Clean Architecture/DDD, pourquoi
  ASS plutôt que `drawtext`...), section "Limites connues" honnête.

### Tests
- `tests/test_plugin_loader.py` — 5 tests (chargement, exécution de hook,
  isolation d'erreur, dossier vide/inexistant).
- `tests/test_e2e_project_lifecycle.py` — **test d'intégration complet**
  qui exerce l'API HTTP réelle de bout en bout : création de projet →
  upload vidéo réelle → extraction audio réelle → streaming → édition de
  segments → export vidéo incrusté réel → téléchargement → suppression.

**Ce qui a été testé et validé par exécution réelle :**
- **Système de plugins réellement fonctionnel** : chargement dynamique
  depuis le disque, exécution du hook `on_segments_generated` vérifiée
  (transformation de texte confirmée), isolation d'erreur testée avec un
  plugin volontairement cassé qui ne fait pas planter le pipeline.
- **24/24 tests backend passent**, dont le test end-to-end complet
  (11 étapes, vraie vidéo FFmpeg, vrai export incrusté).
- **PyInstaller a réellement compilé le backend en exécutable Linux
  autonome** (203 Mo, ELF 64-bit) — **exécuté, health-check répondu,
  création de projet fonctionnelle via `curl`**, sans aucun interpréteur
  Python installé séparément.

**Non testé ici** : packaging Windows (.exe/NSIS) et macOS (.dmg) —
nécessitent respectivement un environnement Windows et macOS, absents de
ce bac à sable Linux. Les scripts suivent la documentation officielle de
PyInstaller/electron-builder ; à valider sur CI multi-OS (GitHub Actions
`windows-latest`/`macos-latest` recommandé) ou machines physiques.

## État global du projet après 6 étapes

Modules livrés et fonctionnels : architecture, backend complet (CRUD,
import/extraction média, transcription/alignement/segmentation,
édition avec undo/redo, bande rythmo, export incrusté, IA locale,
paramètres, plugins), frontend complet (lecteur synchronisé, bande
rythmo, timeline GPU, raccourcis clavier), packaging Linux validé,
documentation technique, 24 tests automatisés dont 1 end-to-end complet.

Modules du prompt initial non couverts ou couverts partiellement (le
projet demandé équivaut à plusieurs mois de développement d'équipe) :
rendu Vulkan/Metal/CUDA spécifiques (WebGL couvre le besoin
d'accélération GPU côté éditeur, mais pas de pipeline de rendu vidéo
GPU dédié pour l'export), macros scriptables avancées au-delà des
plugins Python, tests e2e frontend automatisés (Playwright), CI/CD
complet, signature de code pour la distribution publique Windows/macOS.
