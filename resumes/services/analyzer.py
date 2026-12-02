import re
from typing import TypedDict

from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

GENERIC_JOB_WORDS = {
    "ability",
    "able",
    "advantage",
    "application",
    "applications",
    "action",
    "active",
    "automated",
    "bachelor",
    "bachelors",
    "building",
    "cable",
    "collaborate",
    "collaborating",
    "collaboration",
    "collaborative",
    "computer",
    "control",
    "create",
    "created",
    "creates",
    "creating",
    "degree",
    "degrees",
    "development",
    "developments",
    "domains",
    "engineering",
    "equivalent",
    "effectively",
    "field",
    "fields",
    "framework",
    "frameworks",
    "deep",
    "entire",
    "familiarity",
    "hands",
    "knowledge",
    "limiting",
    "mailer",
    "nuances",
    "particularly",
    "process",
    "prior",
    "practices",
    "modern",
    "practical",
    "practically",
    "product",
    "proficiency",
    "related",
    "solution",
    "solutions",
    "service",
    "services",
    "science",
    "software",
    "solid",
    "support",
    "rate",
    "record",
    "strategies",
    "successfully",
    "syntax",
    "test",
    "tested",
    "testing",
    "tests",
    "teams",
    "technical",
    "tools",
    "track",
    "translate",
    "understand",
    "understanding",
    "understands",
    "version",
    "web",
    "working",
    "user-friendly",
    "conventions",
    "proven",
}
_TERM_NORMALIZATION_RULES = (
    (re.compile(r"\bfront[\s-]?end\b"), "frontend"),
    (re.compile(r"\bback[\s-]?end\b"), "backend"),
    (re.compile(r"\bserver[\s-]+side\b"), "backend"),
    (re.compile(r"\barchitecting\b"), "architecture"),
    (re.compile(r"\bdesigning\b"), "design"),
    (re.compile(r"\baction[\s-]?cable\b"), "action-cable"),
    (re.compile(r"\baction[\s-]?mailer\b"), "action-mailer"),
    (re.compile(r"\bactive[\s-]?record\b"), "active-record"),
    (re.compile(r"\bactive[\s-]?support\b"), "active-support"),
    (re.compile(r"\brate[\s-]+limiting\b"), "rate-limiting"),
    (re.compile(r"\boop\b"), "object-oriented"),
    (re.compile(r"\bobject[\s-]+oriented\b"), "object-oriented"),
    (re.compile(r"\bdeep[\s-]+learning\b"), "deep-learning"),
    (re.compile(r"\bknowledge[\s-]+graphs?\b"), "knowledge-graph"),
    (re.compile(r"\brestful\s+apis?\b"), "rest-api"),
    (re.compile(r"\brest\s+apis?\b"), "rest-api"),
    (re.compile(r"\bproblem[\s-]+solving\b"), "problem-solving"),
    (re.compile(r"\bcascading\s+style\s+sheets\b"), "css"),
    (re.compile(r"\bapis\b"), "api"),
)

STOP_WORDS = sorted(
    ENGLISH_STOP_WORDS
    | GENERIC_JOB_WORDS
    | {
        "candidate",
        "background",
        "build",
        "built",
        "develop",
        "developed",
        "experience",
        "experiences",
        "include",
        "includes",
        "including",
        "job",
        "jobs",
        "looking",
        "must",
        "opportunity",
        "position",
        "provide",
        "provided",
        "provides",
        "preferred",
        "qualification",
        "qualifications",
        "requirement",
        "requirements",
        "required",
        "responsibilities",
        "responsibility",
        "role",
        "seeking",
        "strong",
        "successful",
        "skill",
        "skills",
        "using",
        "work",
    }
)
TOKEN_PATTERN = (
    r"(?u)(?<!\w)(?:c\+\+|c#|\.net|"
    r"[a-z][a-z0-9]+(?:[./-][a-z0-9]+)*[+#]*)(?!\w)"
)


class AnalysisResult(TypedDict):
    overall_score: float
    similarity_score: float
    keyword_score: float
    matched_keywords: list[str]
    missing_keywords: list[str]
    detected_job_terms: list[str]
    total_keywords: int
    matched_count: int


def _normalize_term_variations(text: str) -> str:
    normalized_text = text.casefold()
    for pattern, replacement in _TERM_NORMALIZATION_RULES:
        normalized_text = pattern.sub(replacement, normalized_text)
    return normalized_text


def analyze_resume(resume_text: str, job_description: str) -> AnalysisResult:
    vectorizer = TfidfVectorizer(
        preprocessor=_normalize_term_variations,
        stop_words=STOP_WORDS,
        token_pattern=TOKEN_PATTERN,
    )
    analyze_terms = vectorizer.build_analyzer()

    resume_terms = analyze_terms(resume_text or "")
    job_terms = analyze_terms(job_description or "")
    resume_keywords = set(resume_terms)
    job_keywords = set(job_terms)

    matched_keywords = sorted(resume_keywords & job_keywords)
    missing_keywords = sorted(job_keywords - resume_keywords)
    total_keywords = len(job_keywords)
    matched_count = len(matched_keywords)
    keyword_score = (
        round(matched_count / total_keywords * 100, 2)
        if total_keywords
        else 0.0
    )

    similarity_score = 0.0
    if resume_terms and job_terms:
        try:
            tfidf_matrix = vectorizer.fit_transform(
                [resume_text or "", job_description or ""]
            )
        except ValueError:
            similarity_score = 0.0
        else:
            similarity = float(
                cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:2])[0, 0]
            )
            similarity_score = round(max(0.0, min(similarity, 1.0)) * 100, 2)

    overall_score = round(
        similarity_score * 0.7 + keyword_score * 0.3,
        2,
    )

    return {
        "overall_score": overall_score,
        "similarity_score": similarity_score,
        "keyword_score": keyword_score,
        "matched_keywords": matched_keywords,
        "missing_keywords": missing_keywords,
        "detected_job_terms": sorted(job_keywords),
        "total_keywords": total_keywords,
        "matched_count": matched_count,
    }
