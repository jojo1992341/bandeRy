/**
 * hooks/useUndoRedo.ts
 *
 * Hook React encapsulant historyStore pour la gestion de l'historique
 * d'édition des segments de bande rythmo.
 */

import { useCallback, useState } from "react";
import type { RythmoSegment } from "../types/api";
import {
  type HistoryState,
  createHistory,
  pushHistory,
  undo as undoHistory,
  redo as redoHistory,
  canUndo as historyCanUndo,
  canRedo as historyCanRedo,
} from "../store/historyStore";

interface UseUndoRedoResult {
  segments: RythmoSegment[];
  commit: (label: string, segments: RythmoSegment[]) => void;
  undo: () => void;
  redo: () => void;
  canUndo: boolean;
  canRedo: boolean;
  currentLabel: string;
}

export function useUndoRedo(initialSegments: RythmoSegment[]): UseUndoRedoResult {
  const [history, setHistory] = useState<HistoryState>(() => createHistory(initialSegments));

  const commit = useCallback((label: string, segments: RythmoSegment[]) => {
    setHistory((prev) => pushHistory(prev, label, segments));
  }, []);

  const undo = useCallback(() => {
    setHistory((prev) => undoHistory(prev));
  }, []);

  const redo = useCallback(() => {
    setHistory((prev) => redoHistory(prev));
  }, []);

  return {
    segments: history.present.segments,
    commit,
    undo,
    redo,
    canUndo: historyCanUndo(history),
    canRedo: historyCanRedo(history),
    currentLabel: history.present.label,
  };
}
