/**
 * hooks/useKeyboardShortcuts.ts
 *
 * Gestion centralisée des raccourcis clavier de l'éditeur.
 * Ignore les événements clavier provenant de champs de saisie (input,
 * textarea, contentEditable) pour ne pas interférer avec la frappe
 * normale de texte lors de l'édition d'un mot.
 */

import { useEffect } from "react";

export interface KeyboardShortcutHandlers {
  onUndo?: () => void;
  onRedo?: () => void;
  onTogglePlay?: () => void;
  onFindReplace?: () => void;
  onDelete?: () => void;
  onCopy?: () => void;
  onPaste?: () => void;
  onEscape?: () => void;
}

function isEditableTarget(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false;
  const tag = target.tagName.toLowerCase();
  return tag === "input" || tag === "textarea" || target.isContentEditable;
}

export function useKeyboardShortcuts(handlers: KeyboardShortcutHandlers) {
  useEffect(() => {
    function onKeyDown(event: KeyboardEvent) {
      const isEditable = isEditableTarget(event.target);
      const modifier = event.ctrlKey || event.metaKey;

      // Undo / Redo : disponibles même dans les champs de saisie standards
      // du navigateur, mais on préfère les court-circuiter explicitement
      // pour piloter notre propre pile d'historique métier.
      if (modifier && event.key.toLowerCase() === "z" && !event.shiftKey) {
        event.preventDefault();
        handlers.onUndo?.();
        return;
      }
      if (modifier && (event.key.toLowerCase() === "y" || (event.key.toLowerCase() === "z" && event.shiftKey))) {
        event.preventDefault();
        handlers.onRedo?.();
        return;
      }

      if (isEditable) return; // le reste des raccourcis ne s'applique pas en saisie de texte

      if (event.code === "Space") {
        event.preventDefault();
        handlers.onTogglePlay?.();
        return;
      }
      if (modifier && event.key.toLowerCase() === "f") {
        event.preventDefault();
        handlers.onFindReplace?.();
        return;
      }
      if (event.key === "Delete" || event.key === "Backspace") {
        handlers.onDelete?.();
        return;
      }
      if (modifier && event.key.toLowerCase() === "c") {
        handlers.onCopy?.();
        return;
      }
      if (modifier && event.key.toLowerCase() === "v") {
        handlers.onPaste?.();
        return;
      }
      if (event.key === "Escape") {
        handlers.onEscape?.();
      }
    }

    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [handlers]);
}
