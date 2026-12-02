from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, HttpUrl, model_validator

PostType = Literal["news", "education", "analysis"]
PostCategory = Literal["Supply Chain", "Logistics", "Procurement", "Operations Excellence", "News"]
PostStatus = Literal["draft", "published"]
BrainStatus = Literal["pending", "approved", "rejected", "published"]


class RAGIngestionErrorType(str, Enum):
    validation = "validation"
    transient = "transient"
    embedding = "embedding"
    database = "database"
    unknown = "unknown"


class RAGRetryInfo(BaseModel):
    retryable: bool
    attempt: int = Field(ge=1)
    max_attempts: int = Field(ge=1)


class RAGCorrelationId(BaseModel):
    correlation_id: UUID


class RAGIngestionError(BaseModel):
    error_type: RAGIngestionErrorType
    message: str
    retry: RAGRetryInfo
    correlation: RAGCorrelationId


class RAGSearchErrorType(str, Enum):
    query = "query"
    embedding = "embedding"
    search = "search"
    ranking = "ranking"
    unknown = "unknown"


class RAGSearchFallbackInfo(BaseModel):
    used: bool
    strategy: str | None = None


class RAGErrorRateMetrics(BaseModel):
    operation: str
    errors: int = Field(ge=0)
    alert_threshold: int = Field(ge=1)
    alert_triggered: bool


class RAGMetricByType(BaseModel):
    error_type: str
    errors: int = Field(ge=0)
    rate: float = Field(ge=0)


class RAGTimeSeriesPoint(BaseModel):
    timestamp: datetime
    errors: int = Field(ge=0)


class RAGAlertThresholdStatus(BaseModel):
    threshold: int = Field(ge=1)
    errors: int = Field(ge=0)
    triggered: bool


class RAGMetrics(BaseModel):
    hours: int = Field(ge=1)
    total_errors: int = Field(ge=0)
    error_rate: float = Field(ge=0)
    by_type: list[RAGMetricByType]
    time_series: list[RAGTimeSeriesPoint]
    alert: RAGAlertThresholdStatus


class RAGAlertType(str, Enum):
    error_threshold = "error_threshold"
    error_rate = "error_rate"


class RAGAlertSeverity(str, Enum):
    info = "info"
    warning = "warning"
    critical = "critical"


class RAGNotificationChannel(str, Enum):
    in_app = "in_app"
    log = "log"


class RAGNotificationChannelConfig(BaseModel):
    channel: RAGNotificationChannel
    enabled: bool = True


class RAGAlertConfig(BaseModel):
    threshold: int = Field(ge=1, le=100000)
    channels: list[RAGNotificationChannelConfig] = Field(default_factory=lambda: [
        RAGNotificationChannelConfig(channel=RAGNotificationChannel.in_app)
    ])


class RAGAlert(BaseModel):
    alert_id: UUID
    alert_type: RAGAlertType
    severity: RAGAlertSeverity
    message: str
    created_at: datetime
    errors: int = Field(ge=0)
    threshold: int = Field(ge=1)
    channels: list[RAGNotificationChannelConfig]
    dispatch: str


class RAGChunkStatus(str, Enum):
    pending = "pending"
    processing = "processing"
    completed = "completed"
    failed = "failed"
    recovered = "recovered"


class RAGRecoveryMetadata(BaseModel):
    retryable: bool
    attempts: int = Field(ge=1)
    max_attempts: int = Field(ge=1)
    message: str | None = None


class RAGBatchFileProgress(BaseModel):
    file_name: str
    status: RAGChunkStatus
    chunks: int = Field(ge=0)
    error: str | None = None
    recovery: RAGRecoveryMetadata | None = None


class RAGBatchIngestionProgress(BaseModel):
    batch_id: UUID
    total_files: int = Field(ge=0)
    completed_files: int = Field(ge=0)
    failed_files: int = Field(ge=0)
    total_chunks: int = Field(ge=0)
    files: list[RAGBatchFileProgress]


class RAGSearchFilters(BaseModel):
    source_type: str | None = Field(default=None, max_length=50)
    min_score: float = Field(default=0, ge=0, le=1)


class RAGSearchSort(str, Enum):
    relevance = "relevance"
    newest = "newest"
    title = "title"


class RAGSearchPagination(BaseModel):
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=6, ge=1, le=50)


class RAGRelevanceScore(BaseModel):
    score: float = Field(ge=0, le=1)
    rank: int = Field(ge=1)


class RAGSearchQuery(BaseModel):
    query: str = Field(min_length=3, max_length=2000)
    filters: RAGSearchFilters = Field(default_factory=RAGSearchFilters)
    sort: RAGSearchSort = RAGSearchSort.relevance
    pagination: RAGSearchPagination = Field(default_factory=RAGSearchPagination)


class RAGSearchError(BaseModel):
    error_type: RAGSearchErrorType
    message: str
    retry: RAGRetryInfo
    correlation: RAGCorrelationId
    fallback: RAGSearchFallbackInfo


class RAGFeedback(BaseModel):
    query_id: str = Field(min_length=1, max_length=200)
    rating: int = Field(ge=1, le=5)
    helpful: bool
    comment: str | None = Field(default=None, max_length=1000)
    variant: str = Field(default="control", min_length=1, max_length=50)


class RAGABTestConfig(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    control: str = Field(min_length=1, max_length=50)
    treatment: str = Field(min_length=1, max_length=50)
    enabled: bool = False


class RAGQualityMetrics(BaseModel):
    feedback_count: int = Field(ge=0)
    average_rating: float = Field(ge=0, le=5)
    helpful_rate: float = Field(ge=0, le=1)
    by_variant: dict[str, dict[str, float | int]]
    ab_test: RAGABTestConfig
    report: str

class PostBase(BaseModel):
    title: str = Field(min_length=3, max_length=255)
    slug: str = Field(min_length=3, max_length=255, pattern=r"^[a-z0-9\-_]+$")
    type: PostType = "news"
    category: PostCategory = "Supply Chain"
    excerpt: str = Field(default="", max_length=500)
    content_html: str = Field(min_length=20)
    image_url: str | None = Field(default=None, max_length=1000)
    source_url: HttpUrl | None = None
    is_published: bool = False
    status: PostStatus = "draft"


class PostCreate(PostBase):
    pass


class PostUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=255)
    type: PostType | None = None
    category: PostCategory | None = None
    excerpt: str | None = Field(default=None, max_length=500)
    content_html: str | None = Field(default=None, min_length=20)
    image_url: str | None = Field(default=None, max_length=1000)
    source_url: HttpUrl | None = None
    is_published: bool | None = None
    status: PostStatus | None = None


class PostOut(PostBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    published_at: datetime | None
    created_at: datetime
    updated_at: datetime


class ContactCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    company: str | None = Field(default=None, max_length=160)
    message: str = Field(min_length=10, max_length=5000)


class ContactOut(ContactCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime


class SubscriberCreate(BaseModel):
    email: EmailStr


class SubscriberOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    is_active: bool
    created_at: datetime


class NewsletterSendRequest(BaseModel):
    subject: str = Field(min_length=3, max_length=255)
    body_html: str = Field(min_length=10)
    test_mode: bool = False


class NewsletterSendResponse(BaseModel):
    status: str
    recipients: int
    task_ids: list[str]
    test_mode: bool


class DataDeletionRequest(BaseModel):
    subject_email: EmailStr
    confirmation: str = Field(min_length=1, max_length=320)


class LoginRequest(BaseModel):
    username: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=4, max_length=200)


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str


class DashboardMetricOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    key: str
    title: str
    value: str
    display_order: int
    updated_at: datetime


class DashboardMetricUpdate(BaseModel):
    title: str = Field(min_length=3, max_length=160)
    value: str = Field(min_length=1, max_length=80)


FreeAIModelChoice = Literal["free-auto", "gemini-free", "openrouter-free", "cloudflare-free", "groq-free", "cohere-free"]


class AISettingOut(BaseModel):
    selected_model: FreeAIModelChoice


class AISettingUpdate(BaseModel):
    selected_model: FreeAIModelChoice


class UploadOut(BaseModel):
    url: str


class BulkImportRecord(BaseModel):
    title: str = Field(min_length=3, max_length=255)
    category: PostCategory = "Supply Chain"
    excerpt: str = Field(default="", max_length=500)
    content_html: str = Field(default="<p>Draft imported from calendar file.</p>", min_length=10)
    slug: str | None = Field(default=None, max_length=255)


class BulkImportRequest(BaseModel):
    records: list[BulkImportRecord] = Field(min_length=1, max_length=200)


class BulkImportOut(BaseModel):
    imported: int
    slugs: list[str]


class IntelligenceSourceCreate(BaseModel):
    title: str = Field(min_length=3, max_length=255)
    url: str | None = Field(default=None, max_length=1000)
    source_type: Literal["manual", "url", "rss", "file"] = "manual"
    category: PostCategory = "Supply Chain"
    trust_level: Literal["standard", "verified", "high"] = "standard"
    notes: str = Field(default="", max_length=8000)


class IntelligenceSourceOut(IntelligenceSourceCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    updated_at: datetime


class AgentRunRequest(BaseModel):
    message: str = Field(min_length=8, max_length=4000)
    source_ids: list[int] = Field(default_factory=list, max_length=12)


class AgentStepOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    run_id: int
    step_order: int
    agent: str
    message: str
    status: str = "completed"
    provider: str | None = None
    model: str | None = None
    token_usage: int | None = None
    output_json: str = "{}"
    error: str | None = None
    created_at: datetime


class AiMemoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    # Brain items can use internal/editorial categories that are broader than public post taxonomy.
    category: str
    source_title: str
    source_url: str | None
    prompt: str
    content: str
    summary: str
    status: BrainStatus
    is_public: bool
    post_slug: str | None
    confidence_score: float = 0.0
    hallucination_score: float = 0.0
    created_at: datetime
    updated_at: datetime


class AgentRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    objective: str
    model: str
    status: str
    retry_count: int = 0
    final_memory_id: int | None
    steps: list[AgentStepOut] = []
    memory: AiMemoryOut | None = None
    created_at: datetime
    updated_at: datetime


class AgentRunsPage(BaseModel):
    items: list[AgentRunOut]
    total: int
    limit: int
    offset: int
    has_more: bool


class AgentFeedbackRequest(BaseModel):
    run_id: int
    rating: Literal["positive", "negative"]


class AgentFeedbackOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    run_id: int
    rating: str
    created_at: datetime


class BrainPublishRequest(BaseModel):
    publish_now: bool = False


class SourceFetchRequest(BaseModel):
    feed_url: str = Field(min_length=8, max_length=1000)
    category: PostCategory = "Supply Chain"
    trust_level: Literal["standard", "verified", "high"] = "standard"
    limit: int = Field(default=5, ge=1, le=20)


class SourceFetchOut(BaseModel):
    imported: int
    skipped: int


class CliDraftImport(BaseModel):
    title: str = Field(min_length=3, max_length=255)
    content_markdown: str = Field(min_length=10)
    source_url: str | None = Field(default=None, max_length=1000)
    slug: str | None = Field(default=None, max_length=255)
    category: PostCategory = "Supply Chain"
    ai_model: str = Field(default="cli", max_length=80)


class FeedSourceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    url: str
    title: str
    category: PostCategory = "Supply Chain"
    trust_level: Literal["standard", "verified", "high"] = "standard"
    is_active: bool = True
    last_scrape_at: datetime | None = None
    last_scrape_status: str = "idle"
    scrape_count: int = 0
    created_at: datetime
    updated_at: datetime


class AnalyticsDataOut(BaseModel):
    date: str
    agent_runs: int
    pending_approvals: int
    published_posts: int
    sources_added: int


# Logistics Estimator Schemas
LengthUnit = Literal["cm", "m", "inch"]
WeightUnit = Literal["kg", "lb"]


class VehicleTypeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    length_cm: float
    width_cm: float
    height_cm: float
    max_weight_kg: float
    description: str | None = None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class VehicleTypeCreate(BaseModel):
    id: str = Field(min_length=2, max_length=50)
    name: str = Field(min_length=2, max_length=100)
    length_cm: float = Field(gt=0)
    width_cm: float = Field(gt=0)
    height_cm: float = Field(gt=0)
    max_weight_kg: float = Field(gt=0)
    description: str | None = Field(default=None, max_length=500)


class CartonDimensions(BaseModel):
    length: float = Field(gt=0)
    width: float = Field(gt=0)
    height: float = Field(gt=0)
    weight: float = Field(gt=0)
    quantity: int = Field(gt=0)
    length_unit: LengthUnit = "cm"
    weight_unit: WeightUnit = "kg"


class EstimationRequest(BaseModel):
    carton: CartonDimensions
    vehicle_id: str = Field(min_length=2, max_length=50)
    custom_vehicle: VehicleTypeCreate | None = None
    save_estimate: bool = False
    notes: str | None = Field(default=None, max_length=1000)


class EstimationResultOut(BaseModel):
    capacity_percent: float
    weight_percent: float
    can_fit_by_volume: bool
    can_fit_by_weight: bool
    total_estimates: int
    total_volume_cm3: float
    total_weight_kg: float
    vehicle_volume_cm3: float
    details: dict


class LogisticsEstimateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    vehicle_id: str
    carton_length_cm: float
    carton_width_cm: float
    carton_height_cm: float
    carton_weight_kg: float
    quantity: int
    vehicle_length_cm: float
    vehicle_width_cm: float
    vehicle_height_cm: float
    vehicle_max_weight_kg: float
    estimated_capacity_percent: float
    estimated_weight_percent: float
    can_fit_by_volume: bool
    can_fit_by_weight: bool
    total_estimates: int
    total_volume_cm3: float
    total_weight_kg: float
    vehicle_volume_cm3: float
    notes: str | None = None
    created_at: datetime


class EstimationHistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    estimate_id: int
    user_email: str | None = None
    action: str
    json_metadata: str | None = None
    created_at: datetime


# AI Chat System Schemas
class ChatMessageBase(BaseModel):
    role: Literal["user", "agent", "system"] = "user"
    content: str = Field(min_length=1, max_length=10000)


class ChatMessageCreate(ChatMessageBase):
    session_id: int | None = None  # If None, will create new session


class ChatMessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    session_id: int
    role: Literal["user", "agent", "system"]
    content: str
    agent_id: str | None = None
    model_used: str | None = None
    tokens_used: int | None = None
    cost_estimate: Decimal | None = None
    created_at: datetime


class ChatSessionCreate(BaseModel):
    title: str | None = Field(default=None, max_length=255)
    agent_id: str | None = Field(default=None, max_length=100)
    context: dict | None = None


class ChatSessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    session_id: str
    user_email: str | None = None
    title: str
    agent_id: str | None = None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class ChatQueryRequest(BaseModel):
    query: str = Field(min_length=1, max_length=4000)
    context: list[ChatMessageBase] = Field(default_factory=list)
    session_id: str | None = Field(default=None, max_length=64)
    agent_id: str | None = Field(default=None, max_length=100)


class ChatOwnershipTransfer(BaseModel):
    new_owner_id: str = Field(min_length=1, max_length=255)


class ChatSessionRestoreOut(BaseModel):
    session: ChatSessionOut
    messages: list[ChatMessageOut]


class ChatQueryResponse(BaseModel):
    response: str
    agent_id: str
    session_id: str
    message_id: int
    model_used: str


# Controller System Schemas
class ControllerBase(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    trigger_type: str = Field(min_length=2, max_length=100)
    enabled: bool = True
    config: str | None = None  # JSON string


class ControllerCreate(ControllerBase):
    id: str = Field(min_length=2, max_length=100)


class ControllerUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=255)
    trigger_type: str | None = Field(default=None, min_length=2, max_length=100)
    enabled: bool | None = None
    config: str | None = None  # JSON string


class ControllerOut(ControllerBase):
    model_config = ConfigDict(from_attributes=True)

    id: str
    last_execution: datetime | None = None
    success_count: int
    failure_count: int
    created_at: datetime
    updated_at: datetime


# Email Templates System Schemas
class EmailTemplateBase(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    subject: str = Field(min_length=2, max_length=500)
    template_html: str = Field(min_length=10)
    is_active: bool = True
    description: str | None = Field(default=None, max_length=1000)


class EmailTemplateCreate(EmailTemplateBase):
    id: str = Field(min_length=2, max_length=100)


class EmailTemplateUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=255)
    subject: str | None = Field(default=None, min_length=2, max_length=500)
    template_html: str | None = Field(default=None, min_length=10)
    is_active: bool | None = None
    description: str | None = Field(default=None, max_length=1000)


class EmailTemplateOut(EmailTemplateBase):
    model_config = ConfigDict(from_attributes=True)

    id: str
    created_at: datetime
    updated_at: datetime


# Content Submissions System Schemas
class ContentSubmissionBase(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    phone: str | None = Field(default=None, max_length=50)
    subject: str = Field(min_length=2, max_length=500)
    message: str = Field(min_length=10)
    status: str = Field(default="pending", max_length=50)


class ContentSubmissionCreate(ContentSubmissionBase):
    id: str = Field(min_length=2, max_length=100)


class ContentSubmissionUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=100)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=50)
    subject: str | None = Field(default=None, min_length=2, max_length=500)
    message: str | None = Field(default=None, min_length=10)
    status: str | None = Field(default=None, max_length=50)
    read_at: datetime | None = None


class ContentSubmissionOut(ContentSubmissionBase):
    model_config = ConfigDict(from_attributes=True)

    id: str
    read_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


WorkflowNodeType = Literal["task", "approval", "notification"]
WorkflowRunStatus = Literal["queued", "running", "waiting_approval", "completed", "failed"]


class WorkflowNode(BaseModel):
    id: str = Field(min_length=1, max_length=80, pattern=r"^[A-Za-z0-9_-]+$")
    type: WorkflowNodeType = "task"
    name: str = Field(min_length=1, max_length=120)
    depends_on: list[str] = Field(default_factory=list)
    retry_count: int = Field(default=0, ge=0, le=5)
    timeout_seconds: int = Field(default=30, ge=1, le=3600)
    config: dict[str, Any] = Field(default_factory=dict)


class WorkflowState(BaseModel):
    status: WorkflowRunStatus
    current_node: str | None = None
    completed_nodes: list[str] = Field(default_factory=list)
    error: str | None = None
    approval_node: str | None = None


class WorkflowStorageCreate(BaseModel):
    id: str = Field(min_length=1, max_length=80, pattern=r"^[A-Za-z0-9_-]+$")
    name: str = Field(min_length=1, max_length=120)
    nodes: list[WorkflowNode] = Field(min_length=1, max_length=50)

    @model_validator(mode="after")
    def validate_topology_and_conditions(self) -> "WorkflowStorageCreate":
        """Reject invalid graphs before they can be stored or queued.

        Conditions are intentionally small and local: a node may inspect a
        value written earlier by ``set_metadata``.  This keeps branching
        deterministic and does not require a third-party automation service.
        """
        node_ids = [node.id for node in self.nodes]
        if len(node_ids) != len(set(node_ids)):
            raise ValueError("workflow node IDs must be unique")

        index = {node.id: node for node in self.nodes}
        for node in self.nodes:
            if len(node.depends_on) != len(set(node.depends_on)):
                raise ValueError(f"node '{node.id}' has duplicate dependencies")
            for dependency in node.depends_on:
                if dependency == node.id:
                    raise ValueError(f"node '{node.id}' cannot depend on itself")
                if dependency not in index:
                    raise ValueError(f"node '{node.id}' depends on missing node '{dependency}'")

            condition = node.config.get("condition")
            if condition is None:
                continue
            if not isinstance(condition, dict):
                raise ValueError(f"node '{node.id}' config.condition must be an object")
            key = str(condition.get("key", "")).strip()
            operator = str(condition.get("operator", "equals")).strip().lower()
            if not key:
                raise ValueError(f"node '{node.id}' condition requires a metadata key")
            if operator not in {"equals", "not_equals", "exists", "not_exists"}:
                raise ValueError(f"node '{node.id}' has unsupported condition operator '{operator}'")
            if operator in {"equals", "not_equals"} and "value" not in condition:
                raise ValueError(f"node '{node.id}' condition operator '{operator}' requires a value")

        visiting: set[str] = set()
        visited: set[str] = set()

        def visit(node_id: str) -> None:
            if node_id in visited:
                return
            if node_id in visiting:
                raise ValueError(f"workflow dependency cycle detected at node '{node_id}'")
            visiting.add(node_id)
            for dependency in index[node_id].depends_on:
                visit(dependency)
            visiting.remove(node_id)
            visited.add(node_id)

        for node_id in node_ids:
            visit(node_id)
        return self


class WorkflowStorageOut(WorkflowStorageCreate):
    created_at: datetime
    updated_at: datetime


class WorkflowRunRequest(BaseModel):
    workflow_id: str = Field(min_length=1, max_length=80)
    priority: int = Field(default=1, ge=-100, le=100)
    delay_seconds: int = Field(default=0, ge=0, le=31536000)


class WorkflowRunOut(BaseModel):
    run_id: str
    workflow_id: str
    state: WorkflowState


class WorkflowTelemetryEvent(BaseModel):
    event: Literal["workflow.status"]
    run_id: str
    workflow_id: str
    state: WorkflowState


class WorkflowNodeSchema(BaseModel):
    id: str = Field(min_length=1, max_length=80, pattern=r"^[A-Za-z0-9_-]+$")
    type: WorkflowNodeType = "task"
    name: str = Field(min_length=1, max_length=120)
    depends_on: list[str] = Field(default_factory=list)
    retry_count: int = Field(default=0, ge=0, le=5)
    timeout_seconds: int = Field(default=30, ge=1, le=3600)


class WorkflowSchema(BaseModel):
    id: str = Field(min_length=1, max_length=80, pattern=r"^[A-Za-z0-9_-]+$")
    name: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=500)
    nodes: list[WorkflowNodeSchema] = Field(default_factory=list)
    created_at: datetime | None = None
    updated_at: datetime | None = None


class WorkflowRunSchema(BaseModel):
    id: str = Field(min_length=1, max_length=80)
    workflow_id: str = Field(min_length=1, max_length=80)
    status: WorkflowRunStatus = "queued"
    current_node: str | None = None
    completed_nodes: list[str] = Field(default_factory=list)
    error: str | None = None
    execution_log: list[str] = Field(default_factory=list)
    metrics: dict[str, float | int | str | bool] = Field(default_factory=dict)
    created_at: datetime | None = None
    updated_at: datetime | None = None
