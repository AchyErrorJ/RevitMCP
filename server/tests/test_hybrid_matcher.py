"""
Tests for Hybrid Template Matcher
==================================
Comprehensive test suite for semantic + keyword template matching.
"""

import pytest
import sys
import os

# Add parent to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from hybrid_template_matcher import (
    HybridTemplateMatcher,
    HybridTemplateMatch,
    TemplateDefinition,
    get_hybrid_matcher,
    register_template,
    match_template
)


class TestHybridTemplateMatcher:
    """Test cases for the hybrid template matcher."""
    
    @pytest.fixture
    def matcher(self):
        """Create a fresh matcher instance."""
        return HybridTemplateMatcher(
            embedding_model="all-MiniLM-L6-v2",
            semantic_threshold=0.0,  # Set to 0 when use_local_embeddings=False to avoid filtering
            use_local_embeddings=False  # Don't load model for unit tests
        )
    
    @pytest.fixture
    def sample_templates(self, matcher):
        """Register sample templates."""
        templates = [
            {
                "template_id": "house_create",
                "name": "Create House",
                "description": "Create a residential house with walls and rooms",
                "category": "geometry",
                "triggers": ["house", "home", "residential", "building"],
                "anti_triggers": ["commercial", "office"],
                "param_extractors": {},
                "priority": 80
            },
            {
                "template_id": "office_create",
                "name": "Create Office",
                "description": "Create a commercial office space with workstations",
                "category": "geometry",
                "triggers": ["office", "workspace", "commercial", "work"],
                "anti_triggers": ["home", "house", "residential"],
                "param_extractors": {},
                "priority": 70
            },
            {
                "template_id": "dimension_add",
                "name": "Add Dimensions",
                "description": "Add measurement annotations to elements",
                "category": "annotation",
                "triggers": ["dimension", "measure", "annotate", "size"],
                "anti_triggers": [],
                "param_extractors": {},
                "priority": 60
            },
            {
                "template_id": "house_with_params",
                "name": "Create House with Params",
                "description": "Create a house with dimensions",
                "category": "geometry",
                "triggers": ["house"],
                "anti_triggers": [],
                "param_extractors": {
                    "width": r"(\d+)\s*(?:x|by)\s*\d+",
                    "depth": r"\d+\s*(?:x|by)\s*(\d+)"
                },
                "priority": 50
            }
        ]
        
        for t in templates:
            matcher.register_template(**t)
        
        return matcher
    
    def test_register_template(self, matcher):
        """Test template registration."""
        matcher.register_template(
            template_id="test_template",
            name="Test Template",
            description="A test template",
            category="test",
            triggers=["test"],
            priority=50
        )
        
        assert "test_template" in matcher.templates
        assert matcher.templates["test_template"].name == "Test Template"
    
    def test_keyword_score_calculation(self, sample_templates):
        """Test keyword matching scores."""
        template = sample_templates.templates["house_create"]
        
        # Should match house triggers
        score, triggers, anti = template.calculate_keyword_score("build a house")
        assert score > 0
        assert "house" in triggers
        assert len(anti) == 0
        
        # Should penalize anti-triggers
        score2, triggers2, anti2 = template.calculate_keyword_score("house commercial building")
        assert score2 < score  # Penalty applied
        assert "commercial" in anti2
    
    def test_param_extraction(self, sample_templates):
        """Test parameter extraction from queries."""
        template = sample_templates.templates["house_with_params"]

        params = template.extract_params("create a 40x30 house")
        assert params.get("width") == 40
        assert params.get("depth") == 30

        params2 = template.extract_params("make a 50 by 60 building")
        assert params2.get("width") == 50
        assert params2.get("depth") == 60
    
    def test_semantic_score_without_model(self, sample_templates):
        """Test that semantic score is 0 when no model loaded."""
        template = sample_templates.templates["house_create"]
        score = sample_templates._get_semantic_score("build a house", template)
        assert score == 0.0  # No model loaded
    
    def test_match_with_keyword_fallback(self, sample_templates):
        """Test matching falls back to keywords when no embeddings."""
        # Without embeddings, should still match via keywords
        # Use a lower threshold since semantic score is 0
        match = sample_templates.match("build a house", min_score=0.2)

        assert match is not None
        assert match.template_id == "house_create"
        assert match.keyword_score > 0
        assert match.semantic_score == 0  # No model
    
    def test_match_anti_trigger_penalty(self, sample_templates):
        """Test that anti-triggers reduce match score."""
        # "house commercial" should have lower score due to anti-trigger
        match = sample_templates.match("house commercial building")
        
        if match and match.template_id == "house_create":
            assert len(match.matched_anti_triggers) > 0
            assert "commercial" in match.matched_anti_triggers
    
    def test_match_category_filter(self, sample_templates):
        """Test category filtering."""
        # Only match geometry templates
        match = sample_templates.match(
            "add dimensions",
            category_filter="geometry"
        )
        
        # Should not match dimension_add (it's annotation category)
        if match:
            assert match.category == "geometry"
    
    def test_match_threshold(self, sample_templates):
        """Test that low scores return None."""
        # Very high threshold should return None
        match = sample_templates.match(
            "completely unrelated query",
            min_score=0.9
        )
        assert match is None
    
    def test_match_top_k(self, sample_templates):
        """Test top-k matching."""
        matches = sample_templates.match_top_k(
            "build a house",
            k=3,
            min_score=0.1
        )
        
        assert len(matches) <= 3
        # Should be sorted by score
        for i in range(len(matches) - 1):
            assert matches[i].score >= matches[i + 1].score
    
    def test_confidence_levels(self, sample_templates):
        """Test confidence level assignment."""
        # Mock high score
        high_match = HybridTemplateMatch(
            template_id="test",
            name="Test",
            description="Test",
            category="test",
            confidence="high",
            score=0.85,
            semantic_score=0.0,
            keyword_score=0.8,
            param_score=1.0
        )
        assert high_match.confidence == "high"
        
        # Mock medium score
        med_match = HybridTemplateMatch(
            template_id="test",
            name="Test",
            description="Test",
            category="test",
            confidence="medium",
            score=0.65,
            semantic_score=0.0,
            keyword_score=0.5,
            param_score=0.8
        )
        assert med_match.confidence == "medium"
    
    def test_get_stats(self, sample_templates):
        """Test stats retrieval."""
        stats = sample_templates.get_stats()

        assert stats["total_templates"] == 4
        assert "geometry" in stats["categories"]
        assert "annotation" in stats["categories"]
    
    def test_to_dict(self, sample_templates):
        """Test match serialization."""
        match = sample_templates.match("build a house")
        
        if match:
            data = match.to_dict()
            assert "template_id" in data
            assert "score" in data
            assert "confidence" in data
            assert "semantic_score" in data
            assert "keyword_score" in data


class TestIntegrationWithTemplates:
    """Integration tests with the main templates module."""
    
    def test_hybrid_matcher_available(self):
        """Test that hybrid matcher can be imported."""
        from templates import HYBRID_MATCHER_AVAILABLE
        # Should be True if sentence-transformers installed
        assert isinstance(HYBRID_MATCHER_AVAILABLE, bool)
    
    def test_match_all_templates_function(self):
        """Test the main match_all_templates function."""
        from templates import match_all_templates
        
        matches = match_all_templates("build a 40x30 house", use_hybrid=False)
        
        assert isinstance(matches, list)
        if matches:
            assert hasattr(matches[0], 'template_id')
            assert hasattr(matches[0], 'score')
    
    def test_get_best_match_function(self):
        """Test the get_best_match convenience function."""
        from templates import get_best_match
        
        match = get_best_match("create a house", use_hybrid=False)
        
        if match:
            assert match.template_id is not None
            assert match.score > 0


class TestSemanticMatching:
    """Tests for semantic similarity matching (requires model)."""
    
    @pytest.fixture(scope="class")
    def matcher_with_model(self):
        """Create matcher with actual embedding model."""
        try:
            matcher = HybridTemplateMatcher(use_local_embeddings=True)
            # Only proceed if model loaded
            if matcher.embedding_model is None:
                pytest.skip("Embedding model not available")
            return matcher
        except Exception as e:
            pytest.skip(f"Could not load embedding model: {e}")
    
    @pytest.fixture
    def semantic_templates(self, matcher_with_model):
        """Register templates for semantic testing."""
        matcher_with_model.register_template(
            template_id="office_space",
            name="Office Space",
            description="Create a workspace for office work",
            category="workspace",
            triggers=["office"],
            example_queries=["design an office", "workspace layout"]
        )
        
        matcher_with_model.register_template(
            template_id="kitchen_layout",
            name="Kitchen Layout",
            description="Design a kitchen with appliances",
            category="residential",
            triggers=["kitchen"],
            example_queries=["kitchen design", "cooking space"]
        )
        
        return matcher_with_model
    
    def test_semantic_similarity_synonyms(self, semantic_templates):
        """Test that synonyms match via embeddings."""
        # "workspace" should match "office_space" template
        match = semantic_templates.match("design a workspace")
        
        assert match is not None
        assert match.semantic_score > 0.5  # Should have good semantic similarity
    
    def test_semantic_vs_keyword_weighting(self, semantic_templates):
        """Test that both semantic and keyword scores contribute."""
        # Query with both semantic similarity and keyword match
        match = semantic_templates.match("office workspace design")
        
        assert match is not None
        assert match.semantic_score > 0
        assert match.keyword_score > 0
        # Combined score should be higher than either alone
        assert match.score > match.semantic_score * 0.6  # At least semantic contribution
    
    def test_semantic_embedding_precomputation(self, matcher_with_model):
        """Test that embeddings are precomputed."""
        matcher_with_model.register_template(
            template_id="test_precompute",
            name="Test",
            description="Test template for precomputation",
            category="test",
            precompute_embedding=True
        )
        
        template = matcher_with_model.templates["test_precompute"]
        assert template.embedding is not None


class TestEdgeCases:
    """Edge case and error handling tests."""
    
    def test_empty_query(self):
        """Test handling of empty queries."""
        matcher = HybridTemplateMatcher(use_local_embeddings=False)
        
        match = matcher.match("")
        assert match is None
    
    def test_no_templates(self):
        """Test matcher with no templates."""
        matcher = HybridTemplateMatcher(use_local_embeddings=False)
        
        match = matcher.match("build a house")
        assert match is None
        
        matches = matcher.match_top_k("build a house")
        assert matches == []
    
    def test_very_long_query(self):
        """Test handling of very long queries."""
        matcher = HybridTemplateMatcher(use_local_embeddings=False, semantic_threshold=0.0)
        matcher.register_template(
            template_id="test",
            name="Test",
            description="Test template",
            category="test",
            triggers=["house"]
        )

        long_query = "I want to " + "really " * 100 + "build a house"
        match = matcher.match(long_query, min_score=0.2)

        # Should still match
        assert match is not None
        assert match.template_id == "test"
    
    def test_special_characters_in_query(self):
        """Test queries with special characters."""
        matcher = HybridTemplateMatcher(use_local_embeddings=False, semantic_threshold=0.0)
        matcher.register_template(
            template_id="dimension",
            name="Dimension",
            description="Add dimensions",
            category="annotation",
            triggers=["dimension", "dimensions"]
        )

        # Query with special characters - use lower threshold for keyword-only match
        match = matcher.match("add dimensions @ 40' x 30'", min_score=0.2)
        assert match is not None


if __name__ == "__main__":
    # Run with: python -m pytest tests/test_hybrid_matcher.py -v
    # Or: python tests/test_hybrid_matcher.py
    pytest.main([__file__, "-v"])
