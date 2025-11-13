#!/usr/bin/env python3
"""
Setup Verification Script

Verifies that all dependencies are installed and the system is properly
configured for SOW generation.
"""

import sys
import os
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

def check_python_version():
    """Check Python version"""
    print("Checking Python version...", end=" ")
    version = sys.version_info
    if version.major >= 3 and version.minor >= 9:
        print(f"✓ Python {version.major}.{version.minor}.{version.micro}")
        return True
    else:
        print(f"✗ Python {version.major}.{version.minor}.{version.micro} (requires 3.9+)")
        return False


def check_dependencies():
    """Check required dependencies"""
    required_packages = [
        'pydantic',
        'anthropic',
        'streamlit',
        'pdfplumber',
        'PyPDF2',
        'faker',
        'pandas',
        'python-docx',
        'python-dotenv',
        'pyyaml',
        'loguru'
    ]

    print("\nChecking dependencies...")
    all_installed = True

    for package in required_packages:
        try:
            if package == 'python-docx':
                __import__('docx')
            elif package == 'python-dotenv':
                __import__('dotenv')
            else:
                __import__(package)
            print(f"  ✓ {package}")
        except ImportError:
            print(f"  ✗ {package} (not installed)")
            all_installed = False

    return all_installed


def check_directories():
    """Check required directories exist"""
    print("\nChecking directory structure...")

    from src.config import get_config
    config = get_config()

    directories = [
        config.paths.data_dir,
        config.paths.real_sows_dir,
        config.paths.synthetic_sows_dir,
        config.paths.analysis_dir,
        config.paths.output_dir,
        config.paths.logs_dir
    ]

    all_exist = True
    for directory in directories:
        if directory.exists():
            print(f"  ✓ {directory}")
        else:
            print(f"  ✗ {directory} (creating...)")
            directory.mkdir(parents=True, exist_ok=True)
            print(f"    ✓ Created {directory}")

    return True


def check_environment():
    """Check environment configuration"""
    print("\nChecking environment configuration...")

    env_file = Path('.env')
    if env_file.exists():
        print(f"  ✓ .env file exists")

        from dotenv import load_dotenv
        load_dotenv()

        # Check API keys
        anthropic_key = os.getenv('ANTHROPIC_API_KEY')
        if anthropic_key and anthropic_key != 'your_anthropic_key_here':
            print(f"  ✓ Anthropic API key configured")
        else:
            print(f"  ⚠ Anthropic API key not configured (LLM generation will be limited)")

    else:
        print(f"  ⚠ .env file not found (will use .env.example)")
        print(f"    Copy .env.example to .env and add your API keys")


def check_models():
    """Check if core models can be imported"""
    print("\nChecking core modules...")

    modules = [
        'src.models',
        'src.config',
        'src.utils',
        'src.analyzer',
        'src.generator',
        'src.validator',
        'src.trainer',
        'src.app'
    ]

    all_imported = True
    for module in modules:
        try:
            __import__(module)
            print(f"  ✓ {module}")
        except Exception as e:
            print(f"  ✗ {module}: {e}")
            all_imported = False

    return all_imported


def test_basic_functionality():
    """Test basic functionality"""
    print("\nTesting basic functionality...")

    try:
        # Test model creation
        from src.models import create_sample_sow
        sow = create_sample_sow()
        print(f"  ✓ Sample SOW creation")

        # Test validator
        from src.validator import SOWValidator
        validator = SOWValidator()
        report = validator.validate(sow)
        print(f"  ✓ SOW validation (score: {report.overall_score:.1f}/100)")

        return True

    except Exception as e:
        print(f"  ✗ Basic functionality test failed: {e}")
        return False


def main():
    """Main verification"""
    print("=" * 70)
    print("SOW GENERATOR - SETUP VERIFICATION")
    print("=" * 70)

    results = {
        'Python Version': check_python_version(),
        'Dependencies': check_dependencies(),
        'Directories': check_directories(),
        'Environment': check_environment(),
        'Core Modules': check_models(),
        'Basic Functionality': test_basic_functionality()
    }

    print("\n" + "=" * 70)
    print("VERIFICATION SUMMARY")
    print("=" * 70)

    for check, passed in results.items():
        if passed or passed is None:  # None means warning only
            print(f"✓ {check}")
        else:
            print(f"✗ {check}")

    all_critical_passed = all(
        v for k, v in results.items()
        if k != 'Environment'  # Environment check can have warnings
    )

    if all_critical_passed:
        print("\n✓ Setup verification PASSED")
        print("\nYou can now:")
        print("  1. Place SOW PDFs in data/real_sows/")
        print("  2. Run: python -m src.analyzer")
        print("  3. Run: python -m src.generator --num-sows 10")
        print("  4. Run: streamlit run src/app.py")
        print("\nOr read README.md for detailed instructions.")
        return 0
    else:
        print("\n✗ Setup verification FAILED")
        print("\nPlease fix the issues above and run this script again.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
