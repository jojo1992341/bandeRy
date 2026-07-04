/**
 * hooks/useSyncedPlayback.ts
 *
 * Hook central de synchronisation vidéo <-> bande rythmo.
 * Expose le temps courant (mis à jour à haute fréquence via
 * requestAnimationFrame pour une fluidité 60fps) et les cues actives.
 */

import { useCallback, useEffect, useRef, useState } from "react";
import type { RythmoBandCue } from "../types/api";

interface UseSyncedPlaybackResult {
  videoRef: React.RefObject<HTMLVideoElement>;
  currentTime: number;
  isPlaying: boolean;
  activeCues: RythmoBandCue[];
  play: () => void;
  pause: () => void;
  togglePlay: () => void;
  seekTo: (seconds: number) => void;
}

export function useSyncedPlayback(cues: RythmoBandCue[]): UseSyncedPlaybackResult {
  const videoRef = useRef<HTMLVideoElement>(null);
  const [currentTime, setCurrentTime] = useState(0);
  const [isPlaying, setIsPlaying] = useState(false);
  const rafRef = useRef<number | null>(null);

  const tick = useCallback(() => {
    const video = videoRef.current;
    if (video) {
      setCurrentTime(video.currentTime);
    }
    rafRef.current = requestAnimationFrame(tick);
  }, []);

  useEffect(() => {
    rafRef.current = requestAnimationFrame(tick);
    return () => {
      if (rafRef.current !== null) cancelAnimationFrame(rafRef.current);
    };
  }, [tick]);

  useEffect(() => {
    const video = videoRef.current;
    if (!video) return;

    const onPlay = () => setIsPlaying(true);
    const onPause = () => setIsPlaying(false);

    video.addEventListener("play", onPlay);
    video.addEventListener("pause", onPause);
    return () => {
      video.removeEventListener("play", onPlay);
      video.removeEventListener("pause", onPause);
    };
  }, []);

  const play = useCallback(() => {
    videoRef.current?.play();
  }, []);

  const pause = useCallback(() => {
    videoRef.current?.pause();
  }, []);

  const togglePlay = useCallback(() => {
    const video = videoRef.current;
    if (!video) return;
    if (video.paused) {
      video.play();
    } else {
      video.pause();
    }
  }, []);

  const seekTo = useCallback((seconds: number) => {
    const video = videoRef.current;
    if (!video) return;
    video.currentTime = seconds;
    setCurrentTime(seconds);
  }, []);

  const activeCues = cues.filter((cue) => currentTime >= cue.start && currentTime <= cue.end);

  return { videoRef, currentTime, isPlaying, activeCues, play, pause, togglePlay, seekTo };
}
