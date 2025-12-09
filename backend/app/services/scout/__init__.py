"""
Scout Service - Startup Discovery Infrastructure

This module provides:
- Tag taxonomy management
- YC Directory scraping
- Startup search with filters
- Fit scoring engine
- Traction scoring
"""

from .tag_taxonomy import TagTaxonomy, seed_tags
from .startup_service import StartupService
from .fit_scorer import FitScorer
from .traction_scorer import TractionScorer

__all__ = [
    'TagTaxonomy',
    'seed_tags',
    'StartupService', 
    'FitScorer',
    'TractionScorer',
]
