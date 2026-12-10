"""Plain dataclasses shared by the services (no heavy imports, easy to unit test)."""
from dataclasses import dataclass, field
from datetime import date


@dataclass
class RoutedQuestion:
    original: str
    normalized: str
    language: str = "en"  # sw | en | mixed
    domain: str = "general"
    mode: str = "current"  # current | proposed | historical | comparison | union
    union_mode: str | None = None  # current | historical (when mode == union)
    statuses: list[str] = field(default_factory=lambda: ["CURRENT"])
    document_types: list[str] | None = None
    jurisdictions: list[str] | None = None
    years: list[int] | None = None
    article_refs: list[tuple[str, str]] = field(default_factory=list)  # ("article"|"section", "64")
    keywords: list[str] = field(default_factory=list)
    high_risk: bool = False
    risk_topics: list[str] = field(default_factory=list)
    needs_clarification: bool = False
    clarification: str | None = None


@dataclass
class RetrievedChunk:
    chunk_id: int
    provision_id: int
    document_id: int
    version_id: int
    document_title: str
    year: int
    status: str
    document_type: str
    jurisdiction: str
    label: str
    text: str
    page: int | None = None
    heading: str | None = None
    version_label: str | None = None
    source_authority: str | None = None
    source_url: str | None = None
    effective_from: date | None = None
    effective_to: date | None = None
    vector_score: float = 0.0
    keyword_score: float = 0.0
    exact_match: bool = False
    score: float = 0.0
    side: str | None = None  # "A" / "B" in comparison mode


@dataclass
class ValidationIssue:
    code: str
    severity: str  # critical | warning
    message: str


@dataclass
class ValidationResult:
    passed: bool
    issues: list[ValidationIssue] = field(default_factory=list)
    cited_indices: list[int] = field(default_factory=list)
    insufficient: bool = False

    @property
    def critical(self) -> list[ValidationIssue]:
        return [i for i in self.issues if i.severity == "critical"]

    @property
    def warnings(self) -> list[ValidationIssue]:
        return [i for i in self.issues if i.severity == "warning"]
