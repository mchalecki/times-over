import re
import unicodedata
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Literal, Protocol

DuplicateReason = Literal["EXACT", "NEAR_DUPLICATE"]

_POLISH_FOLD = str.maketrans(
    {
        "ł": "l",
        "Ł": "l",
        "đ": "d",
        "Đ": "d",
        "ø": "o",
        "Ø": "o",
        "ß": "ss",
    }
)
_NON_ALNUM_RE = re.compile(r"[^a-z0-9\s]+")
_WHITESPACE_RE = re.compile(r"\s+")


def normalize_entry_text(text: str) -> str:
    """Canonical lowercase whitespace-collapsed form for exact comparison."""
    return _WHITESPACE_RE.sub(" ", text.strip()).lower()


def fold_for_fuzzy(text: str) -> str:
    """Strip diacritics (including Polish ł -> l), punctuation, and extra spaces."""
    folded = text.translate(_POLISH_FOLD)
    decomposed = unicodedata.normalize("NFKD", folded)
    ascii_like = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    cleaned = _NON_ALNUM_RE.sub(" ", ascii_like.lower())
    return _WHITESPACE_RE.sub(" ", cleaned).strip()


@dataclass(frozen=True)
class ExistingEntryCandidate:
    entry_id: str
    text: str
    normalized_text: str


@dataclass(frozen=True)
class DuplicateMatch:
    entry_id: str
    matched_text: str
    reason: DuplicateReason
    similarity: float


class DuplicateDetector(Protocol):
    """
    Extension point for entry duplicate detection.

    Default implementation uses deterministic local heuristics (diacritic folding,
    token-prefix / subset matching, and edit similarity). A future opt-in LLM-backed
    detector can implement this same protocol without changing EntryService.
    """

    def find_match(
        self, candidate_text: str, existing: list[ExistingEntryCandidate]
    ) -> DuplicateMatch | None: ...


class FuzzyDuplicateDetector:
    """Deterministic near-duplicate detector for typos, inflections, and partial names."""

    def __init__(self, similarity_threshold: float = 0.82) -> None:
        self.similarity_threshold = similarity_threshold

    def find_match(
        self, candidate_text: str, existing: list[ExistingEntryCandidate]
    ) -> DuplicateMatch | None:
        cand_norm = normalize_entry_text(candidate_text)
        cand_folded = fold_for_fuzzy(candidate_text)
        cand_tokens = [tok for tok in cand_folded.split() if len(tok) >= 3]

        best_near: DuplicateMatch | None = None

        for item in existing:
            if item.normalized_text == cand_norm:
                return DuplicateMatch(
                    entry_id=item.entry_id,
                    matched_text=item.text,
                    reason="EXACT",
                    similarity=1.0,
                )

            item_folded = fold_for_fuzzy(item.text)
            if not cand_folded or not item_folded:
                continue

            # Identical after diacritic/punctuation folding (e.g. "Adam Malysz" vs "Adam Małysz")
            if item_folded == cand_folded:
                return DuplicateMatch(
                    entry_id=item.entry_id,
                    matched_text=item.text,
                    reason="EXACT",
                    similarity=1.0,
                )

            sim = _compute_similarity(cand_folded, item_folded, cand_tokens)
            if sim >= self.similarity_threshold and (
                best_near is None or sim > best_near.similarity
            ):
                best_near = DuplicateMatch(
                    entry_id=item.entry_id,
                    matched_text=item.text,
                    reason="NEAR_DUPLICATE",
                    similarity=round(sim, 3),
                )

        return best_near


def _compute_similarity(cand_folded: str, item_folded: str, cand_tokens: list[str]) -> float:
    # 1. Direct string edit similarity (catches typos & Polish inflections like Pierogi/Pierożki)
    if min(len(cand_folded), len(item_folded)) >= 4:
        ratio = SequenceMatcher(None, cand_folded, item_folded).ratio()
    else:
        ratio = 0.0

    # 2. Token-subset / surname containment ("Adam Małysz" vs "Małysz", "Harry Potter" vs "Potter")
    item_tokens = [tok for tok in item_folded.split() if len(tok) >= 3]
    if cand_tokens and item_tokens:
        shorter, longer = (
            (cand_tokens, item_tokens)
            if len(cand_tokens) <= len(item_tokens)
            else (item_tokens, cand_tokens)
        )
        # Match single long distinctive token (>=5 chars) or all shorter-phrase tokens.
        if len(shorter) >= 2 or len(shorter[0]) >= 5:
            matched_tokens = sum(1 for st in shorter if any(_tokens_close(st, lt) for lt in longer))
            if matched_tokens == len(shorter):
                ratio = max(ratio, 0.88)

    # 3. Order-insensitive token similarity ("Potter Harry" vs "Harry Potter")
    if len(cand_tokens) >= 2 and len(item_tokens) >= 2:
        sorted_ratio = SequenceMatcher(
            None, " ".join(sorted(cand_tokens)), " ".join(sorted(item_tokens))
        ).ratio()
        ratio = max(ratio, sorted_ratio)

    return ratio


def _tokens_close(a: str, b: str) -> bool:
    if a == b:
        return True
    if min(len(a), len(b)) < 4:
        return False
    # Prefix stem match for Polish noun cases (e.g. "małysz" vs "małysza", "potter" vs "pottera")
    shorter, longer = (a, b) if len(a) <= len(b) else (b, a)
    if len(shorter) >= 5 and longer.startswith(shorter) and len(longer) - len(shorter) <= 3:
        return True
    return SequenceMatcher(None, a, b).ratio() >= 0.84
