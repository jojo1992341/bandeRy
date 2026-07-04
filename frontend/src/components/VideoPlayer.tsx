/**
 * components/VideoPlayer.tsx
 *
 * Lecteur vidéo HTML5 natif, connecté au hook de synchronisation.
 * Sert de "source de vérité" temporelle pour toute l'application :
 * la bande rythmo et la timeline suivent son currentTime.
 */

import type { RefObject } from "react";

interface VideoPlayerProps {
  videoRef: RefObject<HTMLVideoElement>;
  src: string;
}

export function VideoPlayer({ videoRef, src }: VideoPlayerProps) {
  return (
    <div className="video-player">
      <video ref={videoRef} src={src} controls={false} preload="auto" style={{ width: "100%", display: "block" }} />
    </div>
  );
}
