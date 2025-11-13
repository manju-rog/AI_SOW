"""
Synthetic SOW Generator - Phase 2

Generates high-quality synthetic SOWs using three strategies:
1. Component Recombination - Mix components from real SOWs
2. LLM-Based Generation - Use Claude API for natural content
3. Parameter-Driven Generation - Template-based with parameters

Target: 2000 SOWs with 80+ quality score
"""

import json
import random
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from datetime import date, timedelta
from decimal import Decimal
from faker import Faker
from anthropic import Anthropic
import time

from src.models import (
    SOWDocument, SOWMetadata, ClientInfo, Address, ProjectScope,
    Service, Deliverable, Milestone, Timeline, FinancialTerms,
    LegalTerms, IndustryType, ProjectType, PaymentTerms,
    GenerationStrategy, ComponentType
)
from src.config import get_config, get_api_key, get_model_config
from src.validator import SOWValidator
from src.utils import (
    generate_id, calculate_end_date, generate_milestone_dates,
    ensure_dir, save_json, ProgressTracker, chunk_list
)

logger = logging.getLogger(__name__)

fake = Faker('en_GB')  # UK locale for realistic data


class SyntheticSOWGenerator:
    """
    Generate synthetic SOW documents using multiple strategies

    Implements three generation approaches with quality validation
    """

    def __init__(self,
                 meta_pattern_path: Optional[str] = None,
                 component_library_path: Optional[str] = None,
                 api_key: Optional[str] = None):
        """
        Initialize generator

        Args:
            meta_pattern_path: Path to meta_pattern.json
            component_library_path: Path to component_library.json
            api_key: Anthropic API key (uses config if None)
        """
        self.config = get_config()
        self.validator = SOWValidator()

        # Load patterns and components
        self.meta_pattern = self._load_meta_pattern(meta_pattern_path)
        self.component_library = self._load_component_library(component_library_path)

        # Setup API client
        api_key = api_key or get_api_key('anthropic')
        self.client = Anthropic(api_key=api_key) if api_key else None

        if not self.client:
            logger.warning("No API key provided - LLM-based generation will be limited")

        # Statistics
        self.stats = {
            'total_generated': 0,
            'passed': 0,
            'failed': 0,
            'by_strategy': {},
            'average_score': 0.0,
            'generation_times': []
        }

        logger.info("Initialized SyntheticSOWGenerator")

    def _load_meta_pattern(self, path: Optional[str]) -> Dict[str, Any]:
        """Load meta-pattern from analysis"""
        if path and Path(path).exists():
            with open(path, 'r') as f:
                return json.load(f)
        else:
            logger.warning("Meta-pattern not found, using default structure")
            return self._create_default_meta_pattern()

    def _load_component_library(self, path: Optional[str]) -> Dict[str, List[Dict]]:
        """Load component library from analysis"""
        if path and Path(path).exists():
            with open(path, 'r') as f:
                return json.load(f)
        else:
            logger.warning("Component library not found, using default components")
            return self._create_default_components()

    def _create_default_meta_pattern(self) -> Dict[str, Any]:
        """Create default meta-pattern structure"""
        return {
            'document_structure': {
                'pattern_name': 'Standard SOW',
                'section_order': ['Overview', 'Scope', 'Timeline', 'Financial', 'Legal'],
                'required_sections': ['Overview', 'Scope', 'Timeline', 'Financial'],
                'optional_sections': ['Legal', 'Appendix']
            },
            'statistics': {
                'typical_length': 5000
            }
        }

    def _create_default_components(self) -> Dict[str, List[Dict]]:
        """Create default component library"""
        return {
            'service': [
                {'name': 'Oracle Database Implementation', 'description': 'Professional Oracle database implementation services'},
                {'name': 'Data Migration Services', 'description': 'Enterprise data migration and validation services'},
                {'name': 'System Integration', 'description': 'Comprehensive system integration services'},
                {'name': 'Performance Optimization', 'description': 'Database performance tuning and optimization'},
                {'name': 'Cloud Migration', 'description': 'Cloud platform migration services'},
            ],
            'deliverable': [
                {'name': 'Technical Documentation', 'description': 'Complete technical documentation'},
                {'name': 'Implementation Plan', 'description': 'Detailed implementation plan'},
                {'name': 'Training Materials', 'description': 'Comprehensive training materials'},
                {'name': 'Migration Report', 'description': 'Complete migration report and analysis'},
            ]
        }

    # ========================================================================
    # MAIN GENERATION INTERFACE
    # ========================================================================

    def generate(self,
                 num_sows: int = 2000,
                 strategies: Optional[List[str]] = None,
                 quality_threshold: float = 80.0,
                 batch_size: int = 100,
                 output_dir: Optional[str] = None,
                 verbose: bool = True) -> List[SOWDocument]:
        """
        Generate synthetic SOWs

        Args:
            num_sows: Number of SOWs to generate
            strategies: List of strategies to use
            quality_threshold: Minimum quality score
            batch_size: Batch size for processing
            output_dir: Output directory
            verbose: Show progress

        Returns:
            List of generated SOW documents
        """
        logger.info(f"Starting generation of {num_sows} SOWs...")
        logger.info(f"Quality threshold: {quality_threshold}")
        logger.info(f"Strategies: {strategies}")

        output_path = Path(output_dir) if output_dir else self.config.paths.synthetic_sows_dir
        ensure_dir(output_path)

        strategies = strategies or ['recombination', 'llm', 'parameter']
        strategy_weights = self._get_strategy_weights(strategies)

        generated_sows = []
        progress = ProgressTracker(num_sows, "Generating SOWs") if verbose else None

        for batch_num, batch_size_actual in enumerate(self._get_batch_sizes(num_sows, batch_size)):
            logger.info(f"Processing batch {batch_num + 1}...")

            for i in range(batch_size_actual):
                # Select strategy
                strategy = self._select_strategy(strategies, strategy_weights)

                # Generate SOW
                sow, attempts = self._generate_with_retry(
                    strategy=strategy,
                    quality_threshold=quality_threshold,
                    max_retries=self.config.generation.max_retries_per_sow
                )

                if sow:
                    # Save to file
                    filename = f"{sow.metadata.sow_id}.json"
                    save_json(sow.to_dict(), output_path / filename)

                    generated_sows.append(sow)
                    self.stats['passed'] += 1
                else:
                    self.stats['failed'] += 1

                self.stats['total_generated'] += 1

                if progress:
                    progress.update()

        if progress:
            progress.finish()

        # Generate quality report
        self._generate_quality_report(generated_sows, output_path)

        logger.info(f"✓ Generated {len(generated_sows)} valid SOWs")
        logger.info(f"  Success rate: {len(generated_sows)/num_sows*100:.1f}%")

        return generated_sows

    def _get_batch_sizes(self, total: int, batch_size: int) -> List[int]:
        """Calculate batch sizes"""
        full_batches = total // batch_size
        remainder = total % batch_size

        batches = [batch_size] * full_batches
        if remainder > 0:
            batches.append(remainder)

        return batches

    def _get_strategy_weights(self, strategies: List[str]) -> Dict[str, float]:
        """Get strategy weights from config"""
        weights = self.config.generation.strategy_weights
        total = sum(weights.get(s, 0.33) for s in strategies)

        return {s: weights.get(s, 0.33) / total for s in strategies}

    def _select_strategy(self, strategies: List[str], weights: Dict[str, float]) -> str:
        """Select strategy based on weights"""
        return random.choices(strategies, weights=[weights[s] for s in strategies])[0]

    def _generate_with_retry(self,
                             strategy: str,
                             quality_threshold: float,
                             max_retries: int = 3) -> Tuple[Optional[SOWDocument], int]:
        """
        Generate SOW with quality validation and retry

        Returns:
            Tuple of (SOW document or None, number of attempts)
        """
        for attempt in range(max_retries):
            try:
                start_time = time.time()

                # Generate based on strategy
                if strategy == 'recombination':
                    sow = self._generate_by_recombination()
                elif strategy == 'llm':
                    sow = self._generate_by_llm()
                elif strategy == 'parameter':
                    sow = self._generate_by_parameters()
                else:
                    logger.warning(f"Unknown strategy: {strategy}, using recombination")
                    sow = self._generate_by_recombination()

                generation_time = time.time() - start_time
                self.stats['generation_times'].append(generation_time)

                # Validate
                report = self.validator.validate(sow)

                if report.overall_score >= quality_threshold:
                    sow.metadata.quality_score = report.overall_score
                    sow.metadata.generation_strategy = GenerationStrategy(strategy)

                    # Update stats
                    self.stats['by_strategy'][strategy] = \
                        self.stats['by_strategy'].get(strategy, 0) + 1

                    return sow, attempt + 1
                else:
                    logger.debug(f"Attempt {attempt + 1} failed validation: {report.overall_score:.1f}/100")

            except Exception as e:
                logger.error(f"Generation attempt {attempt + 1} failed: {e}")

        logger.warning(f"Failed to generate valid SOW after {max_retries} attempts")
        return None, max_retries

    # ========================================================================
    # STRATEGY 1: COMPONENT RECOMBINATION
    # ========================================================================

    def _generate_by_recombination(self) -> SOWDocument:
        """
        Generate SOW by recombining components from real SOWs

        Fast, high structural fidelity
        """
        # Generate base parameters
        params = self._generate_base_parameters()

        # Select and recombine services
        num_services = random.randint(2, 6)
        services = self._select_random_components('service', num_services)

        # Generate deliverables (1-2 per service)
        num_deliverables = random.randint(num_services, num_services * 2)
        deliverables = self._select_random_components('deliverable', num_deliverables)

        # Generate milestones
        num_milestones = min(random.randint(3, 6), params['duration_months'] // 2)
        milestones = self._generate_milestones(
            params['start_date'],
            params['end_date'],
            num_milestones
        )

        # Construct SOW
        sow = self._construct_sow(
            params=params,
            services=services,
            deliverables=deliverables,
            milestones=milestones
        )

        return sow

    def _select_random_components(self, component_type: str, count: int) -> List[Dict]:
        """Select random components from library"""
        components = self.component_library.get(component_type, [])

        if not components:
            # Generate placeholder
            return [{'description': f'Service {i+1}'} for i in range(count)]

        # Select with replacement if not enough unique items
        if len(components) < count:
            selected = random.choices(components, k=count)
        else:
            selected = random.sample(components, k=count)

        return selected

    # ========================================================================
    # STRATEGY 2: LLM-BASED GENERATION
    # ========================================================================

    def _generate_by_llm(self) -> SOWDocument:
        """
        Generate SOW using Claude API for natural content

        High diversity, natural language
        """
        if not self.client:
            # Fallback to recombination
            logger.warning("No API client, falling back to recombination")
            return self._generate_by_recombination()

        params = self._generate_base_parameters()

        # Generate services using LLM
        services_text = self._llm_generate_services(params)
        services = self._parse_services_from_text(services_text)

        # Generate deliverables using LLM
        deliverables_text = self._llm_generate_deliverables(params, services)
        deliverables = self._parse_deliverables_from_text(deliverables_text)

        # Generate milestones
        num_milestones = random.randint(3, 5)
        milestones = self._generate_milestones(
            params['start_date'],
            params['end_date'],
            num_milestones
        )

        return self._construct_sow(params, services, deliverables, milestones)

    def _llm_generate_services(self, params: Dict) -> str:
        """Use LLM to generate service descriptions"""
        prompt = f"""Generate 3-5 professional services for an Oracle SOW with these details:
- Client Industry: {params['industry']}
- Project Type: {params['project_type']}
- Duration: {params['duration_months']} months
- Budget: £{params['budget']:,.2f}

Format: One service per line, e.g.:
- Database Migration and Consolidation
- Performance Tuning and Optimization

Be specific and professional. No explanations, just the service list."""

        try:
            response = self.client.messages.create(
                model=self.config.api.default_model,
                max_tokens=500,
                temperature=0.8,
                messages=[{"role": "user", "content": prompt}]
            )

            return response.content[0].text

        except Exception as e:
            logger.error(f"LLM service generation failed: {e}")
            # Fallback
            return "- Database Implementation\n- System Integration\n- Technical Support"

    def _llm_generate_deliverables(self, params: Dict, services: List[Dict]) -> str:
        """Use LLM to generate deliverables"""
        services_list = "\n".join([f"- {s['name']}" for s in services])

        prompt = f"""Generate 4-6 deliverables for these Oracle project services:
{services_list}

Industry: {params['industry']}
Project Type: {params['project_type']}

Format: One deliverable per line with brief description, e.g.:
- Technical Documentation: Complete system documentation
- Migration Plan: Detailed migration strategy

Be specific. No extra text."""

        try:
            response = self.client.messages.create(
                model=self.config.api.default_model,
                max_tokens=600,
                temperature=0.7,
                messages=[{"role": "user", "content": prompt}]
            )

            return response.content[0].text

        except Exception as e:
            logger.error(f"LLM deliverable generation failed: {e}")
            return "- Technical Documentation\n- Implementation Plan\n- Training Materials"

    def _parse_services_from_text(self, text: str) -> List[Dict]:
        """Parse services from LLM output"""
        services = []
        lines = [line.strip() for line in text.split('\n') if line.strip()]

        for line in lines:
            # Remove bullets and numbering
            line = re.sub(r'^[-*•\d.)\]]+\s*', '', line)
            if len(line) > 5:
                services.append({
                    'name': line,
                    'description': line,
                    'estimated_hours': random.randint(80, 400)
                })

        # Ensure at least 2 services
        if len(services) < 2:
            services.append({
                'name': 'Additional Technical Services',
                'description': 'Additional technical services',
                'estimated_hours': 160
            })

        return services[:6]  # Limit to 6

    def _parse_deliverables_from_text(self, text: str) -> List[Dict]:
        """Parse deliverables from LLM output"""
        deliverables = []
        lines = [line.strip() for line in text.split('\n') if line.strip()]

        for line in lines:
            line = re.sub(r'^[-*•\d.)\]]+\s*', '', line)

            # Split on colon if present
            if ':' in line:
                name, description = line.split(':', 1)
            else:
                name = line
                description = line

            if len(name) > 3:
                deliverables.append({
                    'name': name.strip(),
                    'description': description.strip()
                })

        # Ensure at least 2 deliverables
        if len(deliverables) < 2:
            deliverables.append({
                'name': 'Project Documentation',
                'description': 'Complete project documentation'
            })

        return deliverables[:8]

    # ========================================================================
    # STRATEGY 3: PARAMETER-DRIVEN GENERATION
    # ========================================================================

    def _generate_by_parameters(self) -> SOWDocument:
        """
        Generate SOW from explicit parameters using templates

        Guaranteed structural compliance
        """
        params = self._generate_base_parameters()

        # Use templates for services
        services = self._generate_templated_services(params)

        # Generate matching deliverables
        deliverables = self._generate_templated_deliverables(params, services)

        # Generate milestones
        num_milestones = random.randint(3, 5)
        milestones = self._generate_milestones(
            params['start_date'],
            params['end_date'],
            num_milestones
        )

        return self._construct_sow(params, services, deliverables, milestones)

    def _generate_templated_services(self, params: Dict) -> List[Dict]:
        """Generate services using templates"""
        templates = {
            ProjectType.IMPLEMENTATION: [
                "Oracle {product} Implementation",
                "{product} Configuration and Setup",
                "System Integration Services",
                "Data Migration Services"
            ],
            ProjectType.MIGRATION: [
                "Database Migration Planning",
                "Legacy System Assessment",
                "Data Migration and Validation",
                "Post-Migration Support"
            ],
            ProjectType.UPGRADE: [
                "System Upgrade Planning",
                "Pre-Upgrade Assessment",
                "{product} Upgrade Execution",
                "Post-Upgrade Optimization"
            ],
            ProjectType.INTEGRATION: [
                "Integration Architecture Design",
                "API Development and Integration",
                "System Testing and Validation",
                "Integration Documentation"
            ]
        }

        products = ['Database', 'ERP', 'Cloud Platform', 'EBS', 'Fusion']
        project_type = ProjectType(params['project_type'])

        service_templates = templates.get(project_type, templates[ProjectType.IMPLEMENTATION])

        services = []
        for template in random.sample(service_templates, min(4, len(service_templates))):
            name = template.format(product=random.choice(products))
            services.append({
                'name': name,
                'description': f"Professional {name.lower()} services",
                'estimated_hours': random.randint(80, 320)
            })

        return services

    def _generate_templated_deliverables(self, params: Dict, services: List[Dict]) -> List[Dict]:
        """Generate deliverables matching services"""
        deliverable_templates = [
            "{service} Report",
            "{service} Documentation",
            "{service} Plan",
            "Technical Specification",
            "User Guide",
            "Training Materials",
            "Test Results Report"
        ]

        deliverables = []

        # One deliverable per service
        for service in services:
            template = random.choice(deliverable_templates)
            service_name = service['name'].split()[0]  # First word

            name = template.format(service=service_name)
            deliverables.append({
                'name': name,
                'description': f"Complete {name.lower()}"
            })

        # Add 1-2 generic deliverables
        deliverables.extend([
            {'name': 'Project Documentation', 'description': 'Comprehensive project documentation'},
            {'name': 'Final Report', 'description': 'Project completion report'}
        ])

        return deliverables

    # ========================================================================
    # HELPER METHODS
    # ========================================================================

    def _generate_base_parameters(self) -> Dict[str, Any]:
        """Generate base SOW parameters"""
        industry = random.choice(list(IndustryType))
        project_type = random.choice(list(ProjectType))
        duration_months = random.randint(3, 18)

        start_date = date.today() + timedelta(days=random.randint(1, 90))
        end_date = calculate_end_date(start_date, duration_months)

        # Budget based on duration and complexity
        base_budget = random.randint(50000, 500000)
        budget = Decimal(str(base_budget))

        return {
            'client_name': fake.company(),
            'industry': industry.value,
            'project_type': project_type.value,
            'duration_months': duration_months,
            'start_date': start_date,
            'end_date': end_date,
            'budget': budget
        }

    def _generate_milestones(self,
                            start_date: date,
                            end_date: date,
                            num_milestones: int) -> List[Dict]:
        """Generate milestone structure"""
        milestone_dates = generate_milestone_dates(start_date, end_date, num_milestones)

        # Calculate payment percentages
        percentages = self._generate_payment_percentages(num_milestones)

        milestone_names = [
            "Project Initiation",
            "Planning Complete",
            "Implementation Phase",
            "Testing Complete",
            "UAT Completion",
            "Go-Live",
            "Project Closure"
        ]

        milestones = []
        for i, (target_date, percentage) in enumerate(zip(milestone_dates, percentages)):
            name = milestone_names[i] if i < len(milestone_names) else f"Milestone {i+1}"

            milestones.append({
                'number': i + 1,
                'name': name,
                'description': f"{name} - Key project deliverables achieved",
                'target_date': target_date.isoformat(),
                'payment_percentage': percentage
            })

        return milestones

    def _generate_payment_percentages(self, num_milestones: int) -> List[float]:
        """Generate payment percentages that sum to 100%"""
        if num_milestones == 1:
            return [100.0]

        # Common patterns
        if num_milestones == 3:
            return [30.0, 50.0, 20.0]
        elif num_milestones == 4:
            return [25.0, 35.0, 30.0, 10.0]

        # Generate random but ensure sum is 100
        percentages = [random.uniform(10, 40) for _ in range(num_milestones)]
        total = sum(percentages)
        percentages = [round((p / total) * 100, 2) for p in percentages]

        # Adjust last one to ensure exact 100%
        percentages[-1] = round(100.0 - sum(percentages[:-1]), 2)

        return percentages

    def _construct_sow(self,
                       params: Dict,
                       services: List[Dict],
                       deliverables: List[Dict],
                       milestones: List[Dict]) -> SOWDocument:
        """Construct complete SOW document"""
        sow_id = generate_id("SOW")

        # Build all components
        metadata = SOWMetadata(
            sow_id=sow_id,
            is_synthetic=True
        )

        client_info = ClientInfo(
            name=params['client_name'],
            address=Address(
                street=fake.street_address(),
                city=fake.city(),
                postal_code=fake.postcode(),
                country="United Kingdom"
            ),
            industry=params['industry']
        )

        project_scope = ProjectScope(
            project_name=f"{params['project_type']} for {params['client_name']}",
            project_type=params['project_type'],
            services=[Service(**s) for s in services],
            deliverables=[Deliverable(**d) for d in deliverables],
            milestones=[Milestone(**{**m, 'target_date': date.fromisoformat(m['target_date'])})
                       for m in milestones]
        )

        timeline = Timeline(
            start_date=params['start_date'],
            end_date=params['end_date'],
            duration_months=params['duration_months']
        )

        financial_terms = FinancialTerms(
            total_budget=params['budget'],
            payment_terms=PaymentTerms.MILESTONE_BASED
        )

        legal_terms = LegalTerms()

        return SOWDocument(
            metadata=metadata,
            client_info=client_info,
            project_scope=project_scope,
            timeline=timeline,
            financial_terms=financial_terms,
            legal_terms=legal_terms
        )

    def _generate_quality_report(self, sows: List[SOWDocument], output_dir: Path):
        """Generate quality report for batch"""
        scores = [sow.metadata.quality_score for sow in sows if sow.metadata.quality_score]

        report = {
            'total_generated': len(sows),
            'average_score': sum(scores) / len(scores) if scores else 0,
            'min_score': min(scores) if scores else 0,
            'max_score': max(scores) if scores else 0,
            'score_distribution': {
                '90-100': sum(1 for s in scores if s >= 90),
                '80-90': sum(1 for s in scores if 80 <= s < 90),
                '70-80': sum(1 for s in scores if 70 <= s < 80),
                'below_70': sum(1 for s in scores if s < 70)
            },
            'by_strategy': self.stats['by_strategy'],
            'average_generation_time': sum(self.stats['generation_times']) / len(self.stats['generation_times'])
                                       if self.stats['generation_times'] else 0
        }

        save_json(report, output_dir / 'quality_report.json')
        logger.info(f"✓ Quality report saved: avg score {report['average_score']:.1f}/100")


def main():
    """Main entry point"""
    import argparse

    parser = argparse.ArgumentParser(description="Generate synthetic SOWs")
    parser.add_argument('--num-sows', type=int, default=10, help='Number of SOWs to generate')
    parser.add_argument('--strategies', nargs='+', default=['recombination', 'llm', 'parameter'])
    parser.add_argument('--quality-threshold', type=float, default=80.0)
    parser.add_argument('--batch-size', type=int, default=100)
    parser.add_argument('--output-dir', type=str, help='Output directory')
    parser.add_argument('--verbose', action='store_true')

    args = parser.parse_args()

    from src.config import setup_logging
    setup_logging()

    generator = SyntheticSOWGenerator()
    sows = generator.generate(
        num_sows=args.num_sows,
        strategies=args.strategies,
        quality_threshold=args.quality_threshold,
        batch_size=args.batch_size,
        output_dir=args.output_dir,
        verbose=args.verbose
    )

    print(f"\n✓ Generated {len(sows)} synthetic SOWs")


if __name__ == "__main__":
    main()
