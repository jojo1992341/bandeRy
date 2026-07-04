/**
 * hooks/useWaveformData.ts
 *
 * Décode l'audio du projet via l'API Web Audio native du navigateur
 * (100% local, aucun envoi réseau) et calcule des pics min/max par
 * "bucket" temporel, prêts à être dessinés efficacement sur un canvas.
 */

import { useEffect, useState } from "react";

export interface WaveformData {
  peaks: Float32Array; // paires [min, max] par bucket, longueur = 2 * bucketCount
  bucketCount: number;
  durationSeconds: number;
}

const BUCKETS_PER_SECOND = 20;

export function useWaveformData(audioUrl: string | null): {
  data: WaveformData | null;
  isLoading: boolean;
  error: string | null;
} {
  const [data, setData] = useState<WaveformData | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!audioUrl) return;

    let cancelled = false;
    setIsLoading(true);
    setError(null);
    const url = audioUrl;

    async function decode() {
      try {
        const response = await fetch(url);
        const arrayBuffer = await response.arrayBuffer();

        const AudioContextClass = window.AudioContext || (window as any).webkitAudioContext;
        const audioContext = new AudioContextClass();
        const audioBuffer = await audioContext.decodeAudioData(arrayBuffer);

        const channelData = audioBuffer.getChannelData(0); // mono attendu (pipeline backend)
        const durationSeconds = audioBuffer.duration;
        const bucketCount = Math.max(1, Math.floor(durationSeconds * BUCKETS_PER_SECOND));
        const samplesPerBucket = Math.floor(channelData.length / bucketCount);

        const peaks = new Float32Array(bucketCount * 2);
        for (let bucket = 0; bucket < bucketCount; bucket++) {
          let min = 1.0;
          let max = -1.0;
          const start = bucket * samplesPerBucket;
          const end = Math.min(start + samplesPerBucket, channelData.length);
          for (let i = start; i < end; i++) {
            const v = channelData[i];
            if (v < min) min = v;
            if (v > max) max = v;
          }
          peaks[bucket * 2] = min;
          peaks[bucket * 2 + 1] = max;
        }

        audioContext.close();

        if (!cancelled) {
          setData({ peaks, bucketCount, durationSeconds });
        }
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Erreur de décodage audio.");
        }
      } finally {
        if (!cancelled) setIsLoading(false);
      }
    }

    decode();
    return () => {
      cancelled = true;
    };
  }, [audioUrl]);

  return { data, isLoading, error };
}
