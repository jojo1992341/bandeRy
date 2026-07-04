/**
 * components/RythmoBand.tsx
 *
 * Affichage de la bande rythmo synchronisée : le texte défile
 * horizontalement en fonction du temps courant de la vidéo, exactement
 * comme une bande rythmo physique de studio de doublage.
 *
 * Principe : à chaque instant, on calcule la position horizontale de
 * chaque cue en fonction de son `start`/`end` par rapport au temps
 * courant, avec une fenêtre de lecture (lookahead) fixe en secondes.
 */

import { useMemo } from "react";
import type { RythmoBandCue } from "../types/api";

interface RythmoBandProps {
  cues: RythmoBandCue[];
  currentTime: number;
  onCueClick?: (cue: RythmoBandCue) => void;
  lookaheadSeconds?: number;
  pixelsPerSecond?: number;
}

export function RythmoBand({
  cues,
  currentTime,
  onCueClick,
  lookaheadSeconds = 4,
  pixelsPerSecond = 160,
}: RythmoBandProps) {
  const visibleCues = useMemo(
    () =>
      cues.filter(
        (cue) => cue.end >= currentTime - 1 && cue.start <= currentTime + lookaheadSeconds
      ),
    [cues, currentTime, lookaheadSeconds]
  );

  return (
    <div className="rythmo-band" role="region" aria-label="Bande rythmo">
      <div
        className="rythmo-band__playhead"
        style={{
          position: "absolute",
          left: "50%",
          top: 0,
          bottom: 0,
          width: 2,
          background: "var(--rythmo-playhead-color, #ff3b30)",
          zIndex: 10,
        }}
      />
      <div
        className="rythmo-band__track"
        style={{
          position: "relative",
          transform: `translateX(${(-currentTime * pixelsPerSecond) + window.innerWidth / 2}px)`,
          transition: "transform 0.05s linear",
          whiteSpace: "nowrap",
          height: 48,
        }}
      >
        {visibleCues.map((cue) => {
          const isActive = currentTime >= cue.start && currentTime <= cue.end;
          const left = cue.start * pixelsPerSecond;
          const width = Math.max((cue.end - cue.start) * pixelsPerSecond, 20);

          return (
            <button
              key={cue.segment_id}
              type="button"
              onClick={() => onCueClick?.(cue)}
              className={`rythmo-band__cue${isActive ? " rythmo-band__cue--active" : ""}`}
              style={{
                position: "absolute",
                left,
                width,
                top: cue.line_index * 24,
                height: 22,
                fontFamily: "monospace",
                fontSize: 14,
                textAlign: "left",
                background: isActive ? "#ffd60a" : "transparent",
                border: "none",
                cursor: "pointer",
                padding: "0 4px",
                overflow: "hidden",
                textOverflow: "ellipsis",
              }}
              title={cue.text}
            >
              {cue.text}
            </button>
          );
        })}
      </div>
    </div>
  );
}
