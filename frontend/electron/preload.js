/**
 * electron/preload.js
 *
 * Bridge sécurisé entre le renderer (React) et le processus principal.
 * Avec contextIsolation activé, aucune API Node.js n'est exposée par
 * défaut : seules les fonctions explicitement whitelistées ici le sont.
 *
 * Pour l'instant, l'application n'a besoin d'aucune API native
 * additionnelle : toute la communication avec le backend passe par HTTP
 * (fetch) vers 127.0.0.1:8000. Ce fichier existe pour préparer les
 * futures fonctionnalités (dialogues natifs d'ouverture de fichier,
 * notifications système, etc.).
 */

const { contextBridge } = require("electron");

contextBridge.exposeInMainWorld("rythmoNative", {
  platform: process.platform,
  version: process.versions.electron,
});
