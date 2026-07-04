/**
 * pages/EditorPage.tsx
 *
 * Page principale de l'éditeur de bande rythmo pour un projet donné.
 * Orchestration : chargement du projet, lecteur vidéo, bande rythmo
 * synchronisée, timeline GPU avec waveform, undo/redo, raccourcis clavier.
 */

import { useCallback, useEffect, useMemo, useState } from "react";
import { api } from "../api/client";
import type { Project, RythmoBandCue, RythmoSegment } from "../types/api";
import { VideoPlayer } from "../components/VideoPlayer";
import { RythmoBand } from "../components/RythmoBand";
import { Timeline } from "../components/Timeline";
import { useSyncedPlayback } from "../hooks/useSyncedPlayback";
import { useUndoRedo } from "../hooks/useUndoRedo";
import { useKeyboardShortcuts } from "../hooks/useKeyboardShortcuts";

interface EditorPageProps {
  projectId: string;
}

function segmentsToCues(segments: RythmoSegment[]): RythmoBandCue[] {
  return segments
    .slice()
    .sort((a, b) => a.start - b.start)
    .map((s) => ({
      segment_id: s.id,
      text: s.words
        .slice()
        .sort((a, b) => a.start - b.start)
        .map((w) => w.text)
        .join(" "),
      start: s.start,
      end: s.end,
      line_index: s.line_index,
      word_count: s.words.length,
    }));
}

export function EditorPage({ projectId }: EditorPageProps) {
  const [project, setProject] = useState<Project | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [selectedCueIds, setSelectedCueIds] = useState<Set<string>>(new Set());
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;

    async function load() {
      try {
        const projectData = await api.getProject(projectId);
        if (!cancelled) setProject(projectData);
      } catch (err) {
        if (!cancelled) {
          setLoadError(err instanceof Error ? err.message : "Erreur de chargement du projet.");
        }
      }
    }

    load();
    return () => {
      cancelled = true;
    };
  }, [projectId]);

  const { segments, commit, undo, redo, canUndo, canRedo } = useUndoRedo(project?.segments ?? []);

  // Resynchronise l'historique local quand le projet initial est chargé.
  useEffect(() => {
    if (project) {
      commit("Chargement initial", project.segments);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [project?.id]);

  const cues = useMemo(() => segmentsToCues(segments), [segments]);

  const { videoRef, currentTime, isPlaying, togglePlay, seekTo } = useSyncedPlayback(cues);

  const persistSegments = useCallback(
    async (label: string, newSegments: RythmoSegment[]) => {
      commit(label, newSegments);
      // La persistance fine (mot par mot) passe par les endpoints dédiés
      // (/segments/{id}/words, /shift, ...) appelés directement par les
      // gestionnaires ci-dessous ; ce commit local garde l'UI et
      // l'historique undo/redo réactifs sans attendre la réponse réseau.
    },
    [commit]
  );

  const handleCueDrag = useCallback(
    async (cueId: string, deltaSeconds: number) => {
      const segment = segments.find((s) => s.id === cueId);
      if (!segment) return;

      const optimistic = segments.map((s) =>
        s.id === cueId
          ? {
              ...s,
              start: Math.max(0, s.start + deltaSeconds),
              end: Math.max(0, s.end + deltaSeconds),
              words: s.words.map((w) => ({
                ...w,
                start: Math.max(0, w.start + deltaSeconds),
                end: Math.max(0, w.end + deltaSeconds),
              })),
            }
          : s
      );
      persistSegments(`Déplacement segment`, optimistic);

      try {
        await api.shiftSegment(projectId, cueId, deltaSeconds);
        setStatusMessage(null);
      } catch (err) {
        setStatusMessage(err instanceof Error ? err.message : "Échec de la sauvegarde du déplacement.");
      }
    },
    [segments, projectId, persistSegments]
  );

  const handleSelectCue = useCallback((cueId: string, additive: boolean) => {
    setSelectedCueIds((prev) => {
      const next = additive ? new Set(prev) : new Set<string>();
      if (next.has(cueId) && additive) {
        next.delete(cueId);
      } else {
        next.add(cueId);
      }
      return next;
    });
  }, []);

  const handleFindReplace = useCallback(async () => {
    const search = window.prompt("Rechercher :");
    if (!search) return;
    const replace = window.prompt("Remplacer par :") ?? "";

    try {
      const result = await api.findReplace(projectId, search, replace);
      setStatusMessage(`${result.words_modified} mot(s) remplacé(s).`);
      const refreshed = await api.getProject(projectId);
      commit("Recherche/remplacement", refreshed.segments);
    } catch (err) {
      setStatusMessage(err instanceof Error ? err.message : "Échec de la recherche/remplacement.");
    }
  }, [projectId, commit]);

  const handleExport = useCallback(async () => {
    setStatusMessage("Export en cours…");
    try {
      const result = await api.exportVideo(projectId);
      setStatusMessage(`Export terminé (${(result.file_size_bytes / 1024).toFixed(0)} Ko).`);
      window.open(api.exportDownloadUrl(projectId), "_blank");
    } catch (err) {
      setStatusMessage(err instanceof Error ? err.message : "Échec de l'export.");
    }
  }, [projectId]);

  useKeyboardShortcuts({
    onUndo: undo,
    onRedo: redo,
    onTogglePlay: togglePlay,
    onFindReplace: handleFindReplace,
  });

  if (loadError) {
    return <div className="editor-page editor-page--error">Erreur : {loadError}</div>;
  }

  if (!project) {
    return <div className="editor-page editor-page--loading">Chargement du projet…</div>;
  }

  if (!project.video) {
    return (
      <div className="editor-page editor-page--empty">
        Aucune vidéo importée pour ce projet. Importez une vidéo pour commencer.
      </div>
    );
  }

  const videoSrc = api.videoStreamUrl(projectId);
  const audioSrc = project.audio ? api.audioStreamUrl(projectId) : null;

  return (
    <div className="editor-page">
      <header className="editor-page__header">
        <h1>{project.name}</h1>
        <span className="editor-page__status">Statut : {project.status}</span>
      </header>

      {statusMessage && <div className="editor-page__toast">{statusMessage}</div>}

      <VideoPlayer videoRef={videoRef} src={videoSrc} />

      <div className="editor-page__controls">
        <button type="button" onClick={togglePlay}>
          {isPlaying ? "Pause" : "Lecture"}
        </button>
        <button type="button" onClick={undo} disabled={!canUndo} title="Annuler (Ctrl+Z)">
          ↶ Annuler
        </button>
        <button type="button" onClick={redo} disabled={!canRedo} title="Rétablir (Ctrl+Shift+Z)">
          ↷ Rétablir
        </button>
        <button type="button" onClick={handleFindReplace} title="Rechercher/remplacer (Ctrl+F)">
          🔍 Rechercher
        </button>
        <button type="button" onClick={handleExport} title="Exporter la vidéo avec bande rythmo incrustée">
          ⬇ Exporter
        </button>
        <span className="editor-page__time">{currentTime.toFixed(2)}s</span>
      </div>

      <RythmoBand cues={cues} currentTime={currentTime} onCueClick={(cue) => seekTo(cue.start)} />

      <Timeline
        audioUrl={audioSrc}
        cues={cues}
        currentTime={currentTime}
        onSeek={seekTo}
        onCueDrag={handleCueDrag}
        selectedCueIds={selectedCueIds}
        onSelectCue={handleSelectCue}
      />
    </div>
  );
}
