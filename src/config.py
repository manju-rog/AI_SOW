"""
Configuration Management for SOW Generation System

Handles all configuration loading, validation, and management including
environment variables, YAML configs, and runtime settings.
"""

import os
import yaml
from pathlib import Path
from typing import Dict, Any, Optional
from dataclasses import dataclass, field
from dotenv import load_dotenv
import logging


# Load environment variables
load_dotenv()


@dataclass
class APIConfig:
    """API configuration settings"""
    anthropic_api_key: str = field(default_factory=lambda: os.getenv('ANTHROPIC_API_KEY', ''))
    openai_api_key: str = field(default_factory=lambda: os.getenv('OPENAI_API_KEY', ''))
    default_model: str = field(default_factory=lambda: os.getenv('DEFAULT_MODEL', 'claude-3-sonnet-20240229'))
    max_tokens: int = field(default_factory=lambda: int(os.getenv('MAX_TOKENS', '4096')))
    temperature: float = field(default_factory=lambda: float(os.getenv('TEMPERATURE', '0.7')))
    timeout: int = field(default_factory=lambda: int(os.getenv('API_TIMEOUT', '120')))
    max_retries: int = field(default_factory=lambda: int(os.getenv('MAX_RETRIES', '3')))

    def __post_init__(self):
        """Validate API configuration"""
        if not self.anthropic_api_key and not self.openai_api_key:
            logging.warning("No API keys configured. Generation features will not work.")


@dataclass
class PathConfig:
    """File path configuration"""
    project_root: Path = field(default_factory=lambda: Path(__file__).parent.parent)
    data_dir: Path = field(init=False)
    real_sows_dir: Path = field(init=False)
    synthetic_sows_dir: Path = field(init=False)
    analysis_dir: Path = field(init=False)
    output_dir: Path = field(init=False)
    config_dir: Path = field(init=False)
    logs_dir: Path = field(init=False)

    def __post_init__(self):
        """Initialize derived paths"""
        self.data_dir = self.project_root / "data"
        self.real_sows_dir = self.data_dir / "real_sows"
        self.synthetic_sows_dir = self.data_dir / "synthetic_sows"
        self.analysis_dir = self.data_dir / "analysis"
        self.output_dir = self.project_root / "output"
        self.config_dir = self.project_root / "config"
        self.logs_dir = self.project_root / "logs"

        # Create directories if they don't exist
        for dir_path in [self.data_dir, self.real_sows_dir, self.synthetic_sows_dir,
                         self.analysis_dir, self.output_dir, self.logs_dir]:
            dir_path.mkdir(parents=True, exist_ok=True)


@dataclass
class GenerationConfig:
    """Generation settings"""
    min_quality_score: float = field(default_factory=lambda: float(os.getenv('MIN_QUALITY_SCORE', '80.0')))
    batch_size: int = field(default_factory=lambda: int(os.getenv('BATCH_SIZE', '100')))
    strategies: list = field(default_factory=lambda: ['recombination', 'llm', 'parameter'])
    strategy_weights: Dict[str, float] = field(default_factory=lambda: {
        'recombination': 0.4,
        'llm': 0.4,
        'parameter': 0.2
    })
    max_retries_per_sow: int = 3
    save_failed_attempts: bool = True
    enable_caching: bool = True


@dataclass
class ValidationConfig:
    """Validation settings"""
    enabled_checks: list = field(default_factory=lambda: [
        'structural_completeness',
        'internal_consistency',
        'realism',
        'language_quality',
        'format_compliance'
    ])
    check_weights: Dict[str, float] = field(default_factory=lambda: {
        'structural_completeness': 0.25,
        'internal_consistency': 0.25,
        'realism': 0.20,
        'language_quality': 0.15,
        'format_compliance': 0.15
    })
    strict_mode: bool = False
    auto_fix_minor_issues: bool = True


@dataclass
class AppConfig:
    """Application settings"""
    debug_mode: bool = field(default_factory=lambda: os.getenv('DEBUG_MODE', 'false').lower() == 'true')
    log_level: str = field(default_factory=lambda: os.getenv('LOG_LEVEL', 'INFO'))
    streamlit_port: int = field(default_factory=lambda: int(os.getenv('STREAMLIT_PORT', '8501')))
    enable_telemetry: bool = False
    cache_ttl_seconds: int = 3600


@dataclass
class Config:
    """Master configuration object"""
    api: APIConfig = field(default_factory=APIConfig)
    paths: PathConfig = field(default_factory=PathConfig)
    generation: GenerationConfig = field(default_factory=GenerationConfig)
    validation: ValidationConfig = field(default_factory=ValidationConfig)
    app: AppConfig = field(default_factory=AppConfig)

    @classmethod
    def load_from_yaml(cls, yaml_path: Optional[str] = None) -> 'Config':
        """Load configuration from YAML file"""
        config = cls()

        if yaml_path is None:
            yaml_path = config.paths.config_dir / "config.yaml"

        if os.path.exists(yaml_path):
            with open(yaml_path, 'r') as f:
                yaml_config = yaml.safe_load(f)

            # Update configuration with YAML values
            if 'generation' in yaml_config:
                for key, value in yaml_config['generation'].items():
                    if hasattr(config.generation, key):
                        setattr(config.generation, key, value)

            if 'validation' in yaml_config:
                for key, value in yaml_config['validation'].items():
                    if hasattr(config.validation, key):
                        setattr(config.validation, key, value)

            if 'app' in yaml_config:
                for key, value in yaml_config['app'].items():
                    if hasattr(config.app, key):
                        setattr(config.app, key, value)

        return config

    def save_to_yaml(self, yaml_path: Optional[str] = None):
        """Save configuration to YAML file"""
        if yaml_path is None:
            yaml_path = self.paths.config_dir / "config.yaml"

        config_dict = {
            'generation': {
                'min_quality_score': self.generation.min_quality_score,
                'batch_size': self.generation.batch_size,
                'strategies': self.generation.strategies,
                'strategy_weights': self.generation.strategy_weights,
                'max_retries_per_sow': self.generation.max_retries_per_sow
            },
            'validation': {
                'enabled_checks': self.validation.enabled_checks,
                'check_weights': self.validation.check_weights,
                'strict_mode': self.validation.strict_mode
            },
            'app': {
                'debug_mode': self.app.debug_mode,
                'log_level': self.app.log_level,
                'streamlit_port': self.app.streamlit_port
            }
        }

        with open(yaml_path, 'w') as f:
            yaml.dump(config_dict, f, default_flow_style=False)

    def validate(self) -> bool:
        """Validate configuration"""
        issues = []

        # Check API keys
        if not self.api.anthropic_api_key and not self.api.openai_api_key:
            issues.append("No API keys configured")

        # Check paths exist
        if not self.paths.project_root.exists():
            issues.append(f"Project root does not exist: {self.paths.project_root}")

        # Check generation settings
        if not 0 <= self.generation.min_quality_score <= 100:
            issues.append("min_quality_score must be between 0 and 100")

        if sum(self.generation.strategy_weights.values()) != 1.0:
            issues.append("strategy_weights must sum to 1.0")

        # Check validation settings
        if sum(self.validation.check_weights.values()) != 1.0:
            issues.append("validation check_weights must sum to 1.0")

        if issues:
            for issue in issues:
                logging.warning(f"Configuration issue: {issue}")
            return False

        return True


# ============================================================================
# SINGLETON INSTANCE
# ============================================================================

_config_instance: Optional[Config] = None


def get_config() -> Config:
    """Get singleton configuration instance"""
    global _config_instance
    if _config_instance is None:
        _config_instance = Config.load_from_yaml()
        _config_instance.validate()
    return _config_instance


def reload_config(yaml_path: Optional[str] = None) -> Config:
    """Reload configuration from file"""
    global _config_instance
    _config_instance = Config.load_from_yaml(yaml_path)
    _config_instance.validate()
    return _config_instance


# ============================================================================
# LOGGING CONFIGURATION
# ============================================================================

def setup_logging(config: Optional[Config] = None):
    """Set up logging configuration"""
    if config is None:
        config = get_config()

    log_level = getattr(logging, config.app.log_level.upper(), logging.INFO)

    # Create logs directory
    config.paths.logs_dir.mkdir(exist_ok=True)

    # Configure logging
    logging.basicConfig(
        level=log_level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(config.paths.logs_dir / 'sow_generator.log'),
            logging.StreamHandler()
        ]
    )

    # Set third-party library log levels
    logging.getLogger('anthropic').setLevel(logging.WARNING)
    logging.getLogger('openai').setLevel(logging.WARNING)
    logging.getLogger('httpx').setLevel(logging.WARNING)


# ============================================================================
# CONFIGURATION HELPERS
# ============================================================================

def get_api_key(provider: str = 'anthropic') -> str:
    """Get API key for specified provider"""
    config = get_config()
    if provider.lower() == 'anthropic':
        return config.api.anthropic_api_key
    elif provider.lower() == 'openai':
        return config.api.openai_api_key
    else:
        raise ValueError(f"Unknown API provider: {provider}")


def get_model_config() -> Dict[str, Any]:
    """Get model configuration as dictionary"""
    config = get_config()
    return {
        'model': config.api.default_model,
        'max_tokens': config.api.max_tokens,
        'temperature': config.api.temperature
    }


def get_paths() -> PathConfig:
    """Get path configuration"""
    return get_config().paths


def get_generation_settings() -> GenerationConfig:
    """Get generation settings"""
    return get_config().generation


def get_validation_settings() -> ValidationConfig:
    """Get validation settings"""
    return get_config().validation


# ============================================================================
# ENVIRONMENT SETUP
# ============================================================================

def create_default_config_files():
    """Create default configuration files"""
    config = get_config()

    # Create .env.example
    env_example = """# API Keys
ANTHROPIC_API_KEY=your_anthropic_key_here
OPENAI_API_KEY=your_openai_key_here

# Model Settings
DEFAULT_MODEL=claude-3-sonnet-20240229
MAX_TOKENS=4096
TEMPERATURE=0.7
API_TIMEOUT=120
MAX_RETRIES=3

# Generation Settings
MIN_QUALITY_SCORE=80
BATCH_SIZE=100

# Application Settings
STREAMLIT_PORT=8501
DEBUG_MODE=false
LOG_LEVEL=INFO
"""

    env_example_path = config.paths.project_root / ".env.example"
    if not env_example_path.exists():
        with open(env_example_path, 'w') as f:
            f.write(env_example)

    # Create default config.yaml
    config.save_to_yaml()

    # Create .gitignore
    gitignore_content = """# Python
__pycache__/
*.py[cod]
*$py.class
*.so
.Python
env/
venv/
ENV/
.venv

# Environment
.env
.env.local

# IDE
.vscode/
.idea/
*.swp
*.swo

# Data
data/real_sows/*.pdf
data/synthetic_sows/
*.jsonl

# Logs
logs/
*.log

# Output
output/
*.docx
*.pdf

# Testing
.pytest_cache/
.coverage
htmlcov/

# OS
.DS_Store
Thumbs.db
"""

    gitignore_path = config.paths.project_root / ".gitignore"
    if not gitignore_path.exists():
        with open(gitignore_path, 'w') as f:
            f.write(gitignore_content)


if __name__ == "__main__":
    # Test configuration
    print("Testing configuration system...")

    config = get_config()
    print(f"\n✓ Configuration loaded successfully")
    print(f"  Project root: {config.paths.project_root}")
    print(f"  Default model: {config.api.default_model}")
    print(f"  Quality threshold: {config.generation.min_quality_score}")
    print(f"  Batch size: {config.generation.batch_size}")

    # Validate
    if config.validate():
        print(f"\n✓ Configuration is valid")
    else:
        print(f"\n✗ Configuration has issues (see warnings above)")

    # Create default files
    create_default_config_files()
    print(f"\n✓ Default configuration files created")
