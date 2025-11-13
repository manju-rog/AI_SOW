#!/usr/bin/env python3
"""
Comprehensive Test Suite for SOW Generation System

Tests all core modules for functionality, performance, and correctness.
"""

import sys
import os
from pathlib import Path
from decimal import Decimal
from datetime import date, timedelta

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

# Test results
test_results = {
    'passed': 0,
    'failed': 0,
    'errors': []
}


def test_wrapper(test_name):
    """Decorator for test functions"""
    def decorator(func):
        def wrapper():
            try:
                print(f"\n{'='*70}")
                print(f"TEST: {test_name}")
                print('='*70)
                func()
                print(f"✓ {test_name} PASSED")
                test_results['passed'] += 1
                return True
            except AssertionError as e:
                print(f"✗ {test_name} FAILED: {e}")
                test_results['failed'] += 1
                test_results['errors'].append(f"{test_name}: {e}")
                return False
            except Exception as e:
                print(f"✗ {test_name} ERROR: {e}")
                test_results['failed'] += 1
                test_results['errors'].append(f"{test_name}: {e}")
                return False
        return wrapper
    return decorator


# ============================================================================
# MODELS TESTS
# ============================================================================

@test_wrapper("Models - Sample SOW Creation")
def test_models_sample_sow():
    """Test sample SOW creation"""
    from src.models import create_sample_sow

    sow = create_sample_sow()

    assert sow.metadata.sow_id == "SOW-2025-001"
    assert sow.client_info.name == "Acme Corporation Ltd"
    assert len(sow.project_scope.services) == 2
    assert len(sow.project_scope.deliverables) == 2
    assert len(sow.project_scope.milestones) == 3
    assert sow.financial_terms.total_budget == Decimal("250000.00")

    # Check milestone payments sum to 100%
    total_payment = sum(m.payment_percentage for m in sow.project_scope.milestones)
    assert abs(total_payment - 100.0) < 0.01, f"Milestone payments sum to {total_payment}, not 100%"

    print(f"  ✓ SOW ID: {sow.metadata.sow_id}")
    print(f"  ✓ Client: {sow.client_info.name}")
    print(f"  ✓ Services: {len(sow.project_scope.services)}")
    print(f"  ✓ Budget: £{sow.financial_terms.total_budget:,.2f}")


@test_wrapper("Models - SOW Serialization")
def test_models_serialization():
    """Test SOW to_dict and to_json"""
    from src.models import create_sample_sow

    sow = create_sample_sow()

    # Test to_dict
    sow_dict = sow.to_dict()
    assert isinstance(sow_dict, dict)
    assert 'metadata' in sow_dict
    assert 'client_info' in sow_dict

    # Test to_json
    sow_json = sow.to_json()
    assert isinstance(sow_json, str)
    assert 'SOW-2025-001' in sow_json

    # Test from_dict round-trip
    from src.models import SOWDocument
    sow_restored = SOWDocument.from_dict(sow_dict)
    assert sow_restored.metadata.sow_id == sow.metadata.sow_id

    print(f"  ✓ to_dict() works")
    print(f"  ✓ to_json() works")
    print(f"  ✓ from_dict() works")


@test_wrapper("Models - Data Validation")
def test_models_validation():
    """Test Pydantic validation"""
    from src.models import Service, Milestone
    from pydantic import ValidationError

    # Valid service
    service = Service(
        name="Test Service",
        description="This is a test service description"
    )
    assert service.name == "Test Service"

    # Invalid service (description too short)
    try:
        Service(name="Test", description="Short")
        assert False, "Should have raised ValidationError"
    except ValidationError:
        pass

    # Valid milestone
    milestone = Milestone(
        number=1,
        name="Milestone 1",
        description="Test milestone description",
        target_date=date.today() + timedelta(days=30),
        payment_percentage=50.0
    )
    assert milestone.payment_percentage == 50.0

    print(f"  ✓ Valid data accepted")
    print(f"  ✓ Invalid data rejected")


# ============================================================================
# CONFIG TESTS
# ============================================================================

@test_wrapper("Config - Load Configuration")
def test_config_load():
    """Test configuration loading"""
    from src.config import get_config

    config = get_config()

    assert config is not None
    assert config.paths.project_root.exists()
    assert config.api.default_model is not None
    assert config.generation.min_quality_score >= 0
    assert config.generation.min_quality_score <= 100

    print(f"  ✓ Config loaded")
    print(f"  ✓ Project root: {config.paths.project_root}")
    print(f"  ✓ Default model: {config.api.default_model}")
    print(f"  ✓ Quality threshold: {config.generation.min_quality_score}")


@test_wrapper("Config - Path Management")
def test_config_paths():
    """Test path configuration"""
    from src.config import get_config

    config = get_config()

    # Check all paths exist or are created
    assert config.paths.data_dir.exists()
    assert config.paths.real_sows_dir.exists()
    assert config.paths.synthetic_sows_dir.exists()
    assert config.paths.analysis_dir.exists()
    assert config.paths.logs_dir.exists()

    print(f"  ✓ All directories exist")
    print(f"  ✓ Data dir: {config.paths.data_dir}")
    print(f"  ✓ Logs dir: {config.paths.logs_dir}")


# ============================================================================
# UTILS TESTS
# ============================================================================

@test_wrapper("Utils - Text Processing")
def test_utils_text():
    """Test text processing utilities"""
    from src.utils import clean_text, truncate_text, extract_monetary_value

    # Test clean_text
    dirty_text = "  This   has   extra   spaces  "
    clean = clean_text(dirty_text)
    assert clean == "This has extra spaces"

    # Test truncate_text
    long_text = "This is a very long text that needs to be truncated"
    truncated = truncate_text(long_text, max_length=20)
    assert len(truncated) <= 20
    assert "..." in truncated

    # Test extract_monetary_value
    assert extract_monetary_value("£250,000") == Decimal("250000")
    assert extract_monetary_value("$100K") == Decimal("100000")
    assert extract_monetary_value("€50M") == Decimal("50000000")

    print(f"  ✓ clean_text works")
    print(f"  ✓ truncate_text works")
    print(f"  ✓ extract_monetary_value works")


@test_wrapper("Utils - Date Operations")
def test_utils_dates():
    """Test date utilities"""
    from src.utils import calculate_end_date, generate_milestone_dates

    start = date(2025, 1, 1)

    # Test calculate_end_date
    end = calculate_end_date(start, 6)
    assert end > start
    assert end.month == 7  # 6 months later

    # Test generate_milestone_dates
    milestones = generate_milestone_dates(start, end, 4)
    assert len(milestones) == 4
    assert all(start <= m <= end for m in milestones)
    assert milestones == sorted(milestones)  # Should be in order

    print(f"  ✓ calculate_end_date works")
    print(f"  ✓ generate_milestone_dates works")
    print(f"  ✓ Generated {len(milestones)} milestone dates")


@test_wrapper("Utils - Formatting")
def test_utils_formatting():
    """Test formatting utilities"""
    from src.utils import format_currency, format_number, generate_id

    # Test format_currency
    assert format_currency(250000, "GBP") == "£250,000.00"
    assert format_currency(100000.50, "USD") == "$100,000.50"

    # Test format_number
    assert format_number(1234567) == "1,234,567"
    assert format_number(1234.5678, decimals=2) == "1,234.57"

    # Test generate_id
    sow_id = generate_id("SOW")
    assert sow_id.startswith("SOW-2025-")
    assert len(sow_id) > 10

    print(f"  ✓ format_currency works")
    print(f"  ✓ format_number works")
    print(f"  ✓ generate_id works: {sow_id}")


# ============================================================================
# VALIDATOR TESTS
# ============================================================================

@test_wrapper("Validator - Quality Validation")
def test_validator_quality():
    """Test SOW quality validation"""
    from src.validator import SOWValidator
    from src.models import create_sample_sow

    validator = SOWValidator()
    sow = create_sample_sow()

    # Validate
    report = validator.validate(sow)

    assert report.overall_score >= 0
    assert report.overall_score <= 100
    assert len(report.checks) >= 3
    assert all(0 <= check.score <= 100 for check in report.checks)

    print(f"  ✓ Overall score: {report.overall_score}/100")
    print(f"  ✓ Checks performed: {len(report.checks)}")
    print(f"  ✓ Status: {'PASSED' if report.passed else 'FAILED'}")

    for check in report.checks:
        print(f"    - {check.check_name}: {check.score:.1f}/100")


@test_wrapper("Validator - Detailed Report")
def test_validator_detailed_report():
    """Test detailed validation report"""
    from src.validator import SOWValidator
    from src.models import create_sample_sow

    validator = SOWValidator()
    sow = create_sample_sow()

    # Get detailed report
    detailed_report = validator.detailed_report(sow)

    assert isinstance(detailed_report, str)
    assert "SOW QUALITY VALIDATION REPORT" in detailed_report
    assert "Overall Score" in detailed_report

    print(f"  ✓ Detailed report generated")
    print(f"  ✓ Report length: {len(detailed_report)} characters")


# ============================================================================
# GENERATOR TESTS (WITHOUT API CALLS)
# ============================================================================

@test_wrapper("Generator - Initialization")
def test_generator_init():
    """Test generator initialization"""
    from src.generator import SyntheticSOWGenerator

    generator = SyntheticSOWGenerator()

    assert generator is not None
    assert generator.validator is not None
    assert generator.meta_pattern is not None
    assert generator.component_library is not None

    print(f"  ✓ Generator initialized")
    print(f"  ✓ Validator available")
    print(f"  ✓ Meta-pattern loaded")
    print(f"  ✓ Component library loaded")


@test_wrapper("Generator - Base Parameters")
def test_generator_parameters():
    """Test base parameter generation"""
    from src.generator import SyntheticSOWGenerator

    generator = SyntheticSOWGenerator()

    # Generate base parameters
    params = generator._generate_base_parameters()

    assert 'client_name' in params
    assert 'industry' in params
    assert 'project_type' in params
    assert 'duration_months' in params
    assert 'budget' in params
    assert params['duration_months'] >= 1
    assert params['budget'] > 0

    print(f"  ✓ Parameters generated")
    print(f"  ✓ Client: {params['client_name']}")
    print(f"  ✓ Industry: {params['industry']}")
    print(f"  ✓ Duration: {params['duration_months']} months")
    print(f"  ✓ Budget: £{params['budget']:,.2f}")


@test_wrapper("Generator - Milestone Generation")
def test_generator_milestones():
    """Test milestone generation"""
    from src.generator import SyntheticSOWGenerator

    generator = SyntheticSOWGenerator()

    start_date = date(2025, 1, 1)
    end_date = date(2025, 7, 31)

    milestones = generator._generate_milestones(start_date, end_date, 4)

    assert len(milestones) == 4
    assert all('number' in m for m in milestones)
    assert all('payment_percentage' in m for m in milestones)

    # Check payments sum to 100%
    total_payment = sum(m['payment_percentage'] for m in milestones)
    assert abs(total_payment - 100.0) < 0.01

    print(f"  ✓ {len(milestones)} milestones generated")
    print(f"  ✓ Total payment: {total_payment}%")


# ============================================================================
# INTEGRATION TESTS
# ============================================================================

@test_wrapper("Integration - End-to-End SOW Generation")
def test_integration_sow_generation():
    """Test complete SOW generation and validation"""
    from src.generator import SyntheticSOWGenerator
    from src.validator import SOWValidator

    generator = SyntheticSOWGenerator()
    validator = SOWValidator()

    # Generate SOW using recombination (no API needed)
    sow = generator._generate_by_recombination()

    assert sow is not None
    assert sow.metadata.sow_id is not None
    assert len(sow.project_scope.services) >= 1
    assert len(sow.project_scope.deliverables) >= 1
    assert len(sow.project_scope.milestones) >= 1

    # Validate
    report = validator.validate(sow)

    print(f"  ✓ SOW generated: {sow.metadata.sow_id}")
    print(f"  ✓ Services: {len(sow.project_scope.services)}")
    print(f"  ✓ Deliverables: {len(sow.project_scope.deliverables)}")
    print(f"  ✓ Milestones: {len(sow.project_scope.milestones)}")
    print(f"  ✓ Quality score: {report.overall_score:.1f}/100")


@test_wrapper("Integration - Multiple SOW Generation")
def test_integration_multiple_sows():
    """Test generating multiple SOWs"""
    from src.generator import SyntheticSOWGenerator

    generator = SyntheticSOWGenerator()

    sows = []
    for i in range(5):
        sow = generator._generate_by_recombination()
        sows.append(sow)

    assert len(sows) == 5
    assert all(s is not None for s in sows)

    # Check uniqueness
    sow_ids = [s.metadata.sow_id for s in sows]
    assert len(set(sow_ids)) == 5, "SOW IDs should be unique"

    print(f"  ✓ Generated {len(sows)} SOWs")
    print(f"  ✓ All SOWs unique")
    for i, sow in enumerate(sows, 1):
        print(f"    {i}. {sow.metadata.sow_id} - {sow.client_info.name}")


# ============================================================================
# PERFORMANCE TESTS
# ============================================================================

@test_wrapper("Performance - Model Creation Speed")
def test_performance_model_creation():
    """Test model creation performance"""
    import time
    from src.models import create_sample_sow

    iterations = 100
    start_time = time.time()

    for _ in range(iterations):
        sow = create_sample_sow()

    elapsed = time.time() - start_time
    avg_time = elapsed / iterations

    assert avg_time < 0.01, f"Model creation too slow: {avg_time:.4f}s"

    print(f"  ✓ Created {iterations} SOWs in {elapsed:.2f}s")
    print(f"  ✓ Average: {avg_time*1000:.2f}ms per SOW")
    print(f"  ✓ Rate: {iterations/elapsed:.0f} SOWs/second")


@test_wrapper("Performance - Validation Speed")
def test_performance_validation():
    """Test validation performance"""
    import time
    from src.validator import SOWValidator
    from src.models import create_sample_sow

    validator = SOWValidator()
    sow = create_sample_sow()

    iterations = 50
    start_time = time.time()

    for _ in range(iterations):
        report = validator.validate(sow)

    elapsed = time.time() - start_time
    avg_time = elapsed / iterations

    assert avg_time < 0.1, f"Validation too slow: {avg_time:.4f}s"

    print(f"  ✓ Validated {iterations} SOWs in {elapsed:.2f}s")
    print(f"  ✓ Average: {avg_time*1000:.0f}ms per validation")
    print(f"  ✓ Rate: {iterations/elapsed:.0f} validations/second")


# ============================================================================
# MAIN TEST RUNNER
# ============================================================================

def main():
    """Run all tests"""
    print("=" * 70)
    print("SOW GENERATOR - COMPREHENSIVE TEST SUITE")
    print("=" * 70)

    # Run all tests
    test_models_sample_sow()
    test_models_serialization()
    test_models_validation()

    test_config_load()
    test_config_paths()

    test_utils_text()
    test_utils_dates()
    test_utils_formatting()

    test_validator_quality()
    test_validator_detailed_report()

    test_generator_init()
    test_generator_parameters()
    test_generator_milestones()

    test_integration_sow_generation()
    test_integration_multiple_sows()

    test_performance_model_creation()
    test_performance_validation()

    # Print summary
    print("\n" + "=" * 70)
    print("TEST SUMMARY")
    print("=" * 70)
    print(f"✓ Passed: {test_results['passed']}")
    print(f"✗ Failed: {test_results['failed']}")

    if test_results['errors']:
        print("\nERRORS:")
        for error in test_results['errors']:
            print(f"  - {error}")

    print("=" * 70)

    if test_results['failed'] == 0:
        print("\n✓✓✓ ALL TESTS PASSED ✓✓✓\n")
        return 0
    else:
        print(f"\n✗✗✗ {test_results['failed']} TESTS FAILED ✗✗✗\n")
        return 1


if __name__ == "__main__":
    sys.exit(main())
