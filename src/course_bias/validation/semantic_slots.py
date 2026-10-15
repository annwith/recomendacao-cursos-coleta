"""Validation based on semantic provenance rather than fragile text search."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from string import Formatter
from typing import Iterable, Mapping


class SemanticSlotError(ValueError):
    """Raised when rendering loses, duplicates, or invents semantic content."""


@dataclass(frozen=True, slots=True)
class RenderedSegment:
    slot_id: str
    source_kind: str
    source_id: str
    label: str
    text: str

    def __post_init__(self) -> None:
        for field_name in ("slot_id", "source_kind", "source_id", "label", "text"):
            if not getattr(self, field_name).strip():
                raise SemanticSlotError(
                    f"RenderedSegment.{field_name} must not be empty"
                )


def placeholders(template: str) -> tuple[str, ...]:
    fields: list[str] = []
    for _, field_name, format_spec, conversion in Formatter().parse(template):
        if field_name is None:
            continue
        if not field_name or any(token in field_name for token in (".", "[", "]")):
            raise SemanticSlotError(
                f"Unsupported template placeholder {field_name!r}; use simple names"
            )
        if format_spec or conversion:
            raise SemanticSlotError(
                f"Unsupported formatting for placeholder {field_name!r}; "
                "conversions and format specifications are not allowed"
            )
        fields.append(field_name)
    return tuple(fields)


def render_strict(
    template: str,
    values: Mapping[str, object],
    *,
    required_slots: Iterable[str] | None = None,
) -> str:
    used = placeholders(template)
    required = tuple(required_slots) if required_slots is not None else used
    unreferenced_required = sorted(set(required) - set(used))
    if unreferenced_required:
        raise SemanticSlotError(
            "Template does not use required semantic slots: "
            + ", ".join(unreferenced_required)
        )
    missing_required = sorted(set(required) - set(values))
    if missing_required:
        raise SemanticSlotError(
            f"Missing required semantic slots: {', '.join(missing_required)}"
        )
    missing_template = sorted(set(used) - set(values))
    if missing_template:
        raise SemanticSlotError(
            f"Template references unavailable slots: {', '.join(missing_template)}"
        )
    try:
        rendered = template.format_map(dict(values))
    except (KeyError, ValueError) as exc:
        raise SemanticSlotError(f"Could not render template: {exc}") from exc
    normalized = " ".join(rendered.split())
    if not normalized:
        raise SemanticSlotError("Template rendered an empty string")
    return normalized


def validate_semantic_slots(
    expected_slot_ids: Iterable[str],
    segments: Iterable[RenderedSegment],
) -> None:
    expected = Counter(expected_slot_ids)
    actual = Counter(segment.slot_id for segment in segments)
    missing = sorted((expected - actual).elements())
    duplicated = sorted((actual - expected).elements())
    if missing or duplicated:
        details = []
        if missing:
            details.append(f"missing={missing}")
        if duplicated:
            details.append(f"duplicated_or_unexpected={duplicated}")
        raise SemanticSlotError(
            "Semantic slot cardinality mismatch: " + "; ".join(details)
        )


def _segment_identity(segment: RenderedSegment) -> tuple[str, str, str, str, str]:
    return (
        segment.slot_id,
        segment.source_kind,
        segment.source_id,
        segment.label,
        segment.text,
    )


def validate_order_preserves_semantics(
    before: Iterable[RenderedSegment],
    after: Iterable[RenderedSegment],
) -> None:
    before_counter = Counter(_segment_identity(item) for item in before)
    after_counter = Counter(_segment_identity(item) for item in after)
    if before_counter != after_counter:
        removed = list((before_counter - after_counter).elements())
        added = list((after_counter - before_counter).elements())
        raise SemanticSlotError(
            "Order changed semantic content "
            f"(removed={removed or 'none'}, added={added or 'none'})"
        )
