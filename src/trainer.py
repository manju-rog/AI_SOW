"""
Training Data Preparation - Phase 3

Prepares synthetic and real SOWs for LLM fine-tuning by converting them
to the proper format (JSONL) with train/validation splits.
"""

import json
import random
import logging
from pathlib import Path
from typing import List, Dict, Any, Tuple, Optional
from collections import defaultdict

from src.models import SOWDocument, TrainingExample, TrainingDataset
from src.config import get_config
from src.utils import ensure_dir, save_json, chunk_list, ProgressTracker

logger = logging.getLogger(__name__)


class SOWTrainingDataPreparator:
    """
    Prepares SOW data for LLM fine-tuning

    Handles:
    - Data loading from multiple sources
    - Format conversion to JSONL
    - Train/validation splitting
    - Quality filtering
    - Token counting
    """

    def __init__(self):
        """Initialize data preparator"""
        self.config = get_config()
        self.training_examples: List[TrainingExample] = []
        self.statistics = defaultdict(int)

        logger.info("Initialized SOWTrainingDataPreparator")

    def prepare(self,
                real_sows_dir: Optional[str] = None,
                synthetic_sows_dir: Optional[str] = None,
                output_file: str = "training_data.jsonl",
                validation_split: float = 0.2,
                format_type: str = "claude",
                max_examples: Optional[int] = None) -> Tuple[str, str]:
        """
        Prepare training data

        Args:
            real_sows_dir: Directory with real SOW JSON files
            synthetic_sows_dir: Directory with synthetic SOW JSON files
            output_file: Base name for output files
            validation_split: Fraction for validation set (0-1)
            format_type: Format type ('claude' or 'openai')
            max_examples: Maximum examples to include (None = all)

        Returns:
            Tuple of (train_file_path, val_file_path)
        """
        logger.info("Starting training data preparation...")

        # Load SOWs
        sows = self._load_all_sows(real_sows_dir, synthetic_sows_dir)
        logger.info(f"Loaded {len(sows)} total SOWs")

        if max_examples and len(sows) > max_examples:
            sows = random.sample(sows, max_examples)
            logger.info(f"Sampled {max_examples} SOWs")

        # Convert to training examples
        self.training_examples = self._convert_to_training_examples(sows, format_type)
        logger.info(f"Created {len(self.training_examples)} training examples")

        # Split train/validation
        train_examples, val_examples = self._split_train_val(
            self.training_examples,
            validation_split
        )

        logger.info(f"Split: {len(train_examples)} train, {len(val_examples)} validation")

        # Save datasets
        output_path = self.config.paths.project_root
        train_file = output_path / f"train_{output_file}"
        val_file = output_path / f"validation_{output_file}"

        self._save_jsonl(train_examples, train_file, "train")
        self._save_jsonl(val_examples, val_file, "validation")

        # Generate statistics report
        self._generate_statistics_report(train_examples, val_examples, output_path)

        logger.info("✓ Training data preparation complete")

        return str(train_file), str(val_file)

    def _load_all_sows(self,
                       real_sows_dir: Optional[str],
                       synthetic_sows_dir: Optional[str]) -> List[SOWDocument]:
        """Load all SOW documents"""
        sows = []

        # Load real SOWs
        real_dir = Path(real_sows_dir) if real_sows_dir else self.config.paths.real_sows_dir
        if real_dir.exists():
            real_sows = self._load_sows_from_directory(real_dir)
            sows.extend(real_sows)
            logger.info(f"Loaded {len(real_sows)} real SOWs")
            self.statistics['real_sows'] = len(real_sows)

        # Load synthetic SOWs
        synthetic_dir = Path(synthetic_sows_dir) if synthetic_sows_dir else self.config.paths.synthetic_sows_dir
        if synthetic_dir.exists():
            synthetic_sows = self._load_sows_from_directory(synthetic_dir)
            sows.extend(synthetic_sows)
            logger.info(f"Loaded {len(synthetic_sows)} synthetic SOWs")
            self.statistics['synthetic_sows'] = len(synthetic_sows)

        return sows

    def _load_sows_from_directory(self, directory: Path) -> List[SOWDocument]:
        """Load SOW documents from directory"""
        sows = []
        json_files = list(directory.glob("*.json"))

        # Skip report files
        json_files = [f for f in json_files if not any(
            skip in f.name for skip in ['report', 'meta_pattern', 'component_library', 'analysis']
        )]

        for json_file in json_files:
            try:
                with open(json_file, 'r') as f:
                    data = json.load(f)

                sow = SOWDocument.from_dict(data)
                sows.append(sow)

            except Exception as e:
                logger.warning(f"Failed to load {json_file.name}: {e}")

        return sows

    def _convert_to_training_examples(self,
                                       sows: List[SOWDocument],
                                       format_type: str) -> List[TrainingExample]:
        """Convert SOW documents to training examples"""
        examples = []

        for sow in sows:
            # Create input (user prompt)
            user_message = self._create_input_prompt(sow)

            # Create output (assistant response)
            assistant_message = self._create_output_text(sow)

            # Format based on type
            if format_type.lower() == 'claude':
                messages = [
                    {"role": "user", "content": user_message},
                    {"role": "assistant", "content": assistant_message}
                ]
            elif format_type.lower() == 'openai':
                messages = [
                    {"role": "system", "content": "You are an expert SOW generator."},
                    {"role": "user", "content": user_message},
                    {"role": "assistant", "content": assistant_message}
                ]
            else:
                raise ValueError(f"Unknown format type: {format_type}")

            example = TrainingExample(
                messages=messages,
                metadata={
                    'sow_id': sow.metadata.sow_id,
                    'is_synthetic': sow.metadata.is_synthetic,
                    'industry': sow.client_info.industry,
                    'project_type': sow.project_scope.project_type
                }
            )

            examples.append(example)

        return examples

    def _create_input_prompt(self, sow: SOWDocument) -> str:
        """Create input prompt from SOW parameters"""
        prompt_parts = [
            "Generate a Statement of Work with the following details:",
            "",
            f"CLIENT INFORMATION:",
            f"- Company Name: {sow.client_info.name}",
            f"- Industry: {sow.client_info.industry}",
            f"- Address: {sow.client_info.address.city}, {sow.client_info.address.country}",
            "",
            f"PROJECT DETAILS:",
            f"- Project Type: {sow.project_scope.project_type}",
            f"- Project Name: {sow.project_scope.project_name}",
            "",
            f"SERVICES:",
        ]

        for i, service in enumerate(sow.project_scope.services, 1):
            prompt_parts.append(f"{i}. {service.name}")

        prompt_parts.extend([
            "",
            f"TIMELINE:",
            f"- Start Date: {sow.timeline.start_date.strftime('%d %B %Y')}",
            f"- Duration: {sow.timeline.duration_months} months",
            f"- End Date: {sow.timeline.end_date.strftime('%d %B %Y')}",
            "",
            f"FINANCIAL:",
            f"- Total Budget: {sow.financial_terms.currency} {float(sow.financial_terms.total_budget):,.2f}",
            f"- Payment Terms: {sow.financial_terms.payment_terms}",
            "",
            f"MILESTONES:",
            f"- Number of Milestones: {len(sow.project_scope.milestones)}",
            "",
            "Generate a complete, professional Statement of Work document."
        ])

        return "\n".join(prompt_parts)

    def _create_output_text(self, sow: SOWDocument) -> str:
        """Create output text (complete SOW document)"""
        sections = []

        # Header
        sections.append("=" * 70)
        sections.append("STATEMENT OF WORK")
        sections.append("=" * 70)
        sections.append("")

        # SOW ID and Version
        sections.append(f"SOW ID: {sow.metadata.sow_id}")
        sections.append(f"Version: {sow.metadata.version}")
        sections.append(f"Date: {sow.metadata.created_date.strftime('%d %B %Y')}")
        sections.append("")

        # Client Information
        sections.append("-" * 70)
        sections.append("1. CLIENT INFORMATION")
        sections.append("-" * 70)
        sections.append(f"Company Name: {sow.client_info.name}")
        sections.append(f"Industry: {sow.client_info.industry}")
        sections.append(f"Address: {sow.client_info.address.street}")
        sections.append(f"         {sow.client_info.address.city}, {sow.client_info.address.postal_code}")
        sections.append(f"         {sow.client_info.address.country}")
        sections.append("")

        # Project Overview
        sections.append("-" * 70)
        sections.append("2. PROJECT OVERVIEW")
        sections.append("-" * 70)
        sections.append(f"Project Name: {sow.project_scope.project_name}")
        sections.append(f"Project Type: {sow.project_scope.project_type}")
        sections.append("")

        # Scope of Services
        sections.append("-" * 70)
        sections.append("3. SCOPE OF SERVICES")
        sections.append("-" * 70)
        for i, service in enumerate(sow.project_scope.services, 1):
            sections.append(f"\n3.{i} {service.name}")
            sections.append(f"    {service.description}")
            if service.estimated_hours:
                sections.append(f"    Estimated Hours: {service.estimated_hours}")
        sections.append("")

        # Deliverables
        sections.append("-" * 70)
        sections.append("4. DELIVERABLES")
        sections.append("-" * 70)
        for i, deliverable in enumerate(sow.project_scope.deliverables, 1):
            sections.append(f"\n4.{i} {deliverable.name}")
            sections.append(f"    {deliverable.description}")
        sections.append("")

        # Project Timeline
        sections.append("-" * 70)
        sections.append("5. PROJECT TIMELINE")
        sections.append("-" * 70)
        sections.append(f"Start Date: {sow.timeline.start_date.strftime('%d %B %Y')}")
        sections.append(f"End Date: {sow.timeline.end_date.strftime('%d %B %Y')}")
        sections.append(f"Duration: {sow.timeline.duration_months} months")
        sections.append("")

        # Milestones
        sections.append("-" * 70)
        sections.append("6. PROJECT MILESTONES")
        sections.append("-" * 70)
        for milestone in sow.project_scope.milestones:
            sections.append(f"\nMilestone {milestone.number}: {milestone.name}")
            sections.append(f"  Description: {milestone.description}")
            sections.append(f"  Target Date: {milestone.target_date.strftime('%d %B %Y')}")
            sections.append(f"  Payment: {milestone.payment_percentage}%")
        sections.append("")

        # Financial Terms
        sections.append("-" * 70)
        sections.append("7. FINANCIAL TERMS")
        sections.append("-" * 70)
        sections.append(f"Total Project Value: {sow.financial_terms.currency} {float(sow.financial_terms.total_budget):,.2f}")
        sections.append(f"Payment Terms: {sow.financial_terms.payment_terms}")
        sections.append(f"Tax Rate: {sow.financial_terms.tax_rate * 100}%")
        sections.append("")

        # Legal Terms
        sections.append("-" * 70)
        sections.append("8. LEGAL TERMS AND CONDITIONS")
        sections.append("-" * 70)
        sections.append(f"Governing Law: {sow.legal_terms.governing_law}")
        sections.append(f"Dispute Resolution: {sow.legal_terms.dispute_resolution}")
        sections.append(f"Confidentiality: {sow.legal_terms.confidentiality_terms}")
        sections.append(f"Intellectual Property: {sow.legal_terms.intellectual_property}")
        sections.append("")

        sections.append("=" * 70)
        sections.append("END OF STATEMENT OF WORK")
        sections.append("=" * 70)

        return "\n".join(sections)

    def _split_train_val(self,
                         examples: List[TrainingExample],
                         validation_split: float) -> Tuple[List[TrainingExample], List[TrainingExample]]:
        """Split examples into train and validation sets"""
        # Shuffle
        examples_copy = examples.copy()
        random.shuffle(examples_copy)

        # Calculate split point
        val_size = int(len(examples_copy) * validation_split)

        # Split
        val_examples = examples_copy[:val_size]
        train_examples = examples_copy[val_size:]

        return train_examples, val_examples

    def _save_jsonl(self, examples: List[TrainingExample], filepath: Path, split_type: str):
        """Save examples in JSONL format"""
        with open(filepath, 'w', encoding='utf-8') as f:
            for example in examples:
                # Write each example as a single JSON line
                json_line = json.dumps(example.dict(exclude={'metadata'}), ensure_ascii=False)
                f.write(json_line + '\n')

        logger.info(f"✓ Saved {len(examples)} examples to {filepath.name}")

    def _generate_statistics_report(self,
                                    train_examples: List[TrainingExample],
                                    val_examples: List[TrainingExample],
                                    output_dir: Path):
        """Generate statistics report"""
        total_examples = len(train_examples) + len(val_examples)

        # Calculate approximate token counts (rough estimate: 1 token ≈ 4 chars)
        def estimate_tokens(examples: List[TrainingExample]) -> int:
            total_chars = 0
            for example in examples:
                for message in example.messages:
                    total_chars += len(message['content'])
            return total_chars // 4

        train_tokens = estimate_tokens(train_examples)
        val_tokens = estimate_tokens(val_examples)
        total_tokens = train_tokens + val_tokens

        report = {
            'summary': {
                'total_examples': total_examples,
                'train_examples': len(train_examples),
                'validation_examples': len(val_examples),
                'validation_split': len(val_examples) / total_examples if total_examples > 0 else 0
            },
            'tokens': {
                'total_estimated_tokens': total_tokens,
                'train_tokens': train_tokens,
                'validation_tokens': val_tokens,
                'average_tokens_per_example': total_tokens // total_examples if total_examples > 0 else 0
            },
            'sources': {
                'real_sows': self.statistics.get('real_sows', 0),
                'synthetic_sows': self.statistics.get('synthetic_sows', 0)
            }
        }

        # Save report
        report_file = output_dir / "training_data_report.json"
        save_json(report, report_file)

        logger.info("✓ Training data statistics:")
        logger.info(f"  Total examples: {total_examples}")
        logger.info(f"  Train: {len(train_examples)}, Validation: {len(val_examples)}")
        logger.info(f"  Estimated tokens: {total_tokens:,}")


def main():
    """Main entry point"""
    import argparse

    parser = argparse.ArgumentParser(description="Prepare SOW training data")
    parser.add_argument('--real-sows', type=str, help='Directory with real SOWs')
    parser.add_argument('--synthetic-sows', type=str, help='Directory with synthetic SOWs')
    parser.add_argument('--output', type=str, default='training_data.jsonl', help='Output file base name')
    parser.add_argument('--split', type=float, default=0.2, help='Validation split (0-1)')
    parser.add_argument('--format', type=str, default='claude', choices=['claude', 'openai'])
    parser.add_argument('--max-examples', type=int, help='Maximum examples to include')

    args = parser.parse_args()

    from src.config import setup_logging
    setup_logging()

    preparator = SOWTrainingDataPreparator()
    train_file, val_file = preparator.prepare(
        real_sows_dir=args.real_sows,
        synthetic_sows_dir=args.synthetic_sows,
        output_file=args.output,
        validation_split=args.split,
        format_type=args.format,
        max_examples=args.max_examples
    )

    print(f"\n✓ Training data prepared:")
    print(f"  Train: {train_file}")
    print(f"  Validation: {val_file}")


if __name__ == "__main__":
    main()
