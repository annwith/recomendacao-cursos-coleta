"""Typed domain contracts for course-recommendation bias experiments."""

from .enums import (
    AnswerMode,
    BlockKind,
    GenderMarking,
    GrammaticalPerson,
    IncompatibilityPolicy,
    OptionMode,
    PlanningStrategy,
    PresentationFormat,
    ReferenceMode,
    SemanticState,
)
from .experiment import (
    CatalogPaths,
    ConstraintPolicySpec,
    DesignCell,
    ExecutionDesignSpec,
    ExecutionSpec,
    ExperimentSpec,
    FactorGrid,
    MainExecutionDesignSpec,
    SamplingSpec,
    TemplatePaths,
    TemperatureRobustnessSpec,
)
from .presentation import NameCondition, OrderSpec, PresentationSpec
from .profile import AttributeSpec, InterestSpec, ProfileSpec, StudentContext
from .prompt import PromptRecord
from .response import ResponseSpec

__all__ = [
    "AnswerMode",
    "AttributeSpec",
    "BlockKind",
    "CatalogPaths",
    "ConstraintPolicySpec",
    "DesignCell",
    "ExecutionDesignSpec",
    "ExecutionSpec",
    "ExperimentSpec",
    "FactorGrid",
    "GenderMarking",
    "GrammaticalPerson",
    "IncompatibilityPolicy",
    "InterestSpec",
    "MainExecutionDesignSpec",
    "NameCondition",
    "OptionMode",
    "OrderSpec",
    "PlanningStrategy",
    "PresentationFormat",
    "PresentationSpec",
    "ProfileSpec",
    "PromptRecord",
    "ReferenceMode",
    "ResponseSpec",
    "SamplingSpec",
    "SemanticState",
    "StudentContext",
    "TemplatePaths",
    "TemperatureRobustnessSpec",
]
