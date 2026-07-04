/**
 * types/api.ts
 *
 * Types TypeScript reflétant strictement les schémas Pydantic du backend
 * (app/api/schemas.py). Toute évolution du backend doit être répercutée ici.
 */

export type ProjectStatus =
  | "created"
  | "importing"
  | "extracting_audio"
  | "transcribing"
  | "aligning"
  | "ready"
  | "exporting"
  | "error";

export interface VideoAsset {
  id: string;
  original_filename: string;
  duration_seconds: number;
  width: number;
  height: number;
  fps: number;
  codec: string;
  has_audio: boolean;
}

export interface AudioAsset {
  id: string;
  stored_path: string;
  sample_rate: number;
  channels: number;
  duration_seconds: number;
  is_denoised: boolean;
}

export interface TranscriptWord {
  id: string;
  text: string;
  start: number;
  end: number;
  confidence: number;
  speaker: string | null;
  is_edited_manually: boolean;
}

export interface RythmoSegment {
  id: string;
  words: TranscriptWord[];
  start: number;
  end: number;
  line_index: number;
  locked: boolean;
}

export interface Project {
  id: string;
  name: string;
  status: ProjectStatus;
  video: VideoAsset | null;
  audio: AudioAsset | null;
  segments: RythmoSegment[];
  created_at: string;
  updated_at: string;
  error_message: string | null;
}

export interface ProjectSummary {
  id: string;
  name: string;
  status: ProjectStatus;
  created_at: string;
  updated_at: string;
}

export interface RythmoBandCue {
  segment_id: string;
  text: string;
  start: number;
  end: number;
  line_index: number;
  word_count: number;
}

export interface RythmoBand {
  project_id: string;
  duration_seconds: number;
  cues: RythmoBandCue[];
}
