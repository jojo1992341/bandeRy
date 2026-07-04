"""
services/llm_service.py

Intégration IA locale via llama.cpp (bindings llama-cpp-python), pour :
- correction linguistique légère de la bande rythmo
- suggestions de reformulation
- segmentation sémantique assistée (coupures aux frontières de phrases
  plutôt que purement temporelles)

Contrainte absolue du projet : AUCUN LLM distant. Le modèle est un fichier
GGUF local, chargé une seule fois (lazy loading) et exécuté entièrement
sur la machine de l'utilisateur (CPU ou GPU local via les builds
llama.cpp compilés avec CUDA/Metal/Vulkan selon la plateforme).
"""

from __future__ import annotations

from app.core.config import get_settings


class LlmError(Exception):
    pass


class LlmUnavailableError(LlmError):
    """Levée si llama-cpp-python n'est pas installé ou si aucun modèle GGUF n'est configuré."""


class LocalLlmService:
    """Encapsule llama.cpp pour les fonctionnalités IA locales de l'application."""

    def __init__(self) -> None:
        self._settings = get_settings()
        self._llm = None  # chargement paresseux

    def _load_model(self):
        if self._llm is not None:
            return self._llm

        if not self._settings.llama_cpp_model_path:
            raise LlmUnavailableError(
                "Aucun modèle GGUF configuré. Renseignez RYTHMO_LLAMA_CPP_MODEL_PATH "
                "dans le fichier .env avec le chemin local vers un modèle .gguf."
            )

        try:
            from llama_cpp import Llama
        except ImportError as exc:
            raise LlmUnavailableError(
                "Le paquet 'llama-cpp-python' n'est pas installé. "
                "Installez-le avec: pip install llama-cpp-python"
            ) from exc

        try:
            self._llm = Llama(
                model_path=self._settings.llama_cpp_model_path,
                n_ctx=self._settings.llama_cpp_n_ctx,
                n_threads=self._settings.llama_cpp_n_threads,
                verbose=False,
            )
        except Exception as exc:  # noqa: BLE001
            raise LlmUnavailableError(f"Impossible de charger le modèle GGUF: {exc}") from exc

        return self._llm

    def correct_text(self, text: str, language: str = "fr") -> str:
        """
        Corrige les fautes évidentes (orthographe, ponctuation basique)
        d'un segment de bande rythmo, sans en modifier le sens ni la
        longueur approximative (contrainte de synchronisation labiale).
        """
        llm = self._load_model()

        prompt = self._build_correction_prompt(text, language)
        output = llm(
            prompt,
            max_tokens=min(256, len(text.split()) * 4 + 32),
            temperature=0.1,
            stop=["\n\n"],
        )
        corrected = output["choices"][0]["text"].strip()
        return corrected or text

    def suggest_segmentation_breaks(self, text: str, language: str = "fr") -> list[int]:
        """
        Suggère des indices de mots où une coupure de segment serait
        sémantiquement plus pertinente qu'une simple coupure temporelle
        (ex: entre deux propositions plutôt qu'au milieu d'un groupe
        nominal). Retourne une liste d'indices de mots (0-based).

        Format attendu du modèle : une liste d'indices séparés par des
        virgules, rien d'autre (prompt contraint pour un parsing fiable).
        """
        llm = self._load_model()
        words = text.split()

        prompt = (
            f"Texte (langue: {language}) : \"{text}\"\n"
            f"Mots numérotés : {', '.join(f'{i}:{w}' for i, w in enumerate(words))}\n"
            "Indique uniquement les indices de mots après lesquels une coupure de "
            "phrase serait naturelle, séparés par des virgules, sans aucun autre texte.\n"
            "Indices :"
        )

        output = llm(prompt, max_tokens=64, temperature=0.0, stop=["\n"])
        raw = output["choices"][0]["text"].strip()

        indices: list[int] = []
        for token in raw.split(","):
            token = token.strip()
            if token.isdigit():
                idx = int(token)
                if 0 <= idx < len(words):
                    indices.append(idx)

        return sorted(set(indices))

    @staticmethod
    def _build_correction_prompt(text: str, language: str) -> str:
        return (
            f"Corrige uniquement les fautes d'orthographe et de ponctuation du texte "
            f"suivant (langue: {language}), sans changer le sens ni ajouter de mots. "
            f"Réponds uniquement avec le texte corrigé, rien d'autre.\n\n"
            f"Texte : {text}\n"
            f"Texte corrigé :"
        )
