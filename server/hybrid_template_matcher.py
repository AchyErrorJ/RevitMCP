"""
Hybrid Template Matcher
=======================
Combines semantic vector similarity with keyword-based scoring for robust template matching.

Approach:
1. Semantic similarity (60%): Embedding-based cosine similarity
2. Keyword matching (25%): Trigger word coverage and anti-trigger penalties
3. Parameter extraction (15%): Completeness of extracted parameters

Example:
    "design me an office" → office_create (0.87 similarity + keyword boost)
    "make a 40x30 house" → house_create (0.91 similarity + param boost)
"""

import os
import re
import json
import logging
from typing import List, Dict, Optional, Tuple, Any
from dataclasses import dataclass, field
from pathlib import Path
import numpy as np

logger = logging.getLogger(__name__)


@dataclass
class HybridTemplateMatch:
    """Result of hybrid template matching."""
    template_id: str
    name: str
    description: str
    category: str
    confidence: str  # 'high', 'medium', 'low'
    score: float  # Combined score (0-1)
    semantic_score: float  # Vector similarity (0-1)
    keyword_score: float  # Keyword matching (0-1)
    param_score: float  # Parameter extraction (0-1)
    matched_triggers: List[str] = field(default_factory=list)
    matched_anti_triggers: List[str] = field(default_factory=list)
    inferred_params: Dict[str, Any] = field(default_factory=dict)
    alternatives: List['HybridTemplateMatch'] = field(default_factory=list)
    
    def to_dict(self) -> Dict:
        """Convert to dictionary for API responses."""
        return {
            "template_id": self.template_id,
            "name": self.name,
            "description": self.description,
            "category": self.category,
            "confidence": self.confidence,
            "score": round(self.score, 3),
            "semantic_score": round(self.semantic_score, 3),
            "keyword_score": round(self.keyword_score, 3),
            "param_score": round(self.param_score, 3),
            "matched_triggers": self.matched_triggers,
            "inferred_params": self.inferred_params,
            "alternatives": [alt.to_dict() for alt in self.alternatives[:3]]
        }


@dataclass
class TemplateDefinition:
    """Enhanced template definition with semantic and keyword matching."""
    id: str
    name: str
    description: str
    category: str
    triggers: List[str]
    anti_triggers: List[str]
    param_extractors: Dict[str, str]
    priority: int = 50
    example_queries: List[str] = field(default_factory=list)
    plan_builder: Any = None
    embedding: Optional[np.ndarray] = None
    
    def get_embedding_text(self) -> str:
        """Get text for embedding generation."""
        parts = [self.name, self.description]
        if self.triggers:
            parts.append(f"Keywords: {', '.join(self.triggers[:10])}")
        if self.example_queries:
            parts.append(f"Examples: {', '.join(self.example_queries[:5])}")
        return " ".join(parts)
    
    def extract_params(self, query: str) -> Dict[str, Any]:
        """Extract parameters from user query."""
        params = {}
        query_lower = query.lower()
        
        for param_name, pattern in self.param_extractors.items():
            match = re.search(pattern, query_lower)
            if match:
                value = match.group(1)
                # Try to convert to appropriate type
                try:
                    if '.' in value:
                        params[param_name] = float(value)
                    else:
                        params[param_name] = int(value)
                except ValueError:
                    params[param_name] = value
        
        return params
    
    def calculate_keyword_score(self, query: str) -> Tuple[float, List[str], List[str]]:
        """
        Calculate keyword matching score.
        Returns: (score, matched_triggers, matched_anti_triggers)
        """
        query_lower = query.lower()
        
        # Match triggers
        matched_triggers = [t for t in self.triggers if t.lower() in query_lower]
        trigger_coverage = len(matched_triggers) / max(len(self.triggers), 1)
        
        # Anti-trigger penalty
        matched_anti = [t for t in self.anti_triggers if t.lower() in query_lower]
        anti_penalty = len(matched_anti) * 0.15  # 15% penalty per anti-trigger
        
        # Base keyword score (0-0.4 range)
        keyword_score = (trigger_coverage * 0.4) - anti_penalty
        
        return max(0, keyword_score), matched_triggers, matched_anti


class HybridTemplateMatcher:
    """
    Hybrid template matcher combining semantic similarity and keyword matching.
    """
    
    # Score weights
    SEMANTIC_WEIGHT = 0.60
    KEYWORD_WEIGHT = 0.25
    PARAM_WEIGHT = 0.15
    
    def __init__(
        self,
        embedding_model: str = "all-MiniLM-L6-v2",
        semantic_threshold: float = 0.35,
        use_local_embeddings: bool = True
    ):
        """
        Initialize hybrid matcher.
        
        Args:
            embedding_model: Model name for local embeddings
            semantic_threshold: Minimum semantic similarity to consider
            use_local_embeddings: If False, will use API for embeddings (future)
        """
        self.embedding_model_name = embedding_model
        self.semantic_threshold = semantic_threshold
        self.use_local_embeddings = use_local_embeddings
        self.embedding_model = None
        self.templates: Dict[str, TemplateDefinition] = {}
        
        # Try to load model on init
        self._load_embedding_model()
    
    def _load_embedding_model(self) -> bool:
        """Lazy-load the embedding model."""
        if self.embedding_model is not None:
            return True
        
        if not self.use_local_embeddings:
            return False
        
        try:
            from sentence_transformers import SentenceTransformer
            self.embedding_model = SentenceTransformer(self.embedding_model_name)
            logger.info(f"Loaded embedding model: {self.embedding_model_name}")
            return True
        except ImportError:
            logger.warning("sentence_transformers not installed. Using keyword-only matching.")
            return False
        except Exception as e:
            logger.error(f"Failed to load embedding model: {e}")
            return False
    
    def register_template(
        self,
        template_id: str,
        name: str,
        description: str,
        category: str = "general",
        triggers: List[str] = None,
        anti_triggers: List[str] = None,
        param_extractors: Dict[str, str] = None,
        priority: int = 50,
        example_queries: List[str] = None,
        plan_builder: Any = None,
        precompute_embedding: bool = True
    ):
        """
        Register a template with optional embedding precomputation.
        """
        template = TemplateDefinition(
            id=template_id,
            name=name,
            description=description,
            category=category,
            triggers=triggers or [],
            anti_triggers=anti_triggers or [],
            param_extractors=param_extractors or {},
            priority=priority,
            example_queries=example_queries or [],
            plan_builder=plan_builder
        )
        
        # Precompute embedding if model available
        if precompute_embedding and self.embedding_model:
            try:
                text = template.get_embedding_text()
                template.embedding = self.embedding_model.encode(
                    text, 
                    normalize_embeddings=True
                )
                logger.debug(f"Precomputed embedding for {template_id}")
            except Exception as e:
                logger.warning(f"Failed to compute embedding for {template_id}: {e}")
        
        self.templates[template_id] = template
        logger.debug(f"Registered template: {template_id}")
    
    def _get_semantic_score(
        self, 
        query: str, 
        template: TemplateDefinition
    ) -> float:
        """
        Calculate semantic similarity score.
        Returns 0-1 score or 0 if embeddings unavailable.
        """
        if not self.embedding_model:
            return 0.0
        
        if template.embedding is None:
            # Compute on-the-fly
            try:
                text = template.get_embedding_text()
                template.embedding = self.embedding_model.encode(
                    text,
                    normalize_embeddings=True
                )
            except Exception as e:
                logger.warning(f"Failed to compute embedding for {template.id}: {e}")
                return 0.0
        
        try:
            # Encode query
            query_embedding = self.embedding_model.encode(
                query,
                normalize_embeddings=True
            )
            
            # Cosine similarity (dot product since normalized)
            similarity = float(np.dot(query_embedding, template.embedding))
            
            return max(0, similarity)  # Clip negative similarities
        except Exception as e:
            logger.warning(f"Semantic matching failed: {e}")
            return 0.0
    
    def match(
        self,
        query: str,
        category_filter: str = None,
        min_score: float = None
    ) -> Optional[HybridTemplateMatch]:
        """
        Find best matching template using hybrid scoring.
        
        Args:
            query: User's natural language query
            category_filter: Optional category to restrict matches
            min_score: Minimum combined score threshold
        
        Returns:
            Best match or None if below threshold
        """
        if not self.templates:
            return None
        
        # Use config threshold if not specified
        if min_score is None:
            try:
                from config import load_config
                config = load_config()
                min_score = config.get("vector_matching", {}).get("threshold", 0.4)
            except:
                min_score = 0.4
        
        matches = []
        
        for template_id, template in self.templates.items():
            # Category filter
            if category_filter and template.category != category_filter:
                continue
            
            # 1. Semantic score (0-1)
            semantic_score = self._get_semantic_score(query, template)
            
            # Skip if semantic score too low (optimization)
            if semantic_score < self.semantic_threshold * 0.5:
                continue
            
            # 2. Keyword score (0-0.4 max)
            keyword_score, matched_triggers, matched_anti = template.calculate_keyword_score(query)
            
            # 3. Parameter extraction score (0-1)
            inferred_params = template.extract_params(query)
            if template.param_extractors:
                param_score = len(inferred_params) / len(template.param_extractors)
            else:
                param_score = 1.0  # Full score if no params needed
            
            # 4. Priority boost (small adjustment)
            priority_boost = template.priority / 1000.0  # Max 0.1 boost
            
            # Combined weighted score
            combined_score = (
                (semantic_score * self.SEMANTIC_WEIGHT) +
                (keyword_score * self.KEYWORD_WEIGHT) +
                (param_score * self.PARAM_WEIGHT) +
                priority_boost
            )
            
            # Determine confidence
            if combined_score >= 0.8:
                confidence = "high"
            elif combined_score >= 0.5:
                confidence = "medium"
            else:
                confidence = "low"
            
            match = HybridTemplateMatch(
                template_id=template_id,
                name=template.name,
                description=template.description,
                category=template.category,
                confidence=confidence,
                score=combined_score,
                semantic_score=semantic_score,
                keyword_score=keyword_score,
                param_score=param_score,
                matched_triggers=matched_triggers,
                matched_anti_triggers=matched_anti,
                inferred_params=inferred_params
            )
            matches.append(match)
        
        if not matches:
            return None
        
        # Sort by combined score
        matches.sort(key=lambda x: x.score, reverse=True)
        
        # Get best match
        best = matches[0]
        
        # Add alternatives (next 3 matches)
        if len(matches) > 1:
            best.alternatives = matches[1:4]
        
        # Return None if below threshold
        if best.score < min_score:
            return None
        
        return best
    
    def match_top_k(
        self,
        query: str,
        k: int = 5,
        category_filter: str = None,
        min_score: float = None
    ) -> List[HybridTemplateMatch]:
        """
        Return top-k matches for a query.
        """
        if not self.templates:
            return []
        
        if min_score is None:
            min_score = 0.3  # Lower threshold for top-k
        
        matches = []
        
        for template_id, template in self.templates.items():
            if category_filter and template.category != category_filter:
                continue
            
            semantic_score = self._get_semantic_score(query, template)
            keyword_score, matched_triggers, matched_anti = template.calculate_keyword_score(query)
            inferred_params = template.extract_params(query)
            
            if template.param_extractors:
                param_score = len(inferred_params) / len(template.param_extractors)
            else:
                param_score = 1.0
            
            priority_boost = template.priority / 1000.0
            
            combined_score = (
                (semantic_score * self.SEMANTIC_WEIGHT) +
                (keyword_score * self.KEYWORD_WEIGHT) +
                (param_score * self.PARAM_WEIGHT) +
                priority_boost
            )
            
            if combined_score < min_score:
                continue
            
            confidence = "high" if combined_score >= 0.8 else ("medium" if combined_score >= 0.5 else "low")
            
            matches.append(HybridTemplateMatch(
                template_id=template_id,
                name=template.name,
                description=template.description,
                category=template.category,
                confidence=confidence,
                score=combined_score,
                semantic_score=semantic_score,
                keyword_score=keyword_score,
                param_score=param_score,
                matched_triggers=matched_triggers,
                inferred_params=inferred_params
            ))
        
        matches.sort(key=lambda x: x.score, reverse=True)
        return matches[:k]
    
    def get_stats(self) -> Dict:
        """Get matcher statistics."""
        return {
            "total_templates": len(self.templates),
            "embedding_model": self.embedding_model_name if self.embedding_model else None,
            "semantic_threshold": self.semantic_threshold,
            "categories": list(set(t.category for t in self.templates.values())),
            "templates_with_embeddings": sum(
                1 for t in self.templates.values() if t.embedding is not None
            )
        }


# Global instance (lazy-loaded)
_hybrid_matcher: Optional[HybridTemplateMatcher] = None


def get_hybrid_matcher() -> HybridTemplateMatcher:
    """Get or create the global hybrid matcher instance."""
    global _hybrid_matcher
    if _hybrid_matcher is None:
        _hybrid_matcher = HybridTemplateMatcher()
    return _hybrid_matcher


def register_template(*args, **kwargs):
    """Convenience function to register a template."""
    matcher = get_hybrid_matcher()
    matcher.register_template(*args, **kwargs)


def match_template(query: str, **kwargs) -> Optional[HybridTemplateMatch]:
    """Convenience function to match a query."""
    matcher = get_hybrid_matcher()
    return matcher.match(query, **kwargs)
