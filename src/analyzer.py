"""
SOW Analyzer - Phase 1: Pattern Extraction

This module analyzes real SOW documents to extract patterns, structure,
and reusable components. It processes PDF files and creates a comprehensive
meta-pattern library for synthetic generation.
"""

import re
import json
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional, Set, Tuple
from collections import Counter, defaultdict
from datetime import datetime

try:
    import pdfplumber
    PDF_AVAILABLE = True
except ImportError:
    PDF_AVAILABLE = False
    logging.warning("pdfplumber not available, using fallback PDF processing")

import PyPDF2
from src.config import get_config
from src.utils import (
    clean_text, extract_sections, extract_monetary_value,
    safe_filename, ensure_dir, save_json, ProgressTracker
)
from src.models import (
    ComponentType, ExtractedComponent, DocumentPattern,
    MetaPattern, IndustryType, ProjectType
)

logger = logging.getLogger(__name__)


class SOWAnalyzer:
    """
    Analyzes SOW documents to extract patterns and components

    This class handles:
    - PDF text extraction
    - Structure identification
    - Component extraction
    - Pattern recognition
    - Statistical analysis
    """

    def __init__(self, input_dir: Optional[str] = None, output_dir: Optional[str] = None, verbose: bool = True):
        """
        Initialize SOW Analyzer

        Args:
            input_dir: Directory containing PDF files
            output_dir: Directory for output files
            verbose: Enable verbose logging
        """
        self.config = get_config()
        self.input_dir = Path(input_dir) if input_dir else self.config.paths.real_sows_dir
        self.output_dir = Path(output_dir) if output_dir else self.config.paths.analysis_dir
        self.verbose = verbose

        ensure_dir(self.output_dir)

        # Storage for analysis results
        self.documents: List[Dict[str, Any]] = []
        self.components: Dict[ComponentType, List[ExtractedComponent]] = defaultdict(list)
        self.patterns: Dict[str, Any] = {}
        self.statistics: Dict[str, Any] = {}

        logger.info(f"Initialized SOWAnalyzer: input={self.input_dir}, output={self.output_dir}")

    def analyze(self) -> Dict[str, Any]:
        """
        Main analysis pipeline

        Returns:
            Complete analysis results
        """
        logger.info("Starting SOW analysis...")

        try:
            # Step 1: Load and extract PDFs
            self._load_pdfs()

            # Step 2: Extract structure patterns
            self._extract_structure_patterns()

            # Step 3: Extract components
            self._extract_components()

            # Step 4: Identify common patterns
            self._identify_patterns()

            # Step 5: Calculate statistics
            self._calculate_statistics()

            # Step 6: Build meta-pattern
            meta_pattern = self._build_meta_pattern()

            logger.info("✓ Analysis completed successfully")

            return {
                'meta_pattern': meta_pattern,
                'components': self.components,
                'statistics': self.statistics
            }

        except Exception as e:
            logger.error(f"Analysis failed: {e}")
            raise

    def _load_pdfs(self):
        """Load and extract text from PDF files"""
        pdf_files = list(self.input_dir.glob("*.pdf"))

        if not pdf_files:
            logger.warning(f"No PDF files found in {self.input_dir}")
            logger.info("Creating sample data structure for demonstration...")
            self._create_sample_data()
            return

        logger.info(f"Found {len(pdf_files)} PDF files")
        progress = ProgressTracker(len(pdf_files), "Extracting PDFs") if self.verbose else None

        for pdf_file in pdf_files:
            try:
                text = self._extract_pdf_text(pdf_file)
                self.documents.append({
                    'filename': pdf_file.name,
                    'filepath': str(pdf_file),
                    'text': text,
                    'length': len(text),
                    'extracted_at': datetime.now().isoformat()
                })

                if progress:
                    progress.update()

            except Exception as e:
                logger.error(f"Failed to extract {pdf_file.name}: {e}")

        if progress:
            progress.finish()

        logger.info(f"Successfully extracted {len(self.documents)} documents")

    def _extract_pdf_text(self, pdf_path: Path) -> str:
        """
        Extract text from PDF file

        Args:
            pdf_path: Path to PDF file

        Returns:
            Extracted text
        """
        text = ""

        # Try pdfplumber first (better extraction)
        if PDF_AVAILABLE:
            try:
                with pdfplumber.open(pdf_path) as pdf:
                    for page in pdf.pages:
                        page_text = page.extract_text()
                        if page_text:
                            text += page_text + "\n"
                return clean_text(text)
            except Exception as e:
                logger.warning(f"pdfplumber failed for {pdf_path.name}, trying PyPDF2: {e}")

        # Fallback to PyPDF2
        try:
            with open(pdf_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)
                for page in pdf_reader.pages:
                    page_text = page.extract_text()
                    if page_text:
                        text += page_text + "\n"
        except Exception as e:
            logger.error(f"PyPDF2 also failed for {pdf_path.name}: {e}")
            raise

        return clean_text(text)

    def _extract_structure_patterns(self):
        """Extract document structure patterns"""
        logger.info("Extracting structure patterns...")

        section_patterns = []
        section_orders = []

        for doc in self.documents:
            sections = extract_sections(doc['text'])
            section_names = list(sections.keys())

            section_patterns.append(sections)
            section_orders.append(section_names)

        # Find common section names
        all_sections = [section for order in section_orders for section in order]
        section_frequency = Counter(all_sections)

        # Determine required vs optional sections (threshold: appears in >70% of docs)
        threshold = len(self.documents) * 0.7
        required_sections = [section for section, count in section_frequency.items() if count >= threshold]
        optional_sections = [section for section, count in section_frequency.items() if count < threshold]

        # Find most common section order
        most_common_order = max(section_orders, key=lambda x: section_orders.count(x))

        self.patterns['document_structure'] = {
            'common_section_order': most_common_order,
            'required_sections': required_sections,
            'optional_sections': optional_sections,
            'section_frequency': dict(section_frequency)
        }

        logger.info(f"Identified {len(required_sections)} required sections and {len(optional_sections)} optional sections")

    def _extract_components(self):
        """Extract reusable components from documents"""
        logger.info("Extracting reusable components...")

        for doc in self.documents:
            text = doc['text']

            # Extract client information patterns
            self._extract_client_patterns(text, doc['filename'])

            # Extract service patterns
            self._extract_service_patterns(text, doc['filename'])

            # Extract deliverable patterns
            self._extract_deliverable_patterns(text, doc['filename'])

            # Extract milestone patterns
            self._extract_milestone_patterns(text, doc['filename'])

            # Extract financial patterns
            self._extract_financial_patterns(text, doc['filename'])

            # Extract legal clauses
            self._extract_legal_patterns(text, doc['filename'])

        logger.info(f"Extracted {sum(len(comps) for comps in self.components.values())} total components")

    def _extract_client_patterns(self, text: str, source: str):
        """Extract client information patterns"""
        # Look for company names (typically appear early in document)
        company_pattern = r'(?:Client|Company):\s*([A-Z][A-Za-z\s&]+(?:Ltd|Limited|Inc|Corp|Corporation|PLC)?)'
        matches = re.findall(company_pattern, text)

        for match in matches[:3]:  # First 3 matches likely to be relevant
            self.components[ComponentType.CLIENT_INFO].append(
                ExtractedComponent(
                    component_type=ComponentType.CLIENT_INFO,
                    content={'name': match.strip()},
                    source_document=source
                )
            )

    def _extract_service_patterns(self, text: str, source: str):
        """Extract service description patterns"""
        # Look for services section
        service_indicators = [
            r'(?:Services?|Scope of Work)[\s:]+([^\.]+)',
            r'(?:Oracle|Database|Cloud|Implementation)\s+([A-Za-z\s]+(?:Service|Implementation|Migration|Upgrade))'
        ]

        for pattern in service_indicators:
            matches = re.findall(pattern, text, re.IGNORECASE)
            for match in matches[:10]:  # Limit to prevent over-extraction
                if len(match) > 10:  # Filter out noise
                    self.components[ComponentType.SERVICE].append(
                        ExtractedComponent(
                            component_type=ComponentType.SERVICE,
                            content={'description': match.strip()},
                            source_document=source
                        )
                    )

    def _extract_deliverable_patterns(self, text: str, source: str):
        """Extract deliverable patterns"""
        # Look for deliverables
        deliverable_pattern = r'(?:Deliverable|Output)[\s:]*(?:\d+[\.)]?\s*)?([A-Z][^\.]+(?:Report|Document|Plan|System|Application))'
        matches = re.findall(deliverable_pattern, text)

        for match in matches:
            self.components[ComponentType.DELIVERABLE].append(
                ExtractedComponent(
                    component_type=ComponentType.DELIVERABLE,
                    content={'name': match.strip()},
                    source_document=source
                )
            )

    def _extract_milestone_patterns(self, text: str, source: str):
        """Extract milestone patterns"""
        # Look for milestones
        milestone_pattern = r'(?:Milestone|Phase)\s+(\d+)[\s:]+(.*?)(?:\n|\.)'
        matches = re.findall(milestone_pattern, text)

        for number, description in matches:
            self.components[ComponentType.MILESTONE].append(
                ExtractedComponent(
                    component_type=ComponentType.MILESTONE,
                    content={
                        'number': int(number),
                        'description': description.strip()
                    },
                    source_document=source
                )
            )

    def _extract_financial_patterns(self, text: str, source: str):
        """Extract financial patterns"""
        # Look for monetary values
        money_pattern = r'[£$€]\s*[\d,]+(?:\.\d{2})?'
        matches = re.findall(money_pattern, text)

        for match in matches:
            value = extract_monetary_value(match)
            if value and value > 1000:  # Filter small amounts
                self.components[ComponentType.FINANCIAL].append(
                    ExtractedComponent(
                        component_type=ComponentType.FINANCIAL,
                        content={'amount': str(value), 'original_text': match},
                        source_document=source
                    )
                )

    def _extract_legal_patterns(self, text: str, source: str):
        """Extract legal clause patterns"""
        legal_keywords = [
            'confidentiality', 'liability', 'indemnity', 'termination',
            'intellectual property', 'warranty', 'governing law', 'dispute resolution'
        ]

        for keyword in legal_keywords:
            # Find sentences containing legal keywords
            pattern = rf'([^\.]*{keyword}[^\.]*\.)'
            matches = re.findall(pattern, text, re.IGNORECASE)

            for match in matches[:2]:  # Limit to prevent duplication
                self.components[ComponentType.LEGAL].append(
                    ExtractedComponent(
                        component_type=ComponentType.LEGAL,
                        content={'clause': match.strip(), 'type': keyword},
                        source_document=source
                    )
                )

    def _identify_patterns(self):
        """Identify common patterns across components"""
        logger.info("Identifying common patterns...")

        # Identify common phrases
        all_text = " ".join([doc['text'] for doc in self.documents])
        words = all_text.lower().split()

        # Find common bigrams and trigrams
        bigrams = [f"{words[i]} {words[i+1]}" for i in range(len(words)-1)]
        trigrams = [f"{words[i]} {words[i+1]} {words[i+2]}" for i in range(len(words)-2)]

        bigram_freq = Counter(bigrams)
        trigram_freq = Counter(trigrams)

        # Filter for meaningful phrases (appear in >30% of documents)
        threshold = len(self.documents) * 0.3

        common_phrases = []
        for phrase, count in bigram_freq.most_common(50):
            if count >= threshold and len(phrase) > 10:
                common_phrases.append(phrase)

        for phrase, count in trigram_freq.most_common(30):
            if count >= threshold and len(phrase) > 15:
                common_phrases.append(phrase)

        self.patterns['common_phrases'] = common_phrases[:100]

        # Identify format patterns
        self.patterns['format_rules'] = {
            'typical_length': sum(doc['length'] for doc in self.documents) // len(self.documents) if self.documents else 5000,
            'has_table_of_contents': self._check_toc_presence(),
            'uses_numbered_sections': self._check_numbered_sections(),
            'currency_symbol': self._identify_currency()
        }

    def _check_toc_presence(self) -> bool:
        """Check if documents typically have table of contents"""
        toc_indicators = ['table of contents', 'contents:', 'index']
        count = 0

        for doc in self.documents:
            text_lower = doc['text'].lower()
            if any(indicator in text_lower[:1000] for indicator in toc_indicators):
                count += 1

        return count > len(self.documents) * 0.5

    def _check_numbered_sections(self) -> bool:
        """Check if documents use numbered sections"""
        numbered_pattern = r'^\d+\.[\d.]*\s+[A-Z]'
        count = 0

        for doc in self.documents:
            if re.search(numbered_pattern, doc['text'], re.MULTILINE):
                count += 1

        return count > len(self.documents) * 0.5

    def _identify_currency(self) -> str:
        """Identify most common currency symbol"""
        currencies = {'£': 0, '$': 0, '€': 0}

        for doc in self.documents:
            for symbol in currencies:
                currencies[symbol] += doc['text'].count(symbol)

        return max(currencies, key=currencies.get)

    def _calculate_statistics(self):
        """Calculate statistical analysis"""
        logger.info("Calculating statistics...")

        self.statistics = {
            'total_documents': len(self.documents),
            'average_length': sum(doc['length'] for doc in self.documents) // len(self.documents) if self.documents else 0,
            'total_components': sum(len(comps) for comps in self.components.values()),
            'components_by_type': {
                comp_type.value: len(comps)
                for comp_type, comps in self.components.items()
            },
            'analysis_date': datetime.now().isoformat(),
            'unique_services': len(set(
                comp.content.get('description', '') for comp in self.components.get(ComponentType.SERVICE, [])
            )),
            'unique_deliverables': len(set(
                comp.content.get('name', '') for comp in self.components.get(ComponentType.DELIVERABLE, [])
            ))
        }

    def _build_meta_pattern(self) -> MetaPattern:
        """Build comprehensive meta-pattern"""
        logger.info("Building meta-pattern...")

        document_pattern = DocumentPattern(
            pattern_name="Oracle SOW Standard Pattern",
            section_order=self.patterns.get('document_structure', {}).get('common_section_order', []),
            required_sections=self.patterns.get('document_structure', {}).get('required_sections', []),
            optional_sections=self.patterns.get('document_structure', {}).get('optional_sections', []),
            common_phrases=self.patterns.get('common_phrases', []),
            format_rules=self.patterns.get('format_rules', {})
        )

        meta_pattern = MetaPattern(
            document_structure=document_pattern,
            component_library=dict(self.components),
            statistics=self.statistics
        )

        return meta_pattern

    def _create_sample_data(self):
        """Create sample data structure when no PDFs available"""
        logger.info("Creating sample data structure...")

        # Create sample document
        sample_doc = {
            'filename': 'sample_sow.pdf',
            'filepath': 'sample',
            'text': self._generate_sample_sow_text(),
            'length': 5000,
            'extracted_at': datetime.now().isoformat()
        }

        self.documents.append(sample_doc)

        # Add sample components
        self._populate_sample_components()

    def _generate_sample_sow_text(self) -> str:
        """Generate sample SOW text"""
        return """
        STATEMENT OF WORK

        Client: Acme Corporation Limited
        Project: Oracle Database Migration and Upgrade

        1. PROJECT OVERVIEW
        This Statement of Work outlines the Oracle Database Migration services to be provided.

        2. SCOPE OF SERVICES
        - Database Assessment and Analysis
        - Migration Planning and Strategy
        - Oracle Database Implementation
        - Data Migration and Validation
        - Performance Tuning and Optimization

        3. DELIVERABLES
        Deliverable 1: Assessment Report
        Deliverable 2: Migration Plan Document
        Deliverable 3: Migrated Database System
        Deliverable 4: User Documentation
        Deliverable 5: Training Materials

        4. PROJECT MILESTONES
        Milestone 1: Assessment Complete - 30%
        Milestone 2: Migration Execution - 50%
        Milestone 3: Testing and Validation - 15%
        Milestone 4: Go-Live and Closure - 5%

        5. FINANCIAL TERMS
        Total Project Value: £250,000
        Payment Terms: Net 30 days

        6. LEGAL TERMS
        Confidentiality: All project information is confidential.
        Liability: Limited to contract value.
        Intellectual Property: Client retains all IP rights.
        """

    def _populate_sample_components(self):
        """Populate sample components for demonstration"""
        # Sample services
        sample_services = [
            "Database Assessment and Analysis",
            "Migration Planning and Strategy",
            "Oracle Database Implementation",
            "Data Migration and Validation",
            "Performance Tuning and Optimization",
            "Cloud Migration Services",
            "Integration Services",
            "System Upgrade Services"
        ]

        for service in sample_services:
            self.components[ComponentType.SERVICE].append(
                ExtractedComponent(
                    component_type=ComponentType.SERVICE,
                    content={'description': service},
                    source_document='sample'
                )
            )

        # Sample deliverables
        sample_deliverables = [
            "Assessment Report",
            "Migration Plan Document",
            "Technical Documentation",
            "User Training Materials",
            "System Configuration Guide"
        ]

        for deliverable in sample_deliverables:
            self.components[ComponentType.DELIVERABLE].append(
                ExtractedComponent(
                    component_type=ComponentType.DELIVERABLE,
                    content={'name': deliverable},
                    source_document='sample'
                )
            )

    def save_results(self, output_dir: Optional[str] = None):
        """
        Save analysis results to files

        Args:
            output_dir: Output directory (uses default if None)
        """
        output_path = Path(output_dir) if output_dir else self.output_dir
        ensure_dir(output_path)

        logger.info(f"Saving results to {output_path}")

        # Save meta-pattern
        meta_pattern_file = output_path / "meta_pattern.json"
        save_json(self._build_meta_pattern().dict(), meta_pattern_file)
        logger.info(f"✓ Saved meta_pattern.json")

        # Save component library
        component_library_file = output_path / "component_library.json"
        component_data = {
            comp_type.value: [comp.dict() for comp in comps]
            for comp_type, comps in self.components.items()
        }
        save_json(component_data, component_library_file)
        logger.info(f"✓ Saved component_library.json")

        # Save analysis report
        analysis_report_file = output_path / "analysis_report.json"
        save_json({
            'statistics': self.statistics,
            'patterns': self.patterns,
            'documents_analyzed': len(self.documents)
        }, analysis_report_file)
        logger.info(f"✓ Saved analysis_report.json")

        logger.info("✓ All results saved successfully")


def main():
    """Main entry point for analyzer"""
    import argparse

    parser = argparse.ArgumentParser(description="Analyze SOW documents")
    parser.add_argument('--input-dir', type=str, help='Input directory with PDF files')
    parser.add_argument('--output-dir', type=str, help='Output directory')
    parser.add_argument('--verbose', action='store_true', help='Verbose output')

    args = parser.parse_args()

    # Setup logging
    from src.config import setup_logging
    setup_logging()

    # Run analysis
    analyzer = SOWAnalyzer(
        input_dir=args.input_dir,
        output_dir=args.output_dir,
        verbose=args.verbose
    )

    results = analyzer.analyze()
    analyzer.save_results()

    print("\n" + "="*60)
    print("ANALYSIS COMPLETE")
    print("="*60)
    print(f"Documents analyzed: {results['statistics']['total_documents']}")
    print(f"Components extracted: {results['statistics']['total_components']}")
    print(f"Output directory: {analyzer.output_dir}")
    print("="*60)


if __name__ == "__main__":
    main()
