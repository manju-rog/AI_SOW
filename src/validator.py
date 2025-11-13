"""
SOW Validator - Quality Assurance System

This module validates SOW documents against quality criteria, ensuring
structural completeness, internal consistency, realism, and format compliance.
Implements a comprehensive scoring system (0-100).
"""

import re
import logging
from typing import Dict, Any, List, Tuple, Optional
from decimal import Decimal
from datetime import date, timedelta
from collections import defaultdict

from src.models import (
    SOWDocument, QualityReport, ValidationCheck,
    ProjectType, IndustryType
)
from src.config import get_validation_settings
from src.utils import extract_monetary_value, similarity_score

logger = logging.getLogger(__name__)


class SOWValidator:
    """
    Validates SOW documents for quality and completeness

    Implements multi-dimensional validation:
    - Structural completeness (25%)
    - Internal consistency (25%)
    - Realism (20%)
    - Language quality (15%)
    - Format compliance (15%)
    """

    def __init__(self, meta_pattern: Optional[Dict[str, Any]] = None):
        """
        Initialize validator

        Args:
            meta_pattern: Meta-pattern from analysis (for reference)
        """
        self.config = get_validation_settings()
        self.meta_pattern = meta_pattern or {}
        self.check_weights = self.config.check_weights

        logger.info("Initialized SOWValidator")

    def validate(self, sow_document: SOWDocument) -> QualityReport:
        """
        Validate SOW document

        Args:
            sow_document: SOW document to validate

        Returns:
            Quality report with score and details
        """
        logger.debug(f"Validating SOW: {sow_document.metadata.sow_id}")

        checks = []

        # Run all validation checks
        if 'structural_completeness' in self.config.enabled_checks:
            checks.append(self._check_structural_completeness(sow_document))

        if 'internal_consistency' in self.config.enabled_checks:
            checks.append(self._check_internal_consistency(sow_document))

        if 'realism' in self.config.enabled_checks:
            checks.append(self._check_realism(sow_document))

        if 'language_quality' in self.config.enabled_checks:
            checks.append(self._check_language_quality(sow_document))

        if 'format_compliance' in self.config.enabled_checks:
            checks.append(self._check_format_compliance(sow_document))

        # Calculate overall score
        overall_score = self._calculate_overall_score(checks)

        # Create quality report
        report = QualityReport(
            sow_id=sow_document.metadata.sow_id,
            overall_score=overall_score,
            passed=overall_score >= self.config.check_weights.get('threshold', 80.0),
            checks=checks
        )

        logger.debug(f"Validation complete: {overall_score:.1f}/100")

        return report

    def _calculate_overall_score(self, checks: List[ValidationCheck]) -> float:
        """Calculate weighted overall score"""
        total_score = 0.0

        for check in checks:
            weight = self.check_weights.get(check.check_name, 0.15)
            total_score += check.score * weight

        return round(total_score, 2)

    # ========================================================================
    # STRUCTURAL COMPLETENESS CHECK (25%)
    # ========================================================================

    def _check_structural_completeness(self, sow: SOWDocument) -> ValidationCheck:
        """
        Check if all required sections and fields are present

        Validates:
        - Client information complete
        - Project scope defined
        - Timeline present
        - Financial terms present
        - Legal terms present
        """
        score = 0.0
        issues = []
        recommendations = []

        # Check client info (20 points)
        client_score = 0
        if sow.client_info.name and len(sow.client_info.name) > 3:
            client_score += 10
        else:
            issues.append("Client name missing or too short")
            recommendations.append("Provide complete client name")

        if sow.client_info.address.street and sow.client_info.address.city:
            client_score += 5
        else:
            issues.append("Client address incomplete")

        if sow.client_info.industry:
            client_score += 5
        else:
            issues.append("Client industry not specified")

        score += client_score

        # Check project scope (30 points)
        scope_score = 0

        if sow.project_scope.project_name:
            scope_score += 5
        else:
            issues.append("Project name missing")

        if len(sow.project_scope.services) >= 1:
            scope_score += 10
        else:
            issues.append("No services defined")
            recommendations.append("Add at least one service")

        if len(sow.project_scope.deliverables) >= 1:
            scope_score += 10
        else:
            issues.append("No deliverables defined")
            recommendations.append("Add at least one deliverable")

        if len(sow.project_scope.milestones) >= 1:
            scope_score += 5
        else:
            issues.append("No milestones defined")
            recommendations.append("Add at least one milestone")

        score += scope_score

        # Check timeline (20 points)
        timeline_score = 0

        if sow.timeline.start_date:
            timeline_score += 10
        else:
            issues.append("Start date missing")

        if sow.timeline.end_date:
            timeline_score += 10
        else:
            issues.append("End date missing")

        score += timeline_score

        # Check financial terms (20 points)
        financial_score = 0

        if sow.financial_terms.total_budget > 0:
            financial_score += 15
        else:
            issues.append("Budget not specified")

        if sow.financial_terms.payment_terms:
            financial_score += 5
        else:
            issues.append("Payment terms not specified")

        score += financial_score

        # Check legal terms (10 points)
        legal_score = 0

        if sow.legal_terms.governing_law:
            legal_score += 5

        if sow.legal_terms.confidentiality_terms:
            legal_score += 5

        score += legal_score

        details = f"Structural completeness: {score}/100. "
        if issues:
            details += f"Issues: {', '.join(issues[:3])}"
        else:
            details += "All required sections present."

        return ValidationCheck(
            check_name="structural_completeness",
            passed=score >= 70,
            score=score,
            details=details,
            recommendations=recommendations
        )

    # ========================================================================
    # INTERNAL CONSISTENCY CHECK (25%)
    # ========================================================================

    def _check_internal_consistency(self, sow: SOWDocument) -> ValidationCheck:
        """
        Check internal consistency between components

        Validates:
        - Services ↔ Deliverables alignment
        - Milestones ↔ Timeline alignment
        - Budget ↔ Scope alignment
        - Milestone payments sum to 100%
        """
        score = 0.0
        issues = []
        recommendations = []

        # Check services-deliverables alignment (30 points)
        if len(sow.project_scope.services) > 0 and len(sow.project_scope.deliverables) > 0:
            ratio = len(sow.project_scope.deliverables) / len(sow.project_scope.services)
            if 0.5 <= ratio <= 3.0:  # Reasonable ratio
                score += 30
            else:
                score += 15
                issues.append(f"Unusual services-deliverables ratio: {ratio:.1f}")
                recommendations.append("Ensure deliverables align with services")
        else:
            issues.append("Cannot validate services-deliverables alignment")

        # Check milestone payments sum to 100% (25 points)
        if len(sow.project_scope.milestones) > 0:
            total_payment = sum(m.payment_percentage for m in sow.project_scope.milestones)
            if abs(total_payment - 100.0) < 0.01:
                score += 25
            elif abs(total_payment - 100.0) < 5.0:
                score += 15
                issues.append(f"Milestone payments sum to {total_payment}%, not 100%")
                recommendations.append("Adjust milestone payment percentages to sum to 100%")
            else:
                issues.append(f"Milestone payments sum to {total_payment}%, far from 100%")
                recommendations.append("Fix milestone payment percentages")
        else:
            score += 12  # Partial credit if no milestones

        # Check milestones fit within timeline (20 points)
        milestone_dates_valid = True
        for milestone in sow.project_scope.milestones:
            if not (sow.timeline.start_date <= milestone.target_date <= sow.timeline.end_date):
                milestone_dates_valid = False
                issues.append(f"Milestone {milestone.number} date outside project timeline")
                break

        if milestone_dates_valid:
            score += 20
        else:
            score += 5
            recommendations.append("Ensure all milestone dates fall within project timeline")

        # Check budget-scope alignment (25 points)
        # Rough heuristic: £1000-5000 per service per month
        if sow.project_scope.services and sow.timeline.duration_months:
            expected_min = len(sow.project_scope.services) * sow.timeline.duration_months * 1000
            expected_max = len(sow.project_scope.services) * sow.timeline.duration_months * 10000

            budget = float(sow.financial_terms.total_budget)

            if expected_min <= budget <= expected_max:
                score += 25
            elif expected_min * 0.5 <= budget <= expected_max * 2:
                score += 15
                issues.append("Budget seems low/high for scope")
            else:
                score += 5
                issues.append("Budget significantly misaligned with scope")
                recommendations.append("Review budget relative to services and duration")

        details = f"Internal consistency: {score}/100. "
        if issues:
            details += f"Issues: {', '.join(issues[:3])}"
        else:
            details += "All components internally consistent."

        return ValidationCheck(
            check_name="internal_consistency",
            passed=score >= 70,
            score=score,
            details=details,
            recommendations=recommendations
        )

    # ========================================================================
    # REALISM CHECK (20%)
    # ========================================================================

    def _check_realism(self, sow: SOWDocument) -> ValidationCheck:
        """
        Check if values and parameters are realistic

        Validates:
        - Budget ranges
        - Timeline reasonableness
        - Milestone spacing
        - Service complexity
        """
        score = 0.0
        issues = []
        recommendations = []

        # Check budget realism (30 points)
        budget = sow.financial_terms.total_budget
        if Decimal('10000') <= budget <= Decimal('50000000'):
            score += 30
        elif Decimal('1000') <= budget < Decimal('10000'):
            score += 15
            issues.append("Budget seems low for enterprise project")
        elif budget > Decimal('50000000'):
            score += 10
            issues.append("Budget seems unrealistically high")
        else:
            issues.append("Budget is unrealistic")

        # Check timeline realism (30 points)
        duration = sow.timeline.duration_months
        num_services = len(sow.project_scope.services)

        # Typical projects: 3-18 months
        if 3 <= duration <= 18:
            score += 20
        elif 1 <= duration < 3:
            score += 10
            issues.append("Duration seems short")
        elif 18 < duration <= 36:
            score += 15
            issues.append("Duration seems long")
        else:
            issues.append("Duration unrealistic")

        # Check if duration matches scope
        expected_duration = max(3, num_services * 2)  # Rough heuristic
        if abs(duration - expected_duration) <= 3:
            score += 10
        elif abs(duration - expected_duration) <= 6:
            score += 5

        # Check milestone spacing (20 points)
        if len(sow.project_scope.milestones) >= 2:
            milestone_dates = sorted([m.target_date for m in sow.project_scope.milestones])
            intervals = [(milestone_dates[i+1] - milestone_dates[i]).days
                        for i in range(len(milestone_dates)-1)]

            # Check if milestones are reasonably spaced (30-180 days apart)
            if all(30 <= interval <= 180 for interval in intervals):
                score += 20
            elif all(15 <= interval <= 365 for interval in intervals):
                score += 10
                issues.append("Milestone spacing could be improved")
            else:
                issues.append("Milestone spacing unrealistic")
        else:
            score += 10  # Partial credit

        # Check service count realism (20 points)
        if 2 <= num_services <= 10:
            score += 20
        elif num_services == 1:
            score += 10
        elif 10 < num_services <= 15:
            score += 15
        else:
            issues.append(f"Number of services ({num_services}) seems unusual")

        details = f"Realism score: {score}/100. "
        if issues:
            details += f"Issues: {', '.join(issues[:3])}"
        else:
            details += "All parameters are realistic."

        return ValidationCheck(
            check_name="realism",
            passed=score >= 60,
            score=score,
            details=details,
            recommendations=recommendations
        )

    # ========================================================================
    # LANGUAGE QUALITY CHECK (15%)
    # ========================================================================

    def _check_language_quality(self, sow: SOWDocument) -> ValidationCheck:
        """
        Check language quality and professionalism

        Validates:
        - Description completeness
        - Professional terminology
        - Proper formatting
        - No placeholder text
        """
        score = 0.0
        issues = []
        recommendations = []

        # Check service descriptions (30 points)
        service_quality = 0
        for service in sow.project_scope.services:
            if len(service.description) >= 20:
                service_quality += 10
            elif len(service.description) >= 10:
                service_quality += 5

            # Check for placeholder text
            if any(placeholder in service.description.lower()
                   for placeholder in ['lorem', 'ipsum', 'todo', 'tbd', 'xxx']):
                issues.append("Service contains placeholder text")
                recommendations.append("Replace placeholder text with actual content")

        score += min(30, service_quality)

        # Check deliverable descriptions (25 points)
        deliverable_quality = 0
        for deliverable in sow.project_scope.deliverables:
            if len(deliverable.description) >= 20:
                deliverable_quality += 10
            elif len(deliverable.description) >= 10:
                deliverable_quality += 5

        score += min(25, deliverable_quality)

        # Check milestone descriptions (20 points)
        milestone_quality = 0
        for milestone in sow.project_scope.milestones:
            if len(milestone.description) >= 15:
                milestone_quality += 7

        score += min(20, milestone_quality)

        # Check project name quality (15 points)
        project_name = sow.project_scope.project_name
        if len(project_name) >= 10 and not any(char.isdigit() for char in project_name[:5]):
            score += 15
        elif len(project_name) >= 5:
            score += 8
        else:
            issues.append("Project name too short or unclear")

        # Check for professional terminology (10 points)
        professional_terms = [
            'implementation', 'migration', 'integration', 'assessment',
            'analysis', 'optimization', 'upgrade', 'deployment', 'consulting'
        ]

        text_content = f"{sow.project_scope.project_name} "
        text_content += " ".join(s.description for s in sow.project_scope.services)
        text_content = text_content.lower()

        terms_found = sum(1 for term in professional_terms if term in text_content)
        score += min(10, terms_found * 3)

        details = f"Language quality: {score}/100. "
        if issues:
            details += f"Issues: {', '.join(issues[:3])}"
        else:
            details += "Language is professional and complete."

        return ValidationCheck(
            check_name="language_quality",
            passed=score >= 60,
            score=score,
            details=details,
            recommendations=recommendations
        )

    # ========================================================================
    # FORMAT COMPLIANCE CHECK (15%)
    # ========================================================================

    def _check_format_compliance(self, sow: SOWDocument) -> ValidationCheck:
        """
        Check compliance with expected SOW format

        Validates:
        - Metadata present
        - Proper data types
        - Currency format
        - Date formats
        """
        score = 0.0
        issues = []
        recommendations = []

        # Check metadata (20 points)
        if sow.metadata.sow_id and len(sow.metadata.sow_id) >= 5:
            score += 10
        else:
            issues.append("SOW ID missing or invalid")

        if sow.metadata.version:
            score += 5

        if sow.metadata.created_date:
            score += 5

        # Check currency format (20 points)
        if sow.financial_terms.currency in ['GBP', 'USD', 'EUR']:
            score += 20
        else:
            score += 10
            issues.append(f"Unusual currency: {sow.financial_terms.currency}")

        # Check date consistency (20 points)
        try:
            if sow.timeline.end_date > sow.timeline.start_date:
                score += 10
            else:
                issues.append("End date not after start date")

            # Check milestone dates are ordered
            milestone_dates = [m.target_date for m in sow.project_scope.milestones]
            if milestone_dates == sorted(milestone_dates):
                score += 10
            else:
                issues.append("Milestone dates not in chronological order")

        except Exception as e:
            issues.append("Date validation failed")

        # Check proper enums used (20 points)
        try:
            if sow.client_info.industry in [e.value for e in IndustryType]:
                score += 10

            if sow.project_scope.project_type in [e.value for e in ProjectType]:
                score += 10

        except Exception as e:
            issues.append("Invalid enum values")

        # Check required lists not empty (20 points)
        if sow.project_scope.services:
            score += 7
        if sow.project_scope.deliverables:
            score += 7
        if sow.project_scope.milestones:
            score += 6

        details = f"Format compliance: {score}/100. "
        if issues:
            details += f"Issues: {', '.join(issues[:3])}"
        else:
            details += "Format fully compliant."

        return ValidationCheck(
            check_name="format_compliance",
            passed=score >= 70,
            score=score,
            details=details,
            recommendations=recommendations
        )

    def detailed_report(self, sow_document: SOWDocument) -> str:
        """
        Generate detailed validation report as text

        Args:
            sow_document: SOW to validate

        Returns:
            Formatted text report
        """
        report = self.validate(sow_document)

        output = []
        output.append("=" * 70)
        output.append("SOW QUALITY VALIDATION REPORT")
        output.append("=" * 70)
        output.append(f"\nSOW ID: {sow_document.metadata.sow_id}")
        output.append(f"Overall Score: {report.overall_score}/100")
        output.append(f"Status: {'PASSED ✓' if report.passed else 'FAILED ✗'}\n")

        output.append("-" * 70)
        output.append("DETAILED CHECKS")
        output.append("-" * 70)

        for check in report.checks:
            status = "✓" if check.passed else "✗"
            output.append(f"\n{check.check_name.upper().replace('_', ' ')}: {check.score}/100 {status}")
            output.append(f"  {check.details}")

            if check.recommendations:
                output.append("  Recommendations:")
                for rec in check.recommendations[:3]:
                    output.append(f"    - {rec}")

        output.append("\n" + "=" * 70)

        return "\n".join(output)


def main():
    """Test validator"""
    from src.models import create_sample_sow

    print("Testing SOW Validator...")

    # Create sample SOW
    sample_sow = create_sample_sow()

    # Validate
    validator = SOWValidator()
    report = validator.validate(sample_sow)

    print(f"\nValidation Score: {report.overall_score}/100")
    print(f"Status: {'PASSED' if report.passed else 'FAILED'}")

    # Detailed report
    print("\n" + validator.detailed_report(sample_sow))


if __name__ == "__main__":
    main()
