"""
Data Models for SOW Generation System

This module defines all core data structures using Pydantic for validation,
type safety, and serialization. These models ensure data integrity throughout
the entire pipeline.
"""

from datetime import date, datetime
from typing import List, Dict, Optional, Any, Literal
from enum import Enum
from pydantic import BaseModel, Field, validator, root_validator
from decimal import Decimal


class IndustryType(str, Enum):
    """Supported industry verticals"""
    BANKING = "Banking"
    INSURANCE = "Insurance"
    HEALTHCARE = "Healthcare"
    RETAIL = "Retail"
    TELECOM = "Telecom"
    MANUFACTURING = "Manufacturing"
    ENERGY = "Energy"
    GOVERNMENT = "Government"
    OTHER = "Other"


class ProjectType(str, Enum):
    """Types of Oracle projects"""
    IMPLEMENTATION = "Implementation"
    INTEGRATION = "Integration"
    MIGRATION = "Migration"
    UPGRADE = "Upgrade"
    CUSTOM_DEVELOPMENT = "Custom Development"
    CONSULTING = "Consulting"
    MANAGED_SERVICES = "Managed Services"
    SUPPORT = "Support"


class PaymentTerms(str, Enum):
    """Standard payment terms"""
    NET_30 = "Net 30"
    NET_45 = "Net 45"
    NET_60 = "Net 60"
    MILESTONE_BASED = "Milestone Based"
    MONTHLY = "Monthly"


class GenerationStrategy(str, Enum):
    """SOW generation strategies"""
    RECOMBINATION = "recombination"
    LLM_BASED = "llm"
    PARAMETER_DRIVEN = "parameter"


# ============================================================================
# CLIENT INFORMATION MODELS
# ============================================================================

class Address(BaseModel):
    """Physical address structure"""
    street: str = Field(..., min_length=1)
    city: str = Field(..., min_length=1)
    state: Optional[str] = None
    postal_code: str = Field(..., min_length=1)
    country: str = Field(default="United Kingdom")


class ContactPerson(BaseModel):
    """Client contact information"""
    name: str = Field(..., min_length=1)
    title: str = Field(..., min_length=1)
    email: str = Field(..., pattern=r'^[\w\.-]+@[\w\.-]+\.\w+$')
    phone: str = Field(..., min_length=10)


class ClientInfo(BaseModel):
    """Complete client information"""
    name: str = Field(..., min_length=1, description="Client company name")
    address: Address
    industry: IndustryType
    contact_person: Optional[ContactPerson] = None
    company_registration: Optional[str] = None

    class Config:
        use_enum_values = True


# ============================================================================
# PROJECT SCOPE MODELS
# ============================================================================

class Service(BaseModel):
    """Individual service definition"""
    name: str = Field(..., min_length=1)
    description: str = Field(..., min_length=10)
    estimated_hours: Optional[int] = Field(None, ge=0)
    prerequisites: List[str] = Field(default_factory=list)

    @validator('estimated_hours')
    def validate_hours(cls, v):
        if v is not None and v > 10000:
            raise ValueError('Estimated hours seems unrealistically high')
        return v


class Deliverable(BaseModel):
    """Project deliverable specification"""
    name: str = Field(..., min_length=1)
    description: str = Field(..., min_length=10)
    delivery_date: Optional[date] = None
    acceptance_criteria: List[str] = Field(default_factory=list)
    related_services: List[str] = Field(default_factory=list)


class Milestone(BaseModel):
    """Project milestone definition"""
    number: int = Field(..., ge=1)
    name: str = Field(..., min_length=1)
    description: str = Field(..., min_length=10)
    target_date: date
    payment_percentage: float = Field(..., ge=0, le=100)
    deliverables: List[str] = Field(default_factory=list)
    dependencies: List[int] = Field(default_factory=list)

    @validator('target_date')
    def validate_date_not_past(cls, v):
        if v < date.today():
            raise ValueError('Milestone date cannot be in the past')
        return v


class ProjectScope(BaseModel):
    """Complete project scope definition"""
    project_name: str = Field(..., min_length=1)
    project_type: ProjectType
    services: List[Service] = Field(..., min_items=1)
    deliverables: List[Deliverable] = Field(..., min_items=1)
    milestones: List[Milestone] = Field(..., min_items=1)
    assumptions: List[str] = Field(default_factory=list)
    exclusions: List[str] = Field(default_factory=list)

    @root_validator
    def validate_consistency(cls, values):
        """Ensure services, deliverables, and milestones are consistent"""
        services = values.get('services', [])
        deliverables = values.get('deliverables', [])
        milestones = values.get('milestones', [])

        # Validate milestone payment percentages sum to 100
        if milestones:
            total_payment = sum(m.payment_percentage for m in milestones)
            if abs(total_payment - 100.0) > 0.01:
                raise ValueError(f'Milestone payment percentages must sum to 100%, got {total_payment}%')

        return values

    class Config:
        use_enum_values = True


# ============================================================================
# FINANCIAL MODELS
# ============================================================================

class CostItem(BaseModel):
    """Individual cost line item"""
    category: str = Field(..., min_length=1)
    description: str = Field(..., min_length=1)
    quantity: int = Field(..., ge=1)
    unit_price: Decimal = Field(..., ge=0)
    total_price: Decimal = Field(..., ge=0)

    @root_validator
    def calculate_total(cls, values):
        """Auto-calculate total price"""
        qty = values.get('quantity')
        unit = values.get('unit_price')
        if qty and unit:
            values['total_price'] = qty * unit
        return values


class FinancialTerms(BaseModel):
    """Financial terms and conditions"""
    total_budget: Decimal = Field(..., ge=0, description="Total project budget")
    currency: str = Field(default="GBP")
    payment_terms: PaymentTerms
    cost_breakdown: List[CostItem] = Field(default_factory=list)
    tax_rate: float = Field(default=0.20, ge=0, le=1)
    late_payment_fee: Optional[str] = None

    @validator('total_budget')
    def validate_budget(cls, v):
        if v < 1000:
            raise ValueError('Budget seems unrealistically low')
        if v > 100_000_000:
            raise ValueError('Budget seems unrealistically high')
        return v

    class Config:
        use_enum_values = True


# ============================================================================
# TIMELINE MODELS
# ============================================================================

class Timeline(BaseModel):
    """Project timeline definition"""
    start_date: date
    end_date: date
    duration_months: int = Field(..., ge=1)
    working_hours_per_week: int = Field(default=40, ge=1, le=168)

    @root_validator
    def validate_dates(cls, values):
        """Ensure dates are logical"""
        start = values.get('start_date')
        end = values.get('end_date')

        if start and end:
            if end <= start:
                raise ValueError('End date must be after start date')

            # Validate duration roughly matches date range
            months_diff = (end.year - start.year) * 12 + (end.month - start.month)
            duration = values.get('duration_months')
            if abs(months_diff - duration) > 1:
                raise ValueError(f'Duration mismatch: dates suggest {months_diff} months but duration is {duration}')

        return values


# ============================================================================
# COMPLETE SOW MODELS
# ============================================================================

class SOWMetadata(BaseModel):
    """Metadata for SOW document"""
    sow_id: str = Field(..., min_length=1)
    version: str = Field(default="1.0")
    created_date: datetime = Field(default_factory=datetime.now)
    last_modified: datetime = Field(default_factory=datetime.now)
    created_by: str = Field(default="SOW Generator AI")
    status: Literal["draft", "review", "approved", "signed"] = "draft"
    quality_score: Optional[float] = Field(None, ge=0, le=100)
    generation_strategy: Optional[GenerationStrategy] = None
    is_synthetic: bool = Field(default=False)


class LegalTerms(BaseModel):
    """Legal terms and conditions"""
    governing_law: str = Field(default="Laws of England and Wales")
    dispute_resolution: str = Field(default="Arbitration")
    confidentiality_terms: str = Field(default="Standard NDA applies")
    intellectual_property: str = Field(default="Client retains all IP rights")
    limitation_of_liability: Optional[str] = None
    termination_clause: Optional[str] = None
    force_majeure: bool = Field(default=True)


class SOWDocument(BaseModel):
    """Complete Statement of Work document"""
    metadata: SOWMetadata
    client_info: ClientInfo
    project_scope: ProjectScope
    timeline: Timeline
    financial_terms: FinancialTerms
    legal_terms: LegalTerms
    additional_notes: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary with all nested objects"""
        return self.dict(exclude_none=False)

    def to_json(self) -> str:
        """Convert to JSON string"""
        return self.json(indent=2, exclude_none=False)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'SOWDocument':
        """Create from dictionary"""
        return cls(**data)


# ============================================================================
# ANALYSIS MODELS
# ============================================================================

class ComponentType(str, Enum):
    """Types of extractable components"""
    CLIENT_INFO = "client_info"
    SERVICE = "service"
    DELIVERABLE = "deliverable"
    MILESTONE = "milestone"
    FINANCIAL = "financial"
    LEGAL = "legal"
    ASSUMPTION = "assumption"
    EXCLUSION = "exclusion"


class ExtractedComponent(BaseModel):
    """A component extracted from a real SOW"""
    component_type: ComponentType
    content: Dict[str, Any]
    source_document: str
    frequency: int = Field(default=1)
    variations: List[Dict[str, Any]] = Field(default_factory=list)


class DocumentPattern(BaseModel):
    """Structural pattern identified across documents"""
    pattern_name: str
    section_order: List[str]
    required_sections: List[str]
    optional_sections: List[str]
    common_phrases: List[str]
    format_rules: Dict[str, Any]


class MetaPattern(BaseModel):
    """Complete meta-pattern from analysis"""
    document_structure: DocumentPattern
    component_library: Dict[ComponentType, List[ExtractedComponent]]
    statistics: Dict[str, Any]
    version: str = Field(default="1.0")
    analysis_date: datetime = Field(default_factory=datetime.now)


# ============================================================================
# VALIDATION MODELS
# ============================================================================

class ValidationCheck(BaseModel):
    """Individual validation check result"""
    check_name: str
    passed: bool
    score: float = Field(..., ge=0, le=100)
    details: str
    recommendations: List[str] = Field(default_factory=list)


class QualityReport(BaseModel):
    """Complete quality validation report"""
    sow_id: str
    overall_score: float = Field(..., ge=0, le=100)
    passed: bool
    checks: List[ValidationCheck]
    timestamp: datetime = Field(default_factory=datetime.now)

    @root_validator
    def calculate_overall_score(cls, values):
        """Calculate weighted overall score"""
        checks = values.get('checks', [])
        if checks:
            # Weighted average of all checks
            weights = {
                'structural_completeness': 0.25,
                'internal_consistency': 0.25,
                'realism': 0.20,
                'language_quality': 0.15,
                'format_compliance': 0.15
            }

            total_score = sum(
                check.score * weights.get(check.check_name, 0.15)
                for check in checks
            )
            values['overall_score'] = round(total_score, 2)
            values['passed'] = total_score >= 80.0

        return values


# ============================================================================
# GENERATION REQUEST/RESPONSE MODELS
# ============================================================================

class GenerationRequest(BaseModel):
    """Request for SOW generation"""
    client_name: str = Field(..., min_length=1)
    client_address: Address
    industry: IndustryType
    project_type: ProjectType
    services: List[str] = Field(..., min_items=1)
    deliverables: List[str] = Field(..., min_items=1)
    start_date: date
    duration_months: int = Field(..., ge=1, le=60)
    budget: Decimal = Field(..., ge=1000)
    num_milestones: int = Field(..., ge=1, le=20)
    payment_terms: PaymentTerms
    additional_requirements: Optional[str] = None

    class Config:
        use_enum_values = True


class GenerationResponse(BaseModel):
    """Response from SOW generation"""
    success: bool
    sow_document: Optional[SOWDocument] = None
    error_message: Optional[str] = None
    generation_time_seconds: float
    quality_report: Optional[QualityReport] = None


# ============================================================================
# TRAINING DATA MODELS
# ============================================================================

class TrainingExample(BaseModel):
    """Single training example for fine-tuning"""
    messages: List[Dict[str, str]]
    metadata: Dict[str, Any] = Field(default_factory=dict)

    @validator('messages')
    def validate_messages(cls, v):
        """Ensure proper message format"""
        if len(v) != 2:
            raise ValueError('Training example must have exactly 2 messages (user + assistant)')
        if v[0]['role'] != 'user' or v[1]['role'] != 'assistant':
            raise ValueError('Messages must be [user, assistant] roles')
        return v


class TrainingDataset(BaseModel):
    """Complete training dataset"""
    examples: List[TrainingExample]
    total_tokens: int
    average_tokens_per_example: float
    split_type: Literal["train", "validation"]
    created_at: datetime = Field(default_factory=datetime.now)

    def save_jsonl(self, filepath: str):
        """Save dataset in JSONL format"""
        import json
        with open(filepath, 'w') as f:
            for example in self.examples:
                f.write(json.dumps(example.dict(exclude={'metadata'})) + '\n')


# ============================================================================
# CONFIGURATION MODELS
# ============================================================================

class GenerationConfig(BaseModel):
    """Configuration for SOW generation"""
    model_name: str = Field(default="claude-3-sonnet-20240229")
    max_tokens: int = Field(default=4096, ge=1000, le=100000)
    temperature: float = Field(default=0.7, ge=0, le=2)
    batch_size: int = Field(default=100, ge=1, le=1000)
    quality_threshold: float = Field(default=80.0, ge=0, le=100)
    max_retries: int = Field(default=3, ge=0, le=10)
    strategies: List[GenerationStrategy] = Field(
        default=[GenerationStrategy.RECOMBINATION, GenerationStrategy.LLM_BASED, GenerationStrategy.PARAMETER_DRIVEN]
    )
    strategy_weights: Dict[GenerationStrategy, float] = Field(
        default={
            GenerationStrategy.RECOMBINATION: 0.4,
            GenerationStrategy.LLM_BASED: 0.4,
            GenerationStrategy.PARAMETER_DRIVEN: 0.2
        }
    )


# ============================================================================
# UTILITY FUNCTIONS
# ============================================================================

def create_sample_sow() -> SOWDocument:
    """Create a sample SOW for testing"""
    return SOWDocument(
        metadata=SOWMetadata(
            sow_id="SOW-2025-001",
            version="1.0",
            status="draft"
        ),
        client_info=ClientInfo(
            name="Acme Corporation Ltd",
            address=Address(
                street="123 Business Park",
                city="London",
                postal_code="EC1A 1BB",
                country="United Kingdom"
            ),
            industry=IndustryType.BANKING
        ),
        project_scope=ProjectScope(
            project_name="Oracle Database Migration",
            project_type=ProjectType.MIGRATION,
            services=[
                Service(
                    name="Database Assessment",
                    description="Comprehensive assessment of existing database infrastructure",
                    estimated_hours=160
                ),
                Service(
                    name="Migration Planning",
                    description="Detailed migration strategy and execution plan",
                    estimated_hours=120
                )
            ],
            deliverables=[
                Deliverable(
                    name="Assessment Report",
                    description="Complete assessment of current state and migration recommendations"
                ),
                Deliverable(
                    name="Migration Plan",
                    description="Detailed step-by-step migration execution plan"
                )
            ],
            milestones=[
                Milestone(
                    number=1,
                    name="Assessment Complete",
                    description="Initial assessment and planning phase complete",
                    target_date=date(2025, 3, 31),
                    payment_percentage=30.0
                ),
                Milestone(
                    number=2,
                    name="Migration Execution",
                    description="Migration completed and tested",
                    target_date=date(2025, 6, 30),
                    payment_percentage=50.0
                ),
                Milestone(
                    number=3,
                    name="Project Closure",
                    description="Final handover and documentation",
                    target_date=date(2025, 7, 31),
                    payment_percentage=20.0
                )
            ]
        ),
        timeline=Timeline(
            start_date=date(2025, 1, 1),
            end_date=date(2025, 7, 31),
            duration_months=7
        ),
        financial_terms=FinancialTerms(
            total_budget=Decimal("250000.00"),
            currency="GBP",
            payment_terms=PaymentTerms.MILESTONE_BASED
        ),
        legal_terms=LegalTerms()
    )


if __name__ == "__main__":
    # Test model creation
    sample_sow = create_sample_sow()
    print("Sample SOW created successfully!")
    print(f"\nSOW ID: {sample_sow.metadata.sow_id}")
    print(f"Client: {sample_sow.client_info.name}")
    print(f"Project: {sample_sow.project_scope.project_name}")
    print(f"Budget: £{sample_sow.financial_terms.total_budget:,.2f}")
    print(f"\nValidation: PASSED ✓")
