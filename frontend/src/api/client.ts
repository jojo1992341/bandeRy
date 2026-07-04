/**
 * api/client.ts
 *
 * Client HTTP vers le backend local Rythmo Studio (127.0.0.1:8000).
 * Aucune requête n'est jamais envoyée vers un service distant :
 * l'URL de base est figée sur localhost.
 */

import type {
  Project,
  ProjectSummary,
  RythmoBand,
  RythmoSegment,
  TranscriptWord,
} from "../types/api";

const BASE_URL = "http://127.0.0.1:8000";

class ApiError extends Error {
  status: number;
  detail: string;

  constructor(status: number, detail: string) {
    super(`API error ${status}: ${detail}`);
    this.status = status;
    this.detail = detail;
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(`${BASE_URL}${path}`, {
    ...options,
    headers: {
      ...(options.body && !(options.body instanceof FormData)
        ? { "Content-Type": "application/json" }
        : {}),
      ...(options.headers || {}),
    },
  });

  if (!response.ok) {
    let detail = response.statusText;
    try {
      const payload = await response.json();
      detail = payload.detail ?? detail;
    } catch {
      // pas de corps JSON exploitable, on garde statusText
    }
    throw new ApiError(response.status, detail);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}

export const api = {
  // --- Projets ---
  createProject: (name: string) =>
    request<Project>("/api/projects", { method: "POST", body: JSON.stringify({ name }) }),

  listProjects: () => request<ProjectSummary[]>("/api/projects"),

  getProject: (projectId: string) => request<Project>(`/api/projects/${projectId}`),

  deleteProject: (projectId: string) =>
    request<void>(`/api/projects/${projectId}`, { method: "DELETE" }),

  // --- Média ---
  uploadVideo: (projectId: string, file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request(`/api/projects/${projectId}/video`, { method: "POST", body: form });
  },

  extractAudio: (projectId: string) =>
    request(`/api/projects/${projectId}/extract-audio`, { method: "POST" }),

  // --- Transcription ---
  transcribe: (projectId: string, language: string | null = "fr") =>
    request<RythmoSegment[]>(`/api/projects/${projectId}/transcribe`, {
      method: "POST",
      body: JSON.stringify({ language }),
    }),

  // --- Bande rythmo ---
  getRythmoBand: (projectId: string) => request<RythmoBand>(`/api/projects/${projectId}/rythmo-band`),

  // --- Édition de segments ---
  updateSegmentWords: (projectId: string, segmentId: string, words: TranscriptWord[]) =>
    request<RythmoSegment>(`/api/projects/${projectId}/segments/${segmentId}/words`, {
      method: "PATCH",
      body: JSON.stringify({ words }),
    }),

  shiftSegment: (projectId: string, segmentId: string, deltaSeconds: number) =>
    request<RythmoSegment>(`/api/projects/${projectId}/segments/${segmentId}/shift`, {
      method: "PATCH",
      body: JSON.stringify({ delta_seconds: deltaSeconds }),
    }),

  splitSegment: (projectId: string, segmentId: string, splitWordId: string) =>
    request<RythmoSegment[]>(`/api/projects/${projectId}/segments/${segmentId}/split`, {
      method: "POST",
      body: JSON.stringify({ split_word_id: splitWordId }),
    }),

  mergeSegments: (projectId: string, firstSegmentId: string, secondSegmentId: string) =>
    request<RythmoSegment>(`/api/projects/${projectId}/segments/merge`, {
      method: "POST",
      body: JSON.stringify({
        first_segment_id: firstSegmentId,
        second_segment_id: secondSegmentId,
      }),
    }),

  findReplace: (projectId: string, search: string, replace: string, caseSensitive = false) =>
    request<{ words_modified: number }>(`/api/projects/${projectId}/segments/find-replace`, {
      method: "POST",
      body: JSON.stringify({ search, replace, case_sensitive: caseSensitive }),
    }),

  audioStreamUrl: (projectId: string) => `${BASE_URL}/api/projects/${projectId}/audio/stream`,
  videoStreamUrl: (projectId: string) => `${BASE_URL}/api/projects/${projectId}/video/stream`,

  // --- Export ---
  exportVideo: (
    projectId: string,
    style: { font_name?: string; font_size?: number; outline_width?: number } = {}
  ) =>
    request<{ project_id: string; file_size_bytes: number; download_url: string }>(
      `/api/projects/${projectId}/export`,
      { method: "POST", body: JSON.stringify(style) }
    ),

  exportDownloadUrl: (projectId: string) => `${BASE_URL}/api/projects/${projectId}/export/download`,

  // --- IA locale (llama.cpp) ---
  correctSegment: (projectId: string, segmentId: string, language = "fr") =>
    request<{ segment_id: string; original_text: string; corrected_text: string }>(
      `/api/projects/${projectId}/segments/${segmentId}/correct`,
      { method: "POST", body: JSON.stringify({ language }) }
    ),

  // --- Paramètres ---
  getSettings: () =>
    request<{
      whisper_model_size: string;
      whisper_device: string;
      whisper_compute_type: string;
      llama_cpp_model_path: string;
      llama_cpp_n_ctx: number;
      ffmpeg_binary: string;
    }>("/api/settings"),

  updateSettings: (updates: {
    whisper_model_size?: string;
    whisper_device?: string;
    llama_cpp_model_path?: string;
  }) =>
    request("/api/settings", { method: "PUT", body: JSON.stringify(updates) }),
};

export { ApiError };
