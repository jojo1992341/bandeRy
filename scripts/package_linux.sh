#!/usr/bin/env bash
#
# scripts/package_linux.sh
#
# Packaging complet pour Linux : compile le backend Python en exécutable
# autonome (PyInstaller), puis empaquette le tout avec electron-builder
# en AppImage (exécutable portable, ne nécessite pas d'installation).

set -euo pipefail

cd "$(dirname "$0")/.."

echo "==> [1/3] Build du backend Python..."
cd backend
pip install -r requirements.txt --break-system-packages
bash scripts/build_backend.sh
cd ..

echo "==> [2/3] Copie du binaire backend dans les ressources Electron..."
mkdir -p frontend/resources/backend
cp backend/dist/rythmo-backend frontend/resources/backend/

echo "==> [3/3] Build Electron + AppImage..."
cd frontend
npm install
npm run electron:build -- --linux AppImage

echo "==> AppImage généré dans frontend/release/"
