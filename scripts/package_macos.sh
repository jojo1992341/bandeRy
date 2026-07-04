#!/usr/bin/env bash
#
# scripts/package_macos.sh
#
# Packaging complet pour macOS : compile le backend Python en exécutable
# autonome (PyInstaller), puis empaquette le tout avec electron-builder
# en image disque .dmg.
#
# Prérequis : exécuter sur macOS (natif ou CI macos-latest), Xcode
# Command Line Tools installés. Pour la distribution publique, une
# signature de code Apple Developer ID est nécessaire (non couverte ici
# — voir electron-builder.yml pour la configuration de signature/notarization).

set -euo pipefail

cd "$(dirname "$0")/.."

echo "==> [1/3] Build du backend Python..."
cd backend
pip3 install -r requirements.txt
bash scripts/build_backend.sh
cd ..

echo "==> [2/3] Copie du binaire backend dans les ressources Electron..."
mkdir -p frontend/resources/backend
cp backend/dist/rythmo-backend frontend/resources/backend/
chmod +x frontend/resources/backend/rythmo-backend

echo "==> [3/3] Build Electron + DMG..."
cd frontend
npm install
npm run electron:build -- --mac

echo "==> Image disque générée dans frontend/release/"
echo "==> Pour la distribution publique, signez et notarisez avec:"
echo "    xcrun notarytool submit <fichier.dmg> --apple-id <id> --team-id <team> --wait"
