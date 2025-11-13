"""
AI-Powered SOW Generation System

Enterprise-level Statement of Work generation using AI, pattern analysis,
and synthetic data generation.

Modules:
- analyzer: PDF analysis and pattern extraction (Phase 1)
- generator: Synthetic SOW generation (Phase 2)
- validator: Quality validation system
- trainer: Training data preparation (Phase 3)
- app: Streamlit web application (Phase 4)
- models: Data models and schemas
- config: Configuration management
- utils: Utility functions
"""

__version__ = "1.0.0"
__author__ = "AI SOW Team"
__license__ = "MIT"

# Import main classes for convenient access
from src.analyzer import SOWAnalyzer
from src.generator import SyntheticSOWGenerator
from src.validator import SOWValidator
from src.trainer import SOWTrainingDataPreparator
from src.config import get_config
from src.models import SOWDocument

__all__ = [
    'SOWAnalyzer',
    'SyntheticSOWGenerator',
    'SOWValidator',
    'SOWTrainingDataPreparator',
    'get_config',
    'SOWDocument',
]
