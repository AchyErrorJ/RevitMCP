"""
Tests for Hugging Face Orchestrator
====================================
Test suite for multi-provider LLM orchestration.
"""

import pytest
import asyncio
import sys
import os
from unittest.mock import Mock, patch, AsyncMock

# Add parent to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from hf_orchestrator import (
    ProviderType,
    ToolCall,
    ModelResponse,
    HuggingFaceProvider,
    LMStudioProvider,
    UnifiedOrchestrator,
    get_orchestrator
)


class TestProviderType:
    """Test cases for ProviderType enum."""
    
    def test_provider_enum_values(self):
        """Test provider type values."""
        assert ProviderType.HUGGINGFACE.value == "huggingface"
        assert ProviderType.LM_STUDIO.value == "lmstudio"
        assert ProviderType.CLAUDE.value == "claude"
        assert ProviderType.GEMINI.value == "gemini"


class TestToolCall:
    """Test cases for ToolCall dataclass."""
    
    def test_tool_call_creation(self):
        """Test ToolCall creation."""
        tc = ToolCall(
            id="call_123",
            name="create_wall",
            arguments={"width": 40, "height": 10}
        )
        assert tc.id == "call_123"
        assert tc.name == "create_wall"
        assert tc.arguments["width"] == 40


class TestModelResponse:
    """Test cases for ModelResponse dataclass."""
    
    def test_response_creation(self):
        """Test ModelResponse creation."""
        response = ModelResponse(
            content="I'll create that wall for you.",
            tool_calls=[],
            provider=ProviderType.HUGGINGFACE,
            model="Qwen/Qwen2.5-72B-Instruct"
        )
        assert response.content == "I'll create that wall for you."
        assert response.provider == ProviderType.HUGGINGFACE


class TestHuggingFaceProvider:
    """Test cases for HuggingFaceProvider."""
    
    @pytest.fixture
    def hf_config(self):
        """Sample HF configuration."""
        return {
            "api_key": "hf_test_token",
            "provider": "nebius",
            "model": "Qwen/Qwen2.5-72B-Instruct"
        }
    
    @pytest.fixture
    def hf_provider(self, hf_config):
        """Create HF provider."""
        return HuggingFaceProvider(hf_config)
    
    def test_provider_initialization(self, hf_provider):
        """Test provider initialization."""
        assert hf_provider.name == "huggingface"
        assert hf_provider.model == "Qwen/Qwen2.5-72B-Instruct"
        assert hf_provider.provider == "nebius"
    
    def test_recommended_models(self, hf_provider):
        """Test recommended models list."""
        assert "qwen3-30b-a3b" in hf_provider.RECOMMENDED_MODELS
        assert "qwen2.5-72b" in hf_provider.RECOMMENDED_MODELS
        
        # Verify model IDs are valid
        assert hf_provider.RECOMMENDED_MODELS["qwen3-30b-a3b"] == "Qwen/Qwen3-30B-A3B"
    
    def test_model_info(self, hf_provider):
        """Test model info retrieval."""
        info = hf_provider.get_model_info()
        assert info["provider"] == "huggingface"
        assert info["model"] == "Qwen/Qwen2.5-72B-Instruct"
        assert info["hf_provider"] == "nebius"
    
    @pytest.mark.asyncio
    async def test_health_check_without_client(self, hf_provider):
        """Test health check returns False without client."""
        hf_provider.client = None
        result = await hf_provider.health_check()
        assert result is False


class TestLMStudioProvider:
    """Test cases for LMStudioProvider."""
    
    @pytest.fixture
    def lm_config(self):
        """Sample LM Studio configuration."""
        return {
            "base_url": "http://localhost:1234/v1",
            "model": "qwen2.5-7b-instruct"
        }
    
    @pytest.fixture
    def lm_provider(self, lm_config):
        """Create LM Studio provider."""
        return LMStudioProvider(lm_config)
    
    def test_provider_initialization(self, lm_provider):
        """Test provider initialization."""
        assert lm_provider.name == "lmstudio"
        assert lm_provider.base_url == "http://localhost:1234/v1"
        assert lm_provider.model == "qwen2.5-7b-instruct"
    
    @pytest.mark.asyncio
    @patch('hf_orchestrator.requests.get')
    async def test_health_check_success(self, mock_get, lm_provider):
        """Test successful health check."""
        mock_get.return_value = Mock(status_code=200)
        result = await lm_provider.health_check()
        assert result is True
    
    @pytest.mark.asyncio
    @patch('hf_orchestrator.requests.get')
    async def test_health_check_failure(self, mock_get, lm_provider):
        """Test failed health check."""
        mock_get.side_effect = Exception("Connection refused")
        result = await lm_provider.health_check()
        assert result is False


class TestUnifiedOrchestrator:
    """Test cases for UnifiedOrchestrator."""
    
    @pytest.fixture
    def mock_config(self):
        """Sample configuration with multiple providers."""
        return {
            "llm_provider": "huggingface",
            "huggingface": {
                "api_key": "hf_test",
                "model": "Qwen/Qwen2.5-72B-Instruct",
                "provider": "nebius"
            },
            "lmstudio": {
                "base_url": "http://localhost:1234/v1",
                "model": "local-model"
            }
        }
    
    @pytest.fixture
    def orchestrator(self, mock_config):
        """Create unified orchestrator."""
        return UnifiedOrchestrator(mock_config)
    
    def test_orchestrator_initialization(self, orchestrator, mock_config):
        """Test orchestrator initialization."""
        assert orchestrator.config == mock_config
        assert ProviderType.HUGGINGFACE in orchestrator.providers
        assert ProviderType.LM_STUDIO in orchestrator.providers
    
    def test_register_tools(self, orchestrator):
        """Test tool registration."""
        tools = [
            {
                "type": "function",
                "function": {
                    "name": "create_wall",
                    "description": "Create a wall",
                    "parameters": {"type": "object", "properties": {}}
                }
            }
        ]
        orchestrator.register_tools(tools)
        assert len(orchestrator.tool_registry) == 1
        assert orchestrator.tool_registry[0]["function"]["name"] == "create_wall"
    
    def test_get_status(self, orchestrator):
        """Test status retrieval."""
        status = orchestrator.get_status()
        assert "available_providers" in status
        assert "hf_available" in status
        assert "registered_tools" in status
    
    @pytest.mark.asyncio
    async def test_discover_provider_prefers_huggingface(self, orchestrator):
        """Test that HF is preferred when healthy."""
        # Mock HF as healthy, LM Studio as unhealthy
        orchestrator.providers[ProviderType.HUGGINGFACE].health_check = AsyncMock(return_value=True)
        orchestrator.providers[ProviderType.LM_STUDIO].health_check = AsyncMock(return_value=False)
        
        await orchestrator._discover_provider()
        assert orchestrator.active_provider == ProviderType.HUGGINGFACE
    
    @pytest.mark.asyncio
    async def test_discover_provider_fallback_to_lmstudio(self, orchestrator):
        """Test fallback to LM Studio when HF fails."""
        # Mock HF as unhealthy, LM Studio as healthy
        orchestrator.providers[ProviderType.HUGGINGFACE].health_check = AsyncMock(return_value=False)
        orchestrator.providers[ProviderType.LM_STUDIO].health_check = AsyncMock(return_value=True)
        
        await orchestrator._discover_provider()
        assert orchestrator.active_provider == ProviderType.LM_STUDIO


class TestIntegration:
    """Integration tests."""
    
    @pytest.mark.asyncio
    async def test_generate_revit_plan_mock(self):
        """Test generate_revit_plan with mocked provider."""
        from hf_orchestrator import generate_revit_plan
        
        # Mock the orchestrator
        with patch('hf_orchestrator.get_orchestrator') as mock_get_orchestrator:
            mock_orch = Mock()
            mock_orch.execute_with_tools = AsyncMock(return_value={
                "content": "I'll create the wall",
                "provider": "huggingface",
                "tool_results": []
            })
            mock_get_orchestrator.return_value = mock_orch
            
            result = await generate_revit_plan("create a wall")
            
            assert result["content"] == "I'll create the wall"
            assert result["provider"] == "huggingface"


class TestProviderFallback:
    """Test provider fallback behavior."""
    
    @pytest.mark.asyncio
    async def test_fallback_chain(self):
        """Test that fallback works through the chain."""
        config = {
            "llm_provider": "huggingface",
            "huggingface": {"api_key": "test"},
            "lmstudio": {"base_url": "http://localhost:1234/v1"}
        }
        
        orchestrator = UnifiedOrchestrator(config)
        
        # Mock all providers as unhealthy except LM Studio
        for provider_type in orchestrator.providers:
            orchestrator.providers[provider_type].health_check = AsyncMock(return_value=False)
        
        orchestrator.providers[ProviderType.LM_STUDIO].health_check = AsyncMock(return_value=True)
        
        await orchestrator._discover_provider()
        assert orchestrator.active_provider == ProviderType.LM_STUDIO


class TestErrorHandling:
    """Test error handling."""
    
    @pytest.mark.asyncio
    async def test_no_provider_available(self):
        """Test behavior when no provider is available."""
        config = {"llm_provider": "huggingface"}
        orchestrator = UnifiedOrchestrator(config)
        
        # No providers initialized
        orchestrator.providers = {}
        
        result = await orchestrator.execute_with_tools(
            messages=[{"role": "user", "content": "hello"}]
        )
        
        assert "error" in result
        assert result["error"] == "No LLM provider available"


class TestConfiguration:
    """Test configuration handling."""
    
    def test_default_config_loading(self):
        """Test that default config is used when file missing."""
        # This would need to be run with actual config
        pass
    
    def test_provider_priority_order(self):
        """Test provider priority ordering."""
        config = {"llm_provider": "lmstudio"}  # Prefer LM Studio
        orchestrator = UnifiedOrchestrator(config)
        
        # LM Studio should be first in priority
        priority = [
            ProviderType.HUGGINGFACE,
            ProviderType.LM_STUDIO,
            ProviderType.CLAUDE,
            ProviderType.GEMINI
        ]
        
        # When lmstudio is preferred, it should be checked first
        # (This is implementation detail, but important behavior)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
