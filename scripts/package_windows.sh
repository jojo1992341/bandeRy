#!/usr/bin/env bash
#
# scripts/package_windows.sh
#
# Packaging complet pour Windows : compile le backend Python en .exe
# (PyInstaller, à exécuter sous Windows ou via cross-compilation), puis
# empaquette le tout avec electron-builder en installeur NSIS (.exe).
#
# Prérequis : exécuter sous Windows (ou dans une VM/CI Windows), Node.js
# et Python installés. PyInstaller ne supporte pas la cross-compilation
# Linux -> Windows de façon fiable ; ce script est donc prévu pour tourner
# nativement sous Windows (ex: GitHub Actions windows-latest).

set -euo pipefail

echo "==> [1/3] Build du backend Python (.exe)..."
cd backend
python -m pip install -r requirements.txt --break-system-packages 2>/dev/null || python -m pip install -r requirements.txt
bash scripts/build_backend.sh
cd ..

echo "==> [2/3] Copie du binaire backend dans les ressources Electron..."
mkdir -p frontend/resources/backend
cp backend/dist/rythmo-backend.exe frontend/resources/backend/ 2>/dev/null || \
  cp backend/dist/rythmo-backend frontend/resources/backend/rythmo-backend.exe

echo "==> [3/3] Build Electron + installeur NSIS..."
cd frontend
npm install
npm run electron:build -- --win

echo "==> Installeur généré dans frontend/release/"
