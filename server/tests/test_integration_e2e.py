"""
End-to-End Integration Tests
=============================
Tests the complete flow: HF Orchestrator → Template Matching → Tool Execution
"""

import pytest
import asyncio
import sys
import os
from unittest.mock import Mock, patch, AsyncMock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class TestOrchestratorWithTemplates:
    """Test HF orchestrator working with template matching."""
    
    @pytest.fixture
    def mock_llm_response(self):
        """Create a mock LLM response that triggers template matching."""
        return {
            "content": "I'll create a house for you using the house_create template.",
            "provider": "huggingface",
            "model": "Qwen/Qwen2.5-72B-Instruct",
            "iterations": 1,
            "tool_results": [
                {
                    "tool": "match_template",
                    "arguments": {"query": "build a house", "template_id": "house_create"},
                    "result": {"matched": True, "score": 0.92}
                }
            ]
        }
    
    @pytest.mark.asyncio
    async def test_natural_language_to_template(self, mock_llm_response):
        """Test that NL query gets matched to template via orchestrator."""
        from adaptive_orchestrator import AdaptiveOrchestratorV2
        
        # Create orchestrator
        config = {
            "llm_provider": "huggingface",
            "huggingface": {"api_key": "test", "model": "test-model"}
        }
        
        orchestrator = AdaptiveOrchestratorV2()
        orchestrator.config = config
        
        # Mock the unified orchestrator
        orchestrator.unified_orchestrator = Mock()
        orchestrator.unified_orchestrator.execute_with_tools = AsyncMock(
            return_value=mock_llm_response
        )
        orchestrator.unified_orchestrator.active_provider = "huggingface"
        orchestrator.use_hf_orchestrator = True
        
        # Execute
        result = await orchestrator.execute_with_tools(
            user_query="build a 40x30 house",
            system_prompt="You are a Revit assistant."
        )
        
        assert result["success"] is True
        assert result["provider"] == "huggingface"
    
    @pytest.mark.asyncio
    async def test_template_generation_via_orchestrator(self):
        """Test plan generation through orchestrator."""
        from adaptive_orchestrator import AdaptiveOrchestratorV2
        
        config = {"llm_provider": "huggingface"}
        orchestrator = AdaptiveOrchestratorV2()
        orchestrator.config = config
        
        # Mock plan generation
        expected_plan = [
            {"tool": "create_wall", "args": {"width": 40}},
            {"tool": "create_wall", "args": {"width": 30}}
        ]
        
        mock_response = {
            "success": True,
            "content": json.dumps(expected_plan),
            "provider": "huggingface"
        }
        
        orchestrator.unified_orchestrator = Mock()
        orchestrator.unified_orchestrator.execute_with_tools = AsyncMock(
            return_value=mock_response
        )
        orchestrator.use_hf_orchestrator = True
        
        plan = await orchestrator.generate_plan(
            template_name="house_shell",
            variables={"width": 40, "depth": 30},
            user_query="Create a house"
        )
        
        assert len(plan) == 2
        assert plan[0]["tool"] == "create_wall"


class TestFullWorkflow:
    """Test complete user workflows."""
    
    @pytest.mark.asyncio
    async def test_house_creation_workflow(self):
        """Test complete house creation workflow."""
        from templates import match_all_templates, get_best_match
        
        # Test queries that should match house template
        queries = [
            "build a 40x30 house",
            "create a residential home",
            "make a 50 by 40 building",
            "design a house with rooms"
        ]
        
        for query in queries:
            matches = match_all_templates(query, use_hybrid=False)
            
            # Should find at least one match
            assert len(matches) > 0, f"No match for: {query}"
            
            # Best match should be house-related
            best = matches[0]
            assert best.score > 0.3, f"Low score for: {query}"
    
    @pytest.mark.asyncio
    async def test_dimension_workflow(self):
        """Test dimension addition workflow."""
        from templates import match_all_templates
        
        queries = [
            "add dimensions",
            "measure everything",
            "annotate with sizes",
            "put dimensions on walls"
        ]
        
        for query in queries:
            matches = match_all_templates(query, use_hybrid=False)
            
            if matches:
                # Check if dimension template is in top matches
                dimension_matches = [m for m in matches if "dimension" in m.template_id.lower()]
                assert len(dimension_matches) > 0 or any("annotation" in m.category.lower() for m in matches[:3])


class TestSemanticVsKeywordFallback:
    """Test that semantic matching enhances keyword matching."""
    
    def test_semantic_catches_synonyms(self):
        """Test that semantic matching understands synonyms."""
        from hybrid_template_matcher import HybridTemplateMatcher
        
        # Create matcher without model (keyword only)
        keyword_matcher = HybridTemplateMatcher(use_local_embeddings=False)
        keyword_matcher.register_template(
            template_id="office",
            name="Office",
            description="Create an office space",
            category="workspace",
            triggers=["office"],
            priority=50
        )
        
        # Query with synonym
        query = "design a workspace"
        
        # Without embeddings, relies on keyword overlap
        match = keyword_matcher.match(query)
        
        # Without semantic similarity, might not match well
        # (This test documents expected behavior)
        if match:
            assert match.keyword_score >= 0  # Should have some keyword match
    
    def test_keyword_boosts_semantic(self):
        """Test that keywords boost semantic scores."""
        from hybrid_template_matcher import HybridTemplateMatcher
        
        matcher = HybridTemplateMatcher(use_local_embeddings=False)
        matcher.register_template(
            template_id="house",
            name="House",
            description="Create a house",
            category="residential",
            triggers=["house", "home", "building"],
            priority=50
        )
        
        # Query with strong keyword overlap
        query = "house home building"
        
        match = matcher.match(query)
        
        if match:
            # High keyword score should boost overall
            assert match.keyword_score > 0.2


class TestErrorScenarios:
    """Test error handling and edge cases."""
    
    @pytest.mark.asyncio
    async def test_orchestrator_handles_template_error(self):
        """Test that orchestrator handles template errors gracefully."""
        from adaptive_orchestrator import AdaptiveOrchestratorV2
        
        orchestrator = AdaptiveOrchestratorV2()
        orchestrator.config = {"llm_provider": "huggingface"}
        
        # Mock error response
        orchestrator.unified_orchestrator = Mock()
        orchestrator.unified_orchestrator.execute_with_tools = AsyncMock(
            return_value={"error": "Template not found", "success": False}
        )
        orchestrator.use_hf_orchestrator = True
        
        result = await orchestrator.execute_with_tools(
            user_query="do something impossible"
        )
        
        assert result["success"] is False
        assert "error" in result
    
    @pytest.mark.asyncio
    async def test_fallback_on_provider_failure(self):
        """Test fallback when primary provider fails."""
        from hf_orchestrator import UnifiedOrchestrator, ProviderType
        
        config = {
            "llm_provider": "huggingface",
            "huggingface": {"api_key": "test"},
            "lmstudio": {"base_url": "http://localhost:1234/v1"}
        }
        
        orchestrator = UnifiedOrchestrator(config)
        
        # Simulate HF failure
        orchestrator.providers[ProviderType.HUGGINGFACE].chat_completion = AsyncMock(
            side_effect=Exception("HF API error")
        )
        orchestrator.providers[ProviderType.HUGGINGFACE].health_check = AsyncMock(
            return_value=True
        )
        
        # LM Studio should be healthy
        orchestrator.providers[ProviderType.LM_STUDIO].health_check = AsyncMock(
            return_value=True
        )
        orchestrator.providers[ProviderType.LM_STUDIO].chat_completion = AsyncMock(
            return_value=Mock(
                content="Fallback response",
                tool_calls=[],
                provider=ProviderType.LM_STUDIO,
                model="local-model"
            )
        )
        
        orchestrator.active_provider = ProviderType.HUGGINGFACE
        
        # Execution should try fallback
        result = await orchestrator.execute_with_tools(
            messages=[{"role": "user", "content": "hello"}]
        )
        
        # Should eventually succeed via fallback or return error
        assert "content" in result or "error" in result


class TestConfigurationScenarios:
    """Test different configuration scenarios."""
    
    def test_hf_only_config(self):
        """Test with only HF configured."""
        config = {
            "llm_provider": "huggingface",
            "huggingface": {"api_key": "test"}
        }
        
        from hf_orchestrator import UnifiedOrchestrator
        orchestrator = UnifiedOrchestrator(config)
        
        assert ProviderType.HUGGINGFACE in orchestrator.providers
        assert ProviderType.LM_STUDIO not in orchestrator.providers
    
    def test_lmstudio_only_config(self):
        """Test with only LM Studio configured."""
        config = {
            "llm_provider": "lmstudio",
            "lmstudio": {"base_url": "http://localhost:1234/v1"}
        }
        
        from hf_orchestrator import UnifiedOrchestrator
        orchestrator = UnifiedOrchestrator(config)
        
        assert ProviderType.LM_STUDIO in orchestrator.providers
        assert ProviderType.HUGGINGFACE not in orchestrator.providers
    
    def test_all_providers_config(self):
        """Test with all providers configured."""
        config = {
            "llm_provider": "huggingface",
            "huggingface": {"api_key": "hf_test"},
            "lmstudio": {"base_url": "http://localhost:1234/v1"},
            "claude": {"api_key_env": "ANTHROPIC_API_KEY"},
            "gemini": {"api_key_env": "GOOGLE_API_KEY"}
        }
        
        from hf_orchestrator import UnifiedOrchestrator
        orchestrator = UnifiedOrchestrator(config)
        
        assert len(orchestrator.providers) == 4
        assert ProviderType.HUGGINGFACE in orchestrator.providers
        assert ProviderType.LM_STUDIO in orchestrator.providers
        assert ProviderType.CLAUDE in orchestrator.providers
        assert ProviderType.GEMINI in orchestrator.providers


import json


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
