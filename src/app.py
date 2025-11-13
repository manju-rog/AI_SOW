"""
SOW Generator Web Application - Phase 4

Streamlit web interface for generating Statement of Work documents.
Provides user-friendly form for input and generates professional SOWs
with Word/PDF export capabilities.
"""

import streamlit as st
import json
import logging
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from io import BytesIO

# Document generation
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_PARAGRAPH_ALIGNMENT

from src.models import (
    SOWDocument, IndustryType, ProjectType, PaymentTerms,
    GenerationRequest
)
from src.generator import SyntheticSOWGenerator
from src.validator import SOWValidator
from src.config import get_config, setup_logging
from src.utils import format_currency, format_date_range, generate_id

# Setup logging
setup_logging()
logger = logging.getLogger(__name__)

# Page configuration
st.set_page_config(
    page_title="AI-Powered SOW Generator",
    page_icon="📄",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        color: #1f77b4;
        text-align: center;
        margin-bottom: 2rem;
    }
    .sub-header {
        font-size: 1.5rem;
        color: #2c3e50;
        margin-top: 2rem;
        margin-bottom: 1rem;
    }
    .success-box {
        padding: 1rem;
        border-radius: 0.5rem;
        background-color: #d4edda;
        border: 1px solid #c3e6cb;
        color: #155724;
    }
    .warning-box {
        padding: 1rem;
        border-radius: 0.5rem;
        background-color: #fff3cd;
        border: 1px solid #ffeaa7;
        color: #856404;
    }
    .info-box {
        padding: 1rem;
        border-radius: 0.5rem;
        background-color: #d1ecf1;
        border: 1px solid #bee5eb;
        color: #0c5460;
    }
</style>
""", unsafe_allow_html=True)


# ============================================================================
# SESSION STATE INITIALIZATION
# ============================================================================

def init_session_state():
    """Initialize session state variables"""
    if 'generated_sow' not in st.session_state:
        st.session_state.generated_sow = None
    if 'generation_count' not in st.session_state:
        st.session_state.generation_count = 0
    if 'generator' not in st.session_state:
        st.session_state.generator = None
    if 'validator' not in st.session_state:
        st.session_state.validator = SOWValidator()


# ============================================================================
# SOW GENERATION FUNCTIONS
# ============================================================================

@st.cache_resource
def get_generator():
    """Get or create generator instance"""
    try:
        config = get_config()
        analysis_dir = config.paths.analysis_dir

        meta_pattern_path = analysis_dir / "meta_pattern.json"
        component_library_path = analysis_dir / "component_library.json"

        generator = SyntheticSOWGenerator(
            meta_pattern_path=str(meta_pattern_path) if meta_pattern_path.exists() else None,
            component_library_path=str(component_library_path) if component_library_path.exists() else None
        )

        return generator

    except Exception as e:
        logger.error(f"Failed to initialize generator: {e}")
        st.error(f"Failed to initialize generator: {e}")
        return None


def generate_sow_from_form(form_data: dict) -> SOWDocument:
    """Generate SOW from form data"""
    generator = get_generator()

    if not generator:
        st.error("Generator not available")
        return None

    # Use generator's internal method with form data
    params = {
        'client_name': form_data['client_name'],
        'industry': form_data['industry'],
        'project_type': form_data['project_type'],
        'duration_months': form_data['duration_months'],
        'start_date': form_data['start_date'],
        'end_date': form_data['end_date'],
        'budget': Decimal(str(form_data['budget']))
    }

    # Manually create services
    services = []
    for service_name in form_data['services']:
        if service_name.strip():
            services.append({
                'name': service_name.strip(),
                'description': f"Professional {service_name.strip().lower()} services",
                'estimated_hours': 160
            })

    # Manually create deliverables
    deliverables = []
    for deliverable_name in form_data['deliverables']:
        if deliverable_name.strip():
            deliverables.append({
                'name': deliverable_name.strip(),
                'description': f"Complete {deliverable_name.strip().lower()}"
            })

    # Generate milestones
    milestones = generator._generate_milestones(
        params['start_date'],
        params['end_date'],
        form_data['num_milestones']
    )

    # Construct SOW
    sow = generator._construct_sow(params, services, deliverables, milestones)

    return sow


# ============================================================================
# DOCUMENT EXPORT FUNCTIONS
# ============================================================================

def create_word_document(sow: SOWDocument) -> BytesIO:
    """Create Word document from SOW"""
    doc = Document()

    # Set document margins
    sections = doc.sections
    for section in sections:
        section.top_margin = Inches(1)
        section.bottom_margin = Inches(1)
        section.left_margin = Inches(1)
        section.right_margin = Inches(1)

    # Title
    title = doc.add_heading('STATEMENT OF WORK', 0)
    title.alignment = WD_PARAGRAPH_ALIGNMENT.CENTER

    # SOW ID and Version
    doc.add_paragraph(f"SOW ID: {sow.metadata.sow_id}")
    doc.add_paragraph(f"Version: {sow.metadata.version}")
    doc.add_paragraph(f"Date: {sow.metadata.created_date.strftime('%d %B %Y')}")
    doc.add_paragraph()

    # Client Information
    doc.add_heading('1. CLIENT INFORMATION', 1)
    doc.add_paragraph(f"Company Name: {sow.client_info.name}")
    doc.add_paragraph(f"Industry: {sow.client_info.industry}")
    doc.add_paragraph(f"Address: {sow.client_info.address.street}")
    doc.add_paragraph(f"         {sow.client_info.address.city}, {sow.client_info.address.postal_code}")
    doc.add_paragraph(f"         {sow.client_info.address.country}")
    doc.add_paragraph()

    # Project Overview
    doc.add_heading('2. PROJECT OVERVIEW', 1)
    doc.add_paragraph(f"Project Name: {sow.project_scope.project_name}")
    doc.add_paragraph(f"Project Type: {sow.project_scope.project_type}")
    doc.add_paragraph()

    # Scope of Services
    doc.add_heading('3. SCOPE OF SERVICES', 1)
    for i, service in enumerate(sow.project_scope.services, 1):
        doc.add_heading(f'3.{i} {service.name}', 2)
        doc.add_paragraph(service.description)
        if service.estimated_hours:
            doc.add_paragraph(f"Estimated Hours: {service.estimated_hours}")
    doc.add_paragraph()

    # Deliverables
    doc.add_heading('4. DELIVERABLES', 1)
    for i, deliverable in enumerate(sow.project_scope.deliverables, 1):
        doc.add_heading(f'4.{i} {deliverable.name}', 2)
        doc.add_paragraph(deliverable.description)
    doc.add_paragraph()

    # Timeline
    doc.add_heading('5. PROJECT TIMELINE', 1)
    doc.add_paragraph(f"Start Date: {sow.timeline.start_date.strftime('%d %B %Y')}")
    doc.add_paragraph(f"End Date: {sow.timeline.end_date.strftime('%d %B %Y')}")
    doc.add_paragraph(f"Duration: {sow.timeline.duration_months} months")
    doc.add_paragraph()

    # Milestones
    doc.add_heading('6. PROJECT MILESTONES', 1)
    for milestone in sow.project_scope.milestones:
        doc.add_heading(f'Milestone {milestone.number}: {milestone.name}', 2)
        doc.add_paragraph(f"Description: {milestone.description}")
        doc.add_paragraph(f"Target Date: {milestone.target_date.strftime('%d %B %Y')}")
        doc.add_paragraph(f"Payment: {milestone.payment_percentage}%")
    doc.add_paragraph()

    # Financial Terms
    doc.add_heading('7. FINANCIAL TERMS', 1)
    doc.add_paragraph(f"Total Project Value: {format_currency(sow.financial_terms.total_budget, sow.financial_terms.currency)}")
    doc.add_paragraph(f"Payment Terms: {sow.financial_terms.payment_terms}")
    doc.add_paragraph(f"Tax Rate: {sow.financial_terms.tax_rate * 100}%")
    doc.add_paragraph()

    # Legal Terms
    doc.add_heading('8. LEGAL TERMS AND CONDITIONS', 1)
    doc.add_paragraph(f"Governing Law: {sow.legal_terms.governing_law}")
    doc.add_paragraph(f"Dispute Resolution: {sow.legal_terms.dispute_resolution}")
    doc.add_paragraph(f"Confidentiality: {sow.legal_terms.confidentiality_terms}")
    doc.add_paragraph(f"Intellectual Property: {sow.legal_terms.intellectual_property}")
    doc.add_paragraph()

    # Save to BytesIO
    buffer = BytesIO()
    doc.save(buffer)
    buffer.seek(0)

    return buffer


def create_json_export(sow: SOWDocument) -> str:
    """Create JSON export of SOW"""
    return sow.to_json()


# ============================================================================
# UI COMPONENTS
# ============================================================================

def render_header():
    """Render application header"""
    st.markdown('<div class="main-header">📄 AI-Powered SOW Generator</div>', unsafe_allow_html=True)
    st.markdown("---")


def render_sidebar():
    """Render sidebar with information"""
    with st.sidebar:
        st.header("ℹ️ About")
        st.write("""
        This application generates professional Statement of Work documents
        using AI and pattern analysis from real SOWs.

        **Features:**
        - Intelligent form inputs
        - Real-time validation
        - Word document export
        - Quality scoring
        - Multiple templates
        """)

        st.header("📊 Statistics")
        config = get_config()

        # Count available SOWs
        synthetic_dir = config.paths.synthetic_sows_dir
        if synthetic_dir.exists():
            num_synthetic = len(list(synthetic_dir.glob("*.json")))
            st.metric("Synthetic SOWs Available", f"{num_synthetic:,}")

        st.metric("Generated This Session", st.session_state.generation_count)

        st.markdown("---")

        st.header("⚙️ Settings")
        st.write("Quality threshold for generation:")
        quality_threshold = st.slider("Minimum Quality Score", 70, 95, 80)

        return quality_threshold


def render_input_form():
    """Render main input form"""
    st.markdown('<div class="sub-header">Project Details</div>', unsafe_allow_html=True)

    with st.form("sow_generation_form"):
        col1, col2 = st.columns(2)

        with col1:
            st.subheader("Client Information")
            client_name = st.text_input("Client Company Name *", placeholder="e.g., Acme Corporation Ltd")

            industry = st.selectbox(
                "Industry *",
                options=[ind.value for ind in IndustryType],
                index=0
            )

            st.subheader("Project Configuration")
            project_type = st.selectbox(
                "Project Type *",
                options=[pt.value for pt in ProjectType],
                index=0
            )

            duration_months = st.slider("Duration (months) *", 1, 24, 6)

        with col2:
            st.subheader("Timeline")
            start_date = st.date_input(
                "Start Date *",
                value=date.today() + timedelta(days=30),
                min_value=date.today()
            )

            end_date = start_date + timedelta(days=duration_months * 30)
            st.info(f"Calculated End Date: {end_date.strftime('%d %B %Y')}")

            st.subheader("Financial")
            budget = st.number_input(
                "Total Budget (£) *",
                min_value=1000,
                max_value=100000000,
                value=250000,
                step=10000
            )

            payment_terms = st.selectbox(
                "Payment Terms *",
                options=[pt.value for pt in PaymentTerms],
                index=0
            )

        # Services (multi-line)
        st.subheader("Services")
        services_input = st.text_area(
            "Enter services (one per line) *",
            placeholder="Oracle Database Implementation\nData Migration Services\nSystem Integration",
            height=100
        )

        # Deliverables (multi-line)
        st.subheader("Deliverables")
        deliverables_input = st.text_area(
            "Enter deliverables (one per line) *",
            placeholder="Technical Documentation\nImplementation Plan\nTraining Materials",
            height=100
        )

        # Milestones
        col1, col2 = st.columns(2)
        with col1:
            num_milestones = st.slider("Number of Milestones *", 1, 10, 4)

        # Submit button
        st.markdown("---")
        submitted = st.form_submit_button("🚀 Generate SOW", use_container_width=True)

        if submitted:
            # Validate inputs
            if not client_name or not services_input or not deliverables_input:
                st.error("Please fill in all required fields marked with *")
                return None

            # Parse services and deliverables
            services = [s.strip() for s in services_input.split('\n') if s.strip()]
            deliverables = [d.strip() for d in deliverables_input.split('\n') if d.strip()]

            if not services or not deliverables:
                st.error("Please provide at least one service and one deliverable")
                return None

            # Return form data
            return {
                'client_name': client_name,
                'industry': industry,
                'project_type': project_type,
                'duration_months': duration_months,
                'start_date': start_date,
                'end_date': end_date,
                'budget': budget,
                'payment_terms': payment_terms,
                'services': services,
                'deliverables': deliverables,
                'num_milestones': num_milestones
            }

        return None


def render_sow_preview(sow: SOWDocument):
    """Render SOW preview"""
    st.markdown('<div class="sub-header">📄 Generated SOW</div>', unsafe_allow_html=True)

    # Quality score
    if sow.metadata.quality_score:
        score = sow.metadata.quality_score
        if score >= 90:
            st.success(f"Quality Score: {score:.1f}/100 - Excellent ✓")
        elif score >= 80:
            st.success(f"Quality Score: {score:.1f}/100 - Good ✓")
        else:
            st.warning(f"Quality Score: {score:.1f}/100 - Acceptable")

    # Tabs for different views
    tab1, tab2, tab3 = st.tabs(["📄 Preview", "📋 Summary", "🔍 Details"])

    with tab1:
        # Full preview
        st.markdown(f"### {sow.metadata.sow_id}")
        st.markdown(f"**Version:** {sow.metadata.version}")
        st.markdown(f"**Date:** {sow.metadata.created_date.strftime('%d %B %Y')}")
        st.markdown("---")

        st.markdown("### 1. CLIENT INFORMATION")
        st.write(f"**Company:** {sow.client_info.name}")
        st.write(f"**Industry:** {sow.client_info.industry}")
        st.write(f"**Address:** {sow.client_info.address.city}, {sow.client_info.address.country}")
        st.markdown("---")

        st.markdown("### 2. PROJECT OVERVIEW")
        st.write(f"**Name:** {sow.project_scope.project_name}")
        st.write(f"**Type:** {sow.project_scope.project_type}")
        st.markdown("---")

        st.markdown("### 3. SERVICES")
        for i, service in enumerate(sow.project_scope.services, 1):
            st.write(f"**{i}. {service.name}**")
            st.write(service.description)
        st.markdown("---")

        st.markdown("### 4. DELIVERABLES")
        for i, deliverable in enumerate(sow.project_scope.deliverables, 1):
            st.write(f"**{i}. {deliverable.name}**")
            st.write(deliverable.description)
        st.markdown("---")

        st.markdown("### 5. TIMELINE")
        st.write(f"**Duration:** {sow.timeline.duration_months} months")
        st.write(f"**Start:** {sow.timeline.start_date.strftime('%d %B %Y')}")
        st.write(f"**End:** {sow.timeline.end_date.strftime('%d %B %Y')}")
        st.markdown("---")

        st.markdown("### 6. MILESTONES")
        for milestone in sow.project_scope.milestones:
            st.write(f"**Milestone {milestone.number}: {milestone.name}**")
            st.write(f"- Date: {milestone.target_date.strftime('%d %B %Y')}")
            st.write(f"- Payment: {milestone.payment_percentage}%")
        st.markdown("---")

        st.markdown("### 7. FINANCIAL TERMS")
        st.write(f"**Total Budget:** {format_currency(sow.financial_terms.total_budget, sow.financial_terms.currency)}")
        st.write(f"**Payment Terms:** {sow.financial_terms.payment_terms}")

    with tab2:
        # Quick summary
        col1, col2, col3 = st.columns(3)

        with col1:
            st.metric("Services", len(sow.project_scope.services))
            st.metric("Deliverables", len(sow.project_scope.deliverables))

        with col2:
            st.metric("Duration", f"{sow.timeline.duration_months} months")
            st.metric("Milestones", len(sow.project_scope.milestones))

        with col3:
            st.metric("Budget", format_currency(sow.financial_terms.total_budget, sow.financial_terms.currency))

    with tab3:
        # Full JSON
        st.json(json.loads(sow.to_json()))


def render_export_buttons(sow: SOWDocument):
    """Render export buttons"""
    st.markdown("### Export Options")

    col1, col2, col3 = st.columns(3)

    with col1:
        # Word export
        word_doc = create_word_document(sow)
        st.download_button(
            label="📥 Download Word (.docx)",
            data=word_doc,
            file_name=f"{sow.metadata.sow_id}.docx",
            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            use_container_width=True
        )

    with col2:
        # JSON export
        json_data = create_json_export(sow)
        st.download_button(
            label="📥 Download JSON",
            data=json_data,
            file_name=f"{sow.metadata.sow_id}.json",
            mime="application/json",
            use_container_width=True
        )

    with col3:
        # Regenerate button
        if st.button("🔄 Generate New SOW", use_container_width=True):
            st.session_state.generated_sow = None
            st.rerun()


# ============================================================================
# MAIN APPLICATION
# ============================================================================

def main():
    """Main application"""
    init_session_state()

    # Render UI
    render_header()
    quality_threshold = render_sidebar()

    # Check if SOW is already generated
    if st.session_state.generated_sow:
        render_sow_preview(st.session_state.generated_sow)
        render_export_buttons(st.session_state.generated_sow)
    else:
        # Show form
        form_data = render_input_form()

        if form_data:
            # Generate SOW
            with st.spinner("Generating SOW... This may take 10-30 seconds..."):
                try:
                    sow = generate_sow_from_form(form_data)

                    if sow:
                        # Validate
                        validator = st.session_state.validator
                        report = validator.validate(sow)

                        sow.metadata.quality_score = report.overall_score

                        if report.overall_score >= quality_threshold:
                            st.session_state.generated_sow = sow
                            st.session_state.generation_count += 1
                            st.success("SOW generated successfully!")
                            st.rerun()
                        else:
                            st.warning(f"Generated SOW quality score ({report.overall_score:.1f}) below threshold ({quality_threshold}). Regenerating...")
                            # Could retry here
                            st.error("Please try again or adjust quality threshold in sidebar.")

                except Exception as e:
                    st.error(f"Error generating SOW: {e}")
                    logger.error(f"Generation error: {e}", exc_info=True)


if __name__ == "__main__":
    main()
