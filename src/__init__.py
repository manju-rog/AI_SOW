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

# Lazy imports to avoid dependency issues
def _get_analyzer():
    from src.analyzer import SOWAnalyzer
    return SOWAnalyzer

def _get_generator():
    from src.generator import SyntheticSOWGenerator
    return SyntheticSOWGenerator

def _get_validator():
    from src.validator import SOWValidator
    return SOWValidator

def _get_trainer():
    from src.trainer import SOWTrainingDataPreparator
    return SOWTrainingDataPreparator

# Always available imports
from src.config import get_config
from src.models import SOWDocument

__all__ = [
    'get_config',
    'SOWDocument',
]
