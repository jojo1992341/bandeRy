/**
 * store/historyStore.ts
 *
 * Pile d'historique undo/redo générique, indépendante de React.
 * Utilise le pattern Memento : chaque action stocke un snapshot complet
 * de l'état des segments (structure raisonnablement petite : quelques
 * milliers de mots au maximum par projet, donc pas besoin de diffs).
 *
 * Séparé de React pour rester testable en isolation (pas de DOM requis).
 */

import type { RythmoSegment } from "../types/api";

export interface HistoryEntry {
  label: string;
  segments: RythmoSegment[];
}

export interface HistoryState {
  past: HistoryEntry[];
  present: HistoryEntry;
  future: HistoryEntry[];
}

const MAX_HISTORY_SIZE = 100;

export function createHistory(initialSegments: RythmoSegment[]): HistoryState {
  return {
    past: [],
    present: { label: "État initial", segments: initialSegments },
    future: [],
  };
}

/**
 * Enregistre une nouvelle action dans l'historique. Vide la pile "future"
 * (comportement standard undo/redo : une nouvelle action après un undo
 * invalide les redo possibles).
 */
export function pushHistory(state: HistoryState, label: string, segments: RythmoSegment[]): HistoryState {
  const newPast = [...state.past, state.present].slice(-MAX_HISTORY_SIZE);
  return {
    past: newPast,
    present: { label, segments },
    future: [],
  };
}

export function undo(state: HistoryState): HistoryState {
  if (state.past.length === 0) return state;

  const previous = state.past[state.past.length - 1];
  const newPast = state.past.slice(0, -1);

  return {
    past: newPast,
    present: previous,
    future: [state.present, ...state.future],
  };
}

export function redo(state: HistoryState): HistoryState {
  if (state.future.length === 0) return state;

  const next = state.future[0];
  const newFuture = state.future.slice(1);

  return {
    past: [...state.past, state.present],
    present: next,
    future: newFuture,
  };
}

export function canUndo(state: HistoryState): boolean {
  return state.past.length > 0;
}

export function canRedo(state: HistoryState): boolean {
  return state.future.length > 0;
}
