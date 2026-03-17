"""Unit tests for braindump.core.llm_provider module."""

from unittest.mock import patch, MagicMock

import pytest

from braindump.core.llm_provider import (
    get_ram_gb,
    recommend_model,
    create_provider,
    MODEL_OPTIONS,
    OllamaProvider,
    AnthropicProvider,
    OpenAIProvider,
)


def test_get_ram_gb_returns_positive():
    """Test get_ram_gb returns a positive float."""
    ram = get_ram_gb()
    assert isinstance(ram, float)
    assert ram > 0


def test_recommend_model_gemma_low_ram():
    """Test recommend_model selects gemma3:1b for < 8GB."""
    model = recommend_model(4.0)
    assert model == "gemma3:1b"


def test_recommend_model_llama_8gb():
    """Test recommend_model selects llama3.2:3b for 8GB."""
    model = recommend_model(8.0)
    assert model == "llama3.2:3b"


def test_recommend_model_qwen7b_16gb():
    """Test recommend_model selects qwen2.5:7b for 16GB."""
    model = recommend_model(16.0)
    assert model == "qwen2.5:7b"


def test_recommend_model_qwen14b_20gb():
    """Test recommend_model selects qwen2.5:14b for 20GB."""
    model = recommend_model(20.0)
    assert model == "qwen2.5:14b"


def test_recommend_model_edge_cases():
    """Test recommend_model at boundary values."""
    assert recommend_model(7.99) == "gemma3:1b"
    assert recommend_model(8.0) == "llama3.2:3b"
    assert recommend_model(15.99) == "llama3.2:3b"
    assert recommend_model(16.0) == "qwen2.5:7b"
    assert recommend_model(19.99) == "qwen2.5:7b"
    assert recommend_model(20.0) == "qwen2.5:14b"


def test_model_options_has_required_fields():
    """Test MODEL_OPTIONS contains required fields."""
    assert len(MODEL_OPTIONS) > 0
    for opt in MODEL_OPTIONS:
        assert "name" in opt
        assert "model" in opt
        assert "desc" in opt
        assert "ram" in opt


def test_model_options_covers_range():
    """Test MODEL_OPTIONS covers typical RAM configurations."""
    models = [opt["model"] for opt in MODEL_OPTIONS]
    assert "gemma3:1b" in models
    assert "llama3.2:3b" in models
    assert "qwen2.5:7b" in models
    assert "qwen2.5:14b" in models


def test_create_provider_ollama_default():
    """Test create_provider creates OllamaProvider with default model."""
    config = {"provider": "ollama"}
    with patch("braindump.core.llm_provider.get_ram_gb", return_value=16.0):
        provider = create_provider(config)
        assert isinstance(provider, OllamaProvider)
        assert provider.model == "qwen2.5:7b"


def test_create_provider_ollama_explicit_model():
    """Test create_provider respects explicit model in config."""
    config = {"provider": "ollama", "model": "gemma3:1b"}
    provider = create_provider(config)
    assert isinstance(provider, OllamaProvider)
    assert provider.model == "gemma3:1b"


def test_create_provider_anthropic():
    """Test create_provider creates AnthropicProvider."""
    config = {"provider": "anthropic", "api_key": "test-key"}
    provider = create_provider(config)
    assert isinstance(provider, AnthropicProvider)


def test_create_provider_anthropic_custom_model():
    """Test create_provider respects Anthropic model override."""
    config = {
        "provider": "anthropic",
        "api_key": "test-key",
        "model": "claude-3-sonnet-20240229",
    }
    provider = create_provider(config)
    assert provider.model == "claude-3-sonnet-20240229"


def test_create_provider_openai():
    """Test create_provider creates OpenAIProvider."""
    config = {"provider": "openai", "api_key": "test-key"}
    provider = create_provider(config)
    assert isinstance(provider, OpenAIProvider)


def test_create_provider_openai_custom_model():
    """Test create_provider respects OpenAI model override."""
    config = {"provider": "openai", "api_key": "test-key", "model": "gpt-4"}
    provider = create_provider(config)
    assert provider.model == "gpt-4"


def test_create_provider_case_insensitive():
    """Test create_provider is case-insensitive for provider name."""
    config = {"provider": "OLLAMA"}
    provider = create_provider(config)
    assert isinstance(provider, OllamaProvider)


def test_create_provider_invalid_provider():
    """Test create_provider raises ValueError for unknown provider."""
    config = {"provider": "unknown"}
    with pytest.raises(ValueError, match="Unknown provider"):
        create_provider(config)


def test_create_provider_anthropic_requires_api_key():
    """Test create_provider raises KeyError if Anthropic missing api_key."""
    config = {"provider": "anthropic"}
    with pytest.raises(KeyError):
        create_provider(config)


def test_create_provider_openai_requires_api_key():
    """Test create_provider raises KeyError if OpenAI missing api_key."""
    config = {"provider": "openai"}
    with pytest.raises(KeyError):
        create_provider(config)


def test_ollama_provider_has_base_url():
    """Test OllamaProvider has correct BASE_URL."""
    assert OllamaProvider.BASE_URL == "http://localhost:11434"


def test_anthropic_provider_has_base_url():
    """Test AnthropicProvider has correct BASE_URL."""
    assert AnthropicProvider.BASE_URL == "https://api.anthropic.com"


def test_openai_provider_has_base_url():
    """Test OpenAIProvider has correct BASE_URL."""
    assert OpenAIProvider.BASE_URL == "https://api.openai.com"
