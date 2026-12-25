from copilot.config import Settings
from copilot.embeddings.azure_openai import AzureOpenAIEmbedder
from copilot.embeddings.base import Embedder
from copilot.embeddings.fake import FakeEmbedder
from copilot.llm.azure_openai import AzureOpenAILLM
from copilot.llm.base import LLM
from copilot.llm.fake import FakeLLM
from copilot.store.azure_search import AzureSearchStore


def build_embedder(settings: Settings) -> Embedder:
    if settings.embeddings_provider == "azure":
        return AzureOpenAIEmbedder(
            settings.azure_openai_endpoint,
            settings.azure_openai_key.get_secret_value(),
            settings.azure_openai_embeddings_deployment,
            settings.azure_openai_api_version,
            dimensions=settings.embedding_dimensions,
        )
    return FakeEmbedder()


def build_llm(settings: Settings) -> LLM:
    if settings.llm_provider == "azure":
        return AzureOpenAILLM(
            settings.azure_openai_endpoint,
            settings.azure_openai_key.get_secret_value(),
            settings.azure_openai_chat_deployment,
            settings.azure_openai_api_version,
            max_tokens=settings.llm_max_tokens,
        )
    return FakeLLM()


def build_azure_search_store(settings: Settings) -> AzureSearchStore:
    return AzureSearchStore(
        settings.azure_search_endpoint,
        settings.azure_search_key.get_secret_value(),
        settings.azure_search_index,
    )
