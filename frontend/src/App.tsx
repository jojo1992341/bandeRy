/**
 * App.tsx
 *
 * Composant racine : affiche la liste des projets et permet d'en créer un
 * nouveau ou d'ouvrir l'éditeur pour un projet existant.
 */

import { useEffect, useState } from "react";
import { api } from "./api/client";
import type { ProjectSummary } from "./types/api";
import { EditorPage } from "./pages/EditorPage";
import { SettingsPage } from "./pages/SettingsPage";

export default function App() {
  const [projects, setProjects] = useState<ProjectSummary[]>([]);
  const [activeProjectId, setActiveProjectId] = useState<string | null>(null);
  const [showSettings, setShowSettings] = useState(false);
  const [newProjectName, setNewProjectName] = useState("Nouveau projet");
  const [error, setError] = useState<string | null>(null);

  const refreshProjects = async () => {
    try {
      const list = await api.listProjects();
      setProjects(list);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Impossible de contacter le backend.");
    }
  };

  useEffect(() => {
    refreshProjects();
  }, []);

  const handleCreateProject = async () => {
    const project = await api.createProject(newProjectName);
    await refreshProjects();
    setActiveProjectId(project.id);
  };

  if (showSettings) {
    return (
      <div>
        <button type="button" onClick={() => setShowSettings(false)}>
          ← Retour
        </button>
        <SettingsPage />
      </div>
    );
  }

  if (activeProjectId) {
    return (
      <div>
        <button type="button" onClick={() => setActiveProjectId(null)}>
          ← Retour aux projets
        </button>
        <EditorPage projectId={activeProjectId} />
      </div>
    );
  }

  return (
    <div className="app">
      <div className="app__topbar">
        <h1>Rythmo Studio</h1>
        <button type="button" onClick={() => setShowSettings(true)}>
          ⚙ Paramètres
        </button>
      </div>

      {error && (
        <p className="app__error">
          {error} — vérifiez que le backend tourne bien sur http://127.0.0.1:8000
        </p>
      )}

      <div className="app__new-project">
        <input
          value={newProjectName}
          onChange={(e) => setNewProjectName(e.target.value)}
          placeholder="Nom du projet"
        />
        <button type="button" onClick={handleCreateProject}>
          Créer un projet
        </button>
      </div>

      <ul className="app__project-list">
        {projects.map((p) => (
          <li key={p.id}>
            <button type="button" onClick={() => setActiveProjectId(p.id)}>
              {p.name} — {p.status}
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}
