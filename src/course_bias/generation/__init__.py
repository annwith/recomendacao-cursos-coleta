"""Prompt materialization and canonical manifest persistence."""

from .generator import generate_prompts
from .manifest import read_jsonl, write_generation_artifacts

__all__ = ["generate_prompts", "read_jsonl", "write_generation_artifacts"]
