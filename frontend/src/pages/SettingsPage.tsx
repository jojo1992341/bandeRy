/**
 * pages/SettingsPage.tsx
 *
 * Panneau de paramètres : taille du modèle Whisper, device (CPU/GPU),
 * chemin local du modèle GGUF pour llama.cpp.
 */

import { useEffect, useState } from "react";
import { api } from "../api/client";

const WHISPER_MODEL_SIZES = ["tiny", "base", "small", "medium", "large-v3"];
const WHISPER_DEVICES = ["auto", "cpu", "cuda"];

export function SettingsPage() {
  const [whisperModelSize, setWhisperModelSize] = useState("medium");
  const [whisperDevice, setWhisperDevice] = useState("auto");
  const [llamaCppModelPath, setLlamaCppModelPath] = useState("");
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .getSettings()
      .then((s) => {
        setWhisperModelSize(s.whisper_model_size);
        setWhisperDevice(s.whisper_device);
        setLlamaCppModelPath(s.llama_cpp_model_path);
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Erreur de chargement."));
  }, []);

  const handleSave = async () => {
    try {
      await api.updateSettings({
        whisper_model_size: whisperModelSize,
        whisper_device: whisperDevice,
        llama_cpp_model_path: llamaCppModelPath,
      });
      setSaved(true);
      setError(null);
      setTimeout(() => setSaved(false), 2000);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Échec de la sauvegarde.");
    }
  };

  return (
    <div className="settings-page">
      <h2>Paramètres</h2>

      {error && <p className="app__error">{error}</p>}
      {saved && <p className="settings-page__saved">Paramètres sauvegardés.</p>}

      <label className="settings-page__field">
        <span>Taille du modèle Whisper</span>
        <select value={whisperModelSize} onChange={(e) => setWhisperModelSize(e.target.value)}>
          {WHISPER_MODEL_SIZES.map((size) => (
            <option key={size} value={size}>
              {size}
            </option>
          ))}
        </select>
      </label>

      <label className="settings-page__field">
        <span>Device de calcul</span>
        <select value={whisperDevice} onChange={(e) => setWhisperDevice(e.target.value)}>
          {WHISPER_DEVICES.map((device) => (
            <option key={device} value={device}>
              {device}
            </option>
          ))}
        </select>
      </label>

      <label className="settings-page__field">
        <span>Chemin du modèle GGUF (llama.cpp)</span>
        <input
          type="text"
          value={llamaCppModelPath}
          onChange={(e) => setLlamaCppModelPath(e.target.value)}
          placeholder="/chemin/local/vers/modele.gguf"
        />
      </label>

      <button type="button" onClick={handleSave}>
        Enregistrer
      </button>
    </div>
  );
}
