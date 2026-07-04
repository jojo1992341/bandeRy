/**
 * components/Timeline.tsx
 *
 * Timeline professionnelle : waveform rendue sur GPU (WebGL), zoom
 * molette, cues déplaçables au glisser-déposer, playhead synchronisé.
 */

import { useEffect, useRef, useState, useCallback } from "react";
import type { RythmoBandCue } from "../types/api";
import { useWaveformData } from "../hooks/useWaveformData";
import { WebglWaveformRenderer } from "../rendering/webglWaveformRenderer";

interface TimelineProps {
  audioUrl: string | null;
  cues: RythmoBandCue[];
  currentTime: number;
  onSeek: (seconds: number) => void;
  onCueDrag?: (cueId: string, deltaSeconds: number) => void;
  selectedCueIds?: Set<string>;
  onSelectCue?: (cueId: string, additive: boolean) => void;
}

const MIN_PIXELS_PER_SECOND = 20;
const MAX_PIXELS_PER_SECOND = 800;

export function Timeline({
  audioUrl,
  cues,
  currentTime,
  onSeek,
  onCueDrag,
  selectedCueIds,
  onSelectCue,
}: TimelineProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const rendererRef = useRef<WebglWaveformRenderer | null>(null);
  const containerRef = useRef<HTMLDivElement>(null);

  const [pixelsPerSecond, setPixelsPerSecond] = useState(120);
  const [scrollX, setScrollX] = useState(0);
  const [glError, setGlError] = useState<string | null>(null);

  const { data: waveform } = useWaveformData(audioUrl);

  // --- Initialisation du renderer WebGL (une fois le canvas monté) ---
  useEffect(() => {
    if (!canvasRef.current) return;
    try {
      rendererRef.current = new WebglWaveformRenderer(canvasRef.current);
      setGlError(null);
    } catch (err) {
      setGlError(err instanceof Error ? err.message : "Erreur d'initialisation WebGL.");
    }
    return () => {
      rendererRef.current?.dispose();
      rendererRef.current = null;
    };
  }, []);

  // --- Chargement des données de waveform dans le GPU ---
  useEffect(() => {
    if (!waveform || !rendererRef.current) return;
    const bucketsPerSecond = waveform.bucketCount / waveform.durationSeconds;
    rendererRef.current.setWaveformPeaks(waveform.peaks, bucketsPerSecond);
  }, [waveform]);

  // --- Boucle de rendu (60fps tant que le composant est monté) ---
  useEffect(() => {
    let rafId: number;
    const loop = () => {
      rendererRef.current?.render(scrollX, pixelsPerSecond);
      rafId = requestAnimationFrame(loop);
    };
    rafId = requestAnimationFrame(loop);
    return () => cancelAnimationFrame(rafId);
  }, [scrollX, pixelsPerSecond]);

  // --- Centre automatiquement le scroll sur le playhead ---
  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;
    const targetScroll = currentTime * pixelsPerSecond - container.clientWidth / 2;
    setScrollX(Math.max(0, targetScroll));
  }, [currentTime, pixelsPerSecond]);

  // --- Zoom molette (Ctrl + molette, comme la plupart des DAW/NLE) ---
  const handleWheel = useCallback((event: React.WheelEvent) => {
    if (!event.ctrlKey) return;
    event.preventDefault();
    setPixelsPerSecond((prev) => {
      const next = prev * (event.deltaY < 0 ? 1.1 : 0.9);
      return Math.min(MAX_PIXELS_PER_SECOND, Math.max(MIN_PIXELS_PER_SECOND, next));
    });
  }, []);

  const handleTrackClick = useCallback(
    (event: React.MouseEvent<HTMLDivElement>) => {
      const container = containerRef.current;
      if (!container) return;
      const rect = container.getBoundingClientRect();
      const clickX = event.clientX - rect.left + scrollX;
      onSeek(clickX / pixelsPerSecond);
    },
    [scrollX, pixelsPerSecond, onSeek]
  );

  // --- Glisser-déposer d'une cue ---
  const dragState = useRef<{ cueId: string; startX: number; deltaSeconds: number } | null>(null);

  const handleCueMouseDown = useCallback(
    (event: React.MouseEvent, cueId: string) => {
      event.stopPropagation();
      onSelectCue?.(cueId, event.shiftKey || event.ctrlKey || event.metaKey);
      dragState.current = { cueId, startX: event.clientX, deltaSeconds: 0 };

      const handleMouseMove = (moveEvent: MouseEvent) => {
        if (!dragState.current) return;
        const deltaPx = moveEvent.clientX - dragState.current.startX;
        dragState.current.deltaSeconds = deltaPx / pixelsPerSecond;
      };

      const handleMouseUp = () => {
        if (dragState.current && Math.abs(dragState.current.deltaSeconds) > 0.01) {
          onCueDrag?.(dragState.current.cueId, dragState.current.deltaSeconds);
        }
        dragState.current = null;
        window.removeEventListener("mousemove", handleMouseMove);
        window.removeEventListener("mouseup", handleMouseUp);
      };

      window.addEventListener("mousemove", handleMouseMove);
      window.addEventListener("mouseup", handleMouseUp);
    },
    [pixelsPerSecond, onCueDrag, onSelectCue]
  );

  return (
    <div className="timeline" ref={containerRef} onWheel={handleWheel}>
      {glError && <div className="timeline__gl-error">Rendu GPU indisponible : {glError} (fallback CPU recommandé)</div>}

      <div className="timeline__canvas-wrapper" onClick={handleTrackClick} style={{ position: "relative", height: 80 }}>
        <canvas ref={canvasRef} style={{ width: "100%", height: "100%", display: "block" }} />

        {/* Cues superposées en DOM (le texte reste net à tout zoom, contrairement à du texte rendu en WebGL) */}
        {cues.map((cue) => {
          const left = cue.start * pixelsPerSecond - scrollX;
          const width = Math.max((cue.end - cue.start) * pixelsPerSecond, 4);
          const isSelected = selectedCueIds?.has(cue.segment_id) ?? false;

          return (
            <div
              key={cue.segment_id}
              onMouseDown={(e) => handleCueMouseDown(e, cue.segment_id)}
              className={`timeline__cue${isSelected ? " timeline__cue--selected" : ""}`}
              style={{
                position: "absolute",
                left,
                width,
                top: cue.line_index * 20,
                height: 18,
                cursor: "grab",
              }}
              title={cue.text}
            >
              {cue.text}
            </div>
          );
        })}

        {/* Playhead */}
        <div
          className="timeline__playhead"
          style={{
            position: "absolute",
            left: currentTime * pixelsPerSecond - scrollX,
            top: 0,
            bottom: 0,
            width: 2,
            background: "var(--rythmo-playhead-color, #ff3b30)",
            pointerEvents: "none",
          }}
        />
      </div>

      <div className="timeline__zoom-controls">
        <button type="button" onClick={() => setPixelsPerSecond((p) => Math.max(MIN_PIXELS_PER_SECOND, p * 0.8))}>
          −
        </button>
        <span>{Math.round(pixelsPerSecond)} px/s</span>
        <button type="button" onClick={() => setPixelsPerSecond((p) => Math.min(MAX_PIXELS_PER_SECOND, p * 1.25))}>
          +
        </button>
      </div>
    </div>
  );
}
