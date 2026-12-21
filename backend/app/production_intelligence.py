"""Phase 3 Production Intelligence & AI Creative Director Engine.

Converts an approved Phase 2 Creative Blueprint into a structured, editable,
validated, versioned Production Blueprint. Planning only: no media generation.
"""
from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timezone
from typing import Any, Literal

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, delete, select
from sqlalchemy.orm import Mapped, mapped_column

from app.main import Base, Project, Provider, Session, Setting
from app.observability import AIObservabilityService
from app.creative_intelligence import (
    AnalysisSession,
    AssetRelationship,
    Character,
    CreativeBlueprint,
    Location,
    NarrativeEvent,
    ObjectEntity,
    SourceReference,
    blueprint_version as _blueprint_version,
)

router = APIRouter(tags=["Production Intelligence"])


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _json(value: Any, default: Any) -> Any:
    if value is None or value == "":
        return default
    if isinstance(value, (dict, list)):
        return value
    try:
        return json.loads(value)
    except Exception:
        return default


def _jd(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)


def _uid() -> str:
    return str(uuid.uuid4())


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------

class ProductionRun(Base):
    __tablename__ = "production_runs"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    source_blueprint_id: Mapped[str] = mapped_column(String(36), index=True)
    source_blueprint_version: Mapped[int] = mapped_column(Integer)
    model_id: Mapped[str] = mapped_column(String(255), default="")
    status: Mapped[str] = mapped_column(String(24), default="PENDING", index=True)
    current_stage: Mapped[str] = mapped_column(String(80), default="")
    options_json: Mapped[str] = mapped_column(Text, default="{}")
    error_message: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ProductionRunStage(Base):
    __tablename__ = "production_run_stages"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uid)
    run_id: Mapped[str] = mapped_column(ForeignKey("production_runs.id", ondelete="CASCADE"), index=True)
    stage_name: Mapped[str] = mapped_column(String(80), index=True)
    status: Mapped[str] = mapped_column(String(24), default="PENDING")
    input_json: Mapped[str] = mapped_column(Text, default="{}")
    output_json: Mapped[str] = mapped_column(Text, default="{}")
    error_message: Mapped[str] = mapped_column(Text, default="")
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ProductionStrategy(Base):
    __tablename__ = "production_strategies"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    blueprint_id: Mapped[str] = mapped_column(ForeignKey("production_blueprints.id", ondelete="CASCADE"), index=True)
    source_creative_blueprint_id: Mapped[str] = mapped_column(String(36), index=True)
    production_type: Mapped[str] = mapped_column(String(80), default="")
    format: Mapped[str] = mapped_column(String(80), default="")
    target_audience: Mapped[str] = mapped_column(String(160), default="")
    target_duration: Mapped[str] = mapped_column(String(80), default="")
    aspect_ratio: Mapped[str] = mapped_column(String(20), default="")
    visual_style: Mapped[str] = mapped_column(Text, default="")
    art_direction: Mapped[str] = mapped_column(Text, default="")
    cinematic_language: Mapped[str] = mapped_column(Text, default="")
    narrative_pacing: Mapped[str] = mapped_column(String(120), default="")
    emotional_tone: Mapped[str] = mapped_column(Text, default="")
    colour_palette: Mapped[str] = mapped_column(Text, default="[]")
    lighting_direction: Mapped[str] = mapped_column(Text, default="")
    camera_philosophy: Mapped[str] = mapped_column(Text, default="")
    scene_complexity: Mapped[str] = mapped_column(String(80), default="")
    production_constraints: Mapped[str] = mapped_column(Text, default="[]")
    creative_assumptions: Mapped[str] = mapped_column(Text, default="[]")
    payload_json: Mapped[str] = mapped_column(Text, default="{}")
    approval_status: Mapped[str] = mapped_column(String(20), default="DRAFT", index=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class NarrativeSequence(Base):
    __tablename__ = "narrative_sequences"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    blueprint_id: Mapped[str] = mapped_column(ForeignKey("production_blueprints.id", ondelete="CASCADE"), index=True)
    sequence_number: Mapped[int] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String(255))
    act: Mapped[str] = mapped_column(String(120), default="")
    summary: Mapped[str] = mapped_column(Text, default="")
    purpose: Mapped[str] = mapped_column(Text, default="")
    dramatic_progression: Mapped[str] = mapped_column(Text, default="")
    emotional_progression: Mapped[str] = mapped_column(Text, default="")
    conflict_progression: Mapped[str] = mapped_column(Text, default="")
    event_ids_json: Mapped[str] = mapped_column(Text, default="[]")
    source_refs_json: Mapped[str] = mapped_column(Text, default="[]")
    confidence: Mapped[float] = mapped_column(default=0.0)
    approval_status: Mapped[str] = mapped_column(String(20), default="DRAFT", index=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ProductionScene(Base):
    __tablename__ = "production_scenes"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    blueprint_id: Mapped[str] = mapped_column(ForeignKey("production_blueprints.id", ondelete="CASCADE"), index=True)
    sequence_id: Mapped[str | None] = mapped_column(ForeignKey("narrative_sequences.id", ondelete="SET NULL"), nullable=True, index=True)
    scene_number: Mapped[int] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String(255))
    purpose: Mapped[str] = mapped_column(Text, default="")
    summary: Mapped[str] = mapped_column(Text, default="")
    source_event_ids_json: Mapped[str] = mapped_column(Text, default="[]")
    location_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    interior_exterior: Mapped[str] = mapped_column(String(40), default="unknown")
    time_of_day: Mapped[str] = mapped_column(String(80), default="unknown")
    weather: Mapped[str] = mapped_column(String(80), default="unknown")
    character_ids_json: Mapped[str] = mapped_column(Text, default="[]")
    object_ids_json: Mapped[str] = mapped_column(Text, default="[]")
    main_action: Mapped[str] = mapped_column(Text, default="")
    emotional_objective: Mapped[str] = mapped_column(Text, default="")
    visual_description: Mapped[str] = mapped_column(Text, default="")
    scene_opening: Mapped[str] = mapped_column(Text, default="")
    scene_ending: Mapped[str] = mapped_column(Text, default="")
    estimated_duration_seconds: Mapped[int] = mapped_column(Integer, default=0)
    continuity_requirements_json: Mapped[str] = mapped_column(Text, default="[]")
    production_complexity: Mapped[str] = mapped_column(String(40), default="medium")
    source_evidence_json: Mapped[str] = mapped_column(Text, default="[]")
    confidence: Mapped[float] = mapped_column(default=0.0)
    approval_status: Mapped[str] = mapped_column(String(20), default="DRAFT", index=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

class ProductionShot(Base):
    __tablename__ = "production_shots"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    blueprint_id: Mapped[str] = mapped_column(ForeignKey("production_blueprints.id", ondelete="CASCADE"), index=True)
    scene_id: Mapped[str] = mapped_column(ForeignKey("production_scenes.id", ondelete="CASCADE"), index=True)
    shot_number: Mapped[int] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String(255))
    purpose: Mapped[str] = mapped_column(Text, default="")
    shot_type: Mapped[str] = mapped_column(String(80), default="")
    camera_angle: Mapped[str] = mapped_column(String(120), default="")
    camera_movement: Mapped[str] = mapped_column(String(120), default="")
    lens_suggestion: Mapped[str] = mapped_column(String(120), default="")
    framing: Mapped[str] = mapped_column(String(120), default="")
    subject: Mapped[str] = mapped_column(Text, default="")
    subject_position: Mapped[str] = mapped_column(String(120), default="")
    character_ids_json: Mapped[str] = mapped_column(Text, default="[]")
    character_actions_json: Mapped[str] = mapped_column(Text, default="[]")
    character_expressions_json: Mapped[str] = mapped_column(Text, default="[]")
    location_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    object_ids_json: Mapped[str] = mapped_column(Text, default="[]")
    background: Mapped[str] = mapped_column(Text, default="")
    foreground: Mapped[str] = mapped_column(Text, default="")
    lighting: Mapped[str] = mapped_column(Text, default="")
    composition: Mapped[str] = mapped_column(Text, default="")
    visual_description: Mapped[str] = mapped_column(Text, default="")
    dialogue_reference: Mapped[str] = mapped_column(Text, default="")
    narration_reference: Mapped[str] = mapped_column(Text, default="")
    estimated_duration_seconds: Mapped[int] = mapped_column(Integer, default=0)
    entry_condition: Mapped[str] = mapped_column(Text, default="")
    exit_condition: Mapped[str] = mapped_column(Text, default="")
    transition: Mapped[str] = mapped_column(String(120), default="cut")
    generation_prompt: Mapped[str] = mapped_column(Text, default="")
    continuity_requirements_json: Mapped[str] = mapped_column(Text, default="[]")
    approval_status: Mapped[str] = mapped_column(String(20), default="DRAFT", index=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ShotPerformance(Base):
    __tablename__ = "shot_performances"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    blueprint_id: Mapped[str] = mapped_column(ForeignKey("production_blueprints.id", ondelete="CASCADE"), index=True)
    scene_id: Mapped[str] = mapped_column(ForeignKey("production_scenes.id", ondelete="CASCADE"), index=True)
    shot_id: Mapped[str | None] = mapped_column(ForeignKey("production_shots.id", ondelete="CASCADE"), nullable=True, index=True)
    character_id: Mapped[str] = mapped_column(String(36), index=True)
    character_position: Mapped[str] = mapped_column(String(160), default="")
    physical_action: Mapped[str] = mapped_column(Text, default="")
    facial_expression: Mapped[str] = mapped_column(Text, default="")
    body_language: Mapped[str] = mapped_column(Text, default="")
    gesture: Mapped[str] = mapped_column(Text, default="")
    eye_direction: Mapped[str] = mapped_column(String(160), default="")
    emotion: Mapped[str] = mapped_column(String(120), default="")
    emotional_intensity: Mapped[str] = mapped_column(String(80), default="")
    dialogue_delivery: Mapped[str] = mapped_column(Text, default="")
    interaction_with_objects: Mapped[str] = mapped_column(Text, default="")
    interaction_with_characters: Mapped[str] = mapped_column(Text, default="")
    performance_notes: Mapped[str] = mapped_column(Text, default="")
    confidence: Mapped[float] = mapped_column(default=0.0)
    approval_status: Mapped[str] = mapped_column(String(20), default="DRAFT", index=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class CinematographyDirection(Base):
    __tablename__ = "cinematography_directions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    blueprint_id: Mapped[str] = mapped_column(ForeignKey("production_blueprints.id", ondelete="CASCADE"), index=True)
    scene_id: Mapped[str | None] = mapped_column(ForeignKey("production_scenes.id", ondelete="CASCADE"), nullable=True, index=True)
    shot_id: Mapped[str | None] = mapped_column(ForeignKey("production_shots.id", ondelete="CASCADE"), nullable=True, index=True)
    camera_angle: Mapped[str] = mapped_column(String(120), default="")
    camera_height: Mapped[str] = mapped_column(String(120), default="")
    camera_movement: Mapped[str] = mapped_column(String(120), default="")
    camera_distance: Mapped[str] = mapped_column(String(120), default="")
    lens_characteristics: Mapped[str] = mapped_column(String(160), default="")
    focal_length_suggestion: Mapped[str] = mapped_column(String(80), default="")
    depth_of_field: Mapped[str] = mapped_column(String(120), default="")
    composition: Mapped[str] = mapped_column(Text, default="")
    lighting: Mapped[str] = mapped_column(Text, default="")
    contrast: Mapped[str] = mapped_column(String(120), default="")
    colour_treatment: Mapped[str] = mapped_column(String(160), default="")
    focus: Mapped[str] = mapped_column(String(160), default="")
    visual_emphasis: Mapped[str] = mapped_column(Text, default="")
    narrative_justification: Mapped[str] = mapped_column(Text, default="")
    emotional_justification: Mapped[str] = mapped_column(Text, default="")
    approval_status: Mapped[str] = mapped_column(String(20), default="DRAFT", index=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ContinuityCheck(Base):
    __tablename__ = "continuity_checks"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    blueprint_id: Mapped[str] = mapped_column(ForeignKey("production_blueprints.id", ondelete="CASCADE"), index=True)
    from_scene_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    to_scene_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    from_shot_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    to_shot_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    category: Mapped[str] = mapped_column(String(80), default="")
    severity: Mapped[str] = mapped_column(String(20), default="warning")
    warning: Mapped[str] = mapped_column(Text, default="")
    explanation: Mapped[str] = mapped_column(Text, default="")
    suggested_correction: Mapped[str] = mapped_column(Text, default="")
    affected_entity_ids_json: Mapped[str] = mapped_column(Text, default="[]")
    approval_status: Mapped[str] = mapped_column(String(20), default="DRAFT", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ProductionAssetRequirement(Base):
    __tablename__ = "production_asset_requirements"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    blueprint_id: Mapped[str] = mapped_column(ForeignKey("production_blueprints.id", ondelete="CASCADE"), index=True)
    asset_category: Mapped[str] = mapped_column(String(80), default="")
    canonical_entity_type: Mapped[str] = mapped_column(String(40), default="")
    canonical_entity_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    description: Mapped[str] = mapped_column(Text, default="")
    required_scene_ids_json: Mapped[str] = mapped_column(Text, default="[]")
    required_shot_ids_json: Mapped[str] = mapped_column(Text, default="[]")
    visual_characteristics: Mapped[str] = mapped_column(Text, default="")
    priority: Mapped[str] = mapped_column(String(20), default="medium")
    reuse_potential: Mapped[str] = mapped_column(String(20), default="medium")
    dependencies_json: Mapped[str] = mapped_column(Text, default="[]")
    status: Mapped[str] = mapped_column(String(30), default="required")
    approval_status: Mapped[str] = mapped_column(String(20), default="DRAFT", index=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ProductionBlueprint(Base):
    __tablename__ = "production_blueprints"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    source_creative_blueprint_id: Mapped[str] = mapped_column(String(36), index=True)
    source_creative_blueprint_version: Mapped[int] = mapped_column(Integer, default=1)
    current_version: Mapped[int] = mapped_column(Integer, default=1)
    approval_status: Mapped[str] = mapped_column(String(20), default="DRAFT", index=True)
    validation_status: Mapped[str] = mapped_column(String(20), default="VALID")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ProductionBlueprintVersion(Base):
    __tablename__ = "production_blueprint_versions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uid)
    blueprint_id: Mapped[str] = mapped_column(ForeignKey("production_blueprints.id", ondelete="CASCADE"), index=True)
    version: Mapped[int] = mapped_column(Integer)
    payload_json: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    created_by: Mapped[str] = mapped_column(String(40), default="system")


class ProductionApproval(Base):
    __tablename__ = "production_approvals"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    blueprint_id: Mapped[str] = mapped_column(ForeignKey("production_blueprints.id", ondelete="CASCADE"), index=True)
    entity_type: Mapped[str] = mapped_column(String(40), index=True)
    entity_id: Mapped[str] = mapped_column(String(36), index=True)
    status: Mapped[str] = mapped_column(String(20), default="DRAFT")
    comment: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

class StrategyIn(BaseModel):
    model_config = ConfigDict(extra="allow")
    production_type: str = ""
    format: str = ""
    target_audience: str = ""
    target_duration: str = ""
    aspect_ratio: str = ""
    visual_style: str = ""
    art_direction: str = ""
    cinematic_language: str = ""
    narrative_pacing: str = ""
    emotional_tone: str = ""
    colour_palette: list[str] = Field(default_factory=list)
    lighting_direction: str = ""
    camera_philosophy: str = ""
    scene_complexity: str = ""
    production_constraints: list[str] = Field(default_factory=list)
    creative_assumptions: list[str] = Field(default_factory=list)


class SequenceOut(BaseModel):
    sequence_number: int
    title: str
    act: str = ""
    summary: str = ""
    purpose: str = ""
    dramatic_progression: str = ""
    emotional_progression: str = ""
    conflict_progression: str = ""
    event_ids: list[str] = Field(default_factory=list)
    confidence: float = Field(default=0.7, ge=0, le=1)


class SequenceBatch(BaseModel):
    sequences: list[SequenceOut]


class SceneOut(BaseModel):
    sequence_number: int = 1
    scene_number: int
    title: str
    purpose: str = ""
    summary: str = ""
    source_event_ids: list[str] = Field(default_factory=list)
    location_id: str | None = None
    interior_exterior: str = "unknown"
    time_of_day: str = "unknown"
    weather: str = "unknown"
    character_ids: list[str] = Field(default_factory=list)
    object_ids: list[str] = Field(default_factory=list)
    main_action: str = ""
    emotional_objective: str = ""
    visual_description: str = ""
    scene_opening: str = ""
    scene_ending: str = ""
    estimated_duration_seconds: int = 30
    continuity_requirements: list[str] = Field(default_factory=list)
    production_complexity: str = "medium"
    source_evidence: list[str] = Field(default_factory=list)
    confidence: float = Field(default=0.7, ge=0, le=1)


class SceneBatch(BaseModel):
    scenes: list[SceneOut]


class ShotOut(BaseModel):
    shot_number: int
    title: str
    purpose: str = ""
    shot_type: str = "Medium Shot"
    camera_angle: str = "eye level"
    camera_movement: str = "static"
    lens_suggestion: str = "50mm"
    framing: str = "balanced"
    subject: str = ""
    subject_position: str = "center"
    character_ids: list[str] = Field(default_factory=list)
    character_actions: list[str] = Field(default_factory=list)
    character_expressions: list[str] = Field(default_factory=list)
    location_id: str | None = None
    object_ids: list[str] = Field(default_factory=list)
    background: str = ""
    foreground: str = ""
    lighting: str = ""
    composition: str = ""
    visual_description: str = ""
    dialogue_reference: str = ""
    narration_reference: str = ""
    estimated_duration_seconds: int = 4
    entry_condition: str = ""
    exit_condition: str = ""
    transition: str = "cut"
    generation_prompt: str = ""
    continuity_requirements: list[str] = Field(default_factory=list)


class ShotBatch(BaseModel):
    shots: list[ShotOut]


class PerformanceOut(BaseModel):
    shot_number: int | None = None
    character_id: str
    character_position: str = ""
    physical_action: str = ""
    facial_expression: str = ""
    body_language: str = ""
    gesture: str = ""
    eye_direction: str = ""
    emotion: str = ""
    emotional_intensity: str = "medium"
    dialogue_delivery: str = ""
    interaction_with_objects: str = ""
    interaction_with_characters: str = ""
    performance_notes: str = ""
    confidence: float = Field(default=0.7, ge=0, le=1)


class PerformanceBatch(BaseModel):
    performances: list[PerformanceOut]


class CinematographyOut(BaseModel):
    shot_number: int | None = None
    camera_angle: str = ""
    camera_height: str = ""
    camera_movement: str = ""
    camera_distance: str = ""
    lens_characteristics: str = ""
    focal_length_suggestion: str = ""
    depth_of_field: str = ""
    composition: str = ""
    lighting: str = ""
    contrast: str = ""
    colour_treatment: str = ""
    focus: str = ""
    visual_emphasis: str = ""
    narrative_justification: str = ""
    emotional_justification: str = ""


class CinematographyBatch(BaseModel):
    directions: list[CinematographyOut]


class GenerateRequest(BaseModel):
    model_id: str | None = None
    force: bool = False
    resume: bool = True


class ScenePatch(BaseModel):
    title: str | None = None
    purpose: str | None = None
    summary: str | None = None
    source_event_ids: list[str] | None = None
    location_id: str | None = None
    interior_exterior: str | None = None
    time_of_day: str | None = None
    weather: str | None = None
    character_ids: list[str] | None = None
    object_ids: list[str] | None = None
    main_action: str | None = None
    emotional_objective: str | None = None
    visual_description: str | None = None
    scene_opening: str | None = None
    scene_ending: str | None = None
    estimated_duration_seconds: int | None = None
    continuity_requirements: list[str] | None = None
    production_complexity: str | None = None
    source_evidence: list[str] | None = None
    approval_status: str | None = None
    sequence_id: str | None = None
    scene_number: int | None = None


class ShotPatch(BaseModel):
    title: str | None = None
    purpose: str | None = None
    shot_type: str | None = None
    camera_angle: str | None = None
    camera_movement: str | None = None
    lens_suggestion: str | None = None
    framing: str | None = None
    subject: str | None = None
    subject_position: str | None = None
    character_ids: list[str] | None = None
    character_actions: list[str] | None = None
    character_expressions: list[str] | None = None
    location_id: str | None = None
    object_ids: list[str] | None = None
    background: str | None = None
    foreground: str | None = None
    lighting: str | None = None
    composition: str | None = None
    visual_description: str | None = None
    dialogue_reference: str | None = None
    narration_reference: str | None = None
    estimated_duration_seconds: int | None = None
    entry_condition: str | None = None
    exit_condition: str | None = None
    transition: str | None = None
    generation_prompt: str | None = None
    continuity_requirements: list[str] | None = None
    approval_status: str | None = None
    scene_id: str | None = None
    shot_number: int | None = None


class ReorderItem(BaseModel):
    id: str
    number: int


class ReorderRequest(BaseModel):
    items: list[ReorderItem]


class BlueprintVersionRequest(BaseModel):
    version: int | None = None
    payload: dict[str, Any] | None = None

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _model_endpoint() -> str:
    with Session() as s:
        p = s.scalar(select(Provider).where(Provider.provider_key == "lm_studio"))
    return p.base_url.rstrip("/") if p and p.base_url else "http://localhost:1234"


def _available_models() -> list[str]:
    try:
        r = httpx.get(_model_endpoint() + "/v1/models", timeout=4)
        r.raise_for_status()
        return [x["id"] for x in r.json().get("data", []) if isinstance(x.get("id"), str)]
    except Exception as e:
        raise HTTPException(503, f"LM Studio model listing unavailable: {e}")


def _resolve_model(model_id: str | None) -> str:
    if model_id:
        return model_id
    with Session() as s:
        row = s.get(Setting, "recommended_lm_studio_model")
        if row:
            val = _json(row.value, row.value)
            if isinstance(val, str) and val.strip():
                return val.strip()
    models = _available_models()
    if not models:
        raise HTTPException(503, "No local LM Studio model is available")
    return models[0]


def _parse_json(content: str) -> Any:
    content = (content or "").strip()
    if content.startswith("```"):
        content = re.sub(r"^```(?:json)?\s*|\s*```$", "", content, flags=re.I)
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        m = re.search(r"(\{.*\}|\[.*\])", content, re.S)
        if m:
            return json.loads(m.group(1))
        raise


def _llm_json(model: str, system: str, user: str, schema_name: str, schema: dict, timeout: int = 240) -> Any:
    payload = {
        "model": model,
        "temperature": 0.2,
        "response_format": {"type": "json_schema", "json_schema": {"name": schema_name, "schema": schema, "strict": False}},
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
    }
    last = ""
    for _ in range(2):
        try:
            r = httpx.post(_model_endpoint() + "/v1/chat/completions", json=payload, timeout=timeout)
            r.raise_for_status()
            raw = r.json()["choices"][0]["message"]["content"]
            return _parse_json(raw)
        except Exception as e:
            last = str(e)
    raise ValueError(f"LLM structured output failed after retry: {last}")


def _require_project(project_id: str) -> Project:
    with Session() as s:
        p = s.get(Project, project_id)
    if not p:
        raise HTTPException(404, "Project not found")
    return p


def _load_approved_creative_blueprint(project_id: str) -> dict[str, Any]:
    from app.creative_intelligence import BlueprintVersion as CBVersion, BlueprintPayload as CBPayload
    with Session() as s:
        row = s.scalar(select(CreativeBlueprint).where(CreativeBlueprint.project_id == project_id))
        if not row:
            raise HTTPException(409, "No Creative Blueprint exists for this project. Complete Phase 2 first.")
        if row.approval_status != "APPROVED":
            raise HTTPException(409, f"Creative Blueprint is not approved (current status: {row.approval_status}). Approve the Phase 2 blueprint before Phase 3.")
        version = s.scalar(select(CBVersion).where(CBVersion.blueprint_id == row.id, CBVersion.version == row.current_version))
        if not version:
            raise HTTPException(409, "Approved Creative Blueprint version payload is missing.")
        payload = _json(version.payload_json, {})
        try:
            CBPayload.model_validate(payload)
        except Exception as e:
            raise HTTPException(409, f"Approved Creative Blueprint is invalid: {e}")
        return {
            "blueprint_id": row.id,
            "version": row.current_version,
            "approval_status": row.approval_status,
            "validation_status": row.validation_status,
            "payload": payload,
        }


def _phase2_context(project_id: str) -> dict[str, Any]:
    cb = _load_approved_creative_blueprint(project_id)
    payload = cb["payload"]
    # verify referenced entities exist
    with Session() as s:
        project = s.get(Project, project_id)
        char_ids = {c["id"] for c in payload.get("characters", []) if c.get("id")}
        loc_ids = {l["id"] for l in payload.get("locations", []) if l.get("id")}
        obj_ids = {o["id"] for o in payload.get("objects", []) if o.get("id")}
        ev_ids = {e["id"] for e in payload.get("narrative_events", []) if e.get("id")}
        existing_chars = {x for (x,) in s.execute(select(Character.id).where(Character.project_id == project_id)).all()}
        existing_locs = {x for (x,) in s.execute(select(Location.id).where(Location.project_id == project_id)).all()}
        existing_objs = {x for (x,) in s.execute(select(ObjectEntity.id).where(ObjectEntity.project_id == project_id)).all()}
        existing_evs = {x for (x,) in s.execute(select(NarrativeEvent.id).where(NarrativeEvent.project_id == project_id)).all()}
    missing = {
        "characters": sorted(char_ids - existing_chars),
        "locations": sorted(loc_ids - existing_locs),
        "objects": sorted(obj_ids - existing_objs),
        "events": sorted(ev_ids - existing_evs),
    }
    missing = {k: v for k, v in missing.items() if v}
    if missing:
        raise HTTPException(409, {"message": "Creative Blueprint references missing canonical entities.", "missing": missing})
    unresolved = list(payload.get("unresolved_decisions") or [])
    # compact context for LLM
    return {
        "project": payload.get("project") or {"id": project_id, "name": project.project_name if project else "", "production_type": getattr(project, "production_type", ""), "language": getattr(project, "language", ""), "target_audience": getattr(project, "target_audience", ""), "visual_style": getattr(project, "visual_style", "")},
        "creative_blueprint": {"id": cb["blueprint_id"], "version": cb["version"], "validation_status": cb["validation_status"]},
        "summary": payload.get("summary", ""),
        "genre": payload.get("genre", []),
        "themes": payload.get("themes", []),
        "narrative_structure": payload.get("narrative_structure", []),
        "emotional_progression": payload.get("emotional_progression", []),
        "creative_direction": payload.get("creative_direction", {}),
        "characters": payload.get("characters", []),
        "locations": payload.get("locations", []),
        "objects": payload.get("objects", []),
        "relationships": payload.get("relationships", []),
        "narrative_events": payload.get("narrative_events", []),
        "unresolved_decisions": unresolved,
        "source_references": payload.get("source_references", [])[:200],
    }

# ---------------------------------------------------------------------------
# Serialization
# ---------------------------------------------------------------------------

def _strategy_dict(r: ProductionStrategy) -> dict[str, Any]:
    return {
        "id": r.id, "project_id": r.project_id, "blueprint_id": r.blueprint_id,
        "source_creative_blueprint_id": r.source_creative_blueprint_id,
        "production_type": r.production_type, "format": r.format, "target_audience": r.target_audience,
        "target_duration": r.target_duration, "aspect_ratio": r.aspect_ratio, "visual_style": r.visual_style,
        "art_direction": r.art_direction, "cinematic_language": r.cinematic_language,
        "narrative_pacing": r.narrative_pacing, "emotional_tone": r.emotional_tone,
        "colour_palette": _json(r.colour_palette, []), "lighting_direction": r.lighting_direction,
        "camera_philosophy": r.camera_philosophy, "scene_complexity": r.scene_complexity,
        "production_constraints": _json(r.production_constraints, []),
        "creative_assumptions": _json(r.creative_assumptions, []),
        "approval_status": r.approval_status, "version": r.version,
        "created_at": r.created_at.isoformat(), "updated_at": r.updated_at.isoformat(),
    }


def _sequence_dict(r: NarrativeSequence) -> dict[str, Any]:
    return {
        "id": r.id, "project_id": r.project_id, "blueprint_id": r.blueprint_id,
        "sequence_number": r.sequence_number, "title": r.title, "act": r.act,
        "summary": r.summary, "purpose": r.purpose, "dramatic_progression": r.dramatic_progression,
        "emotional_progression": r.emotional_progression, "conflict_progression": r.conflict_progression,
        "event_ids": _json(r.event_ids_json, []), "source_refs": _json(r.source_refs_json, []),
        "confidence": r.confidence, "approval_status": r.approval_status, "version": r.version,
        "created_at": r.created_at.isoformat(), "updated_at": r.updated_at.isoformat(),
    }


def _scene_dict(r: ProductionScene) -> dict[str, Any]:
    return {
        "id": r.id, "project_id": r.project_id, "blueprint_id": r.blueprint_id,
        "sequence_id": r.sequence_id, "scene_number": r.scene_number, "title": r.title,
        "purpose": r.purpose, "summary": r.summary,
        "source_event_ids": _json(r.source_event_ids_json, []),
        "location_id": r.location_id, "interior_exterior": r.interior_exterior,
        "time_of_day": r.time_of_day, "weather": r.weather,
        "character_ids": _json(r.character_ids_json, []), "object_ids": _json(r.object_ids_json, []),
        "main_action": r.main_action, "emotional_objective": r.emotional_objective,
        "visual_description": r.visual_description, "scene_opening": r.scene_opening,
        "scene_ending": r.scene_ending, "estimated_duration_seconds": r.estimated_duration_seconds,
        "continuity_requirements": _json(r.continuity_requirements_json, []),
        "production_complexity": r.production_complexity,
        "source_evidence": _json(r.source_evidence_json, []),
        "confidence": r.confidence, "approval_status": r.approval_status, "version": r.version,
        "created_at": r.created_at.isoformat(), "updated_at": r.updated_at.isoformat(),
    }


def _shot_dict(r: ProductionShot) -> dict[str, Any]:
    return {
        "id": r.id, "project_id": r.project_id, "blueprint_id": r.blueprint_id,
        "scene_id": r.scene_id, "shot_number": r.shot_number, "title": r.title,
        "purpose": r.purpose, "shot_type": r.shot_type, "camera_angle": r.camera_angle,
        "camera_movement": r.camera_movement, "lens_suggestion": r.lens_suggestion,
        "framing": r.framing, "subject": r.subject, "subject_position": r.subject_position,
        "character_ids": _json(r.character_ids_json, []),
        "character_actions": _json(r.character_actions_json, []),
        "character_expressions": _json(r.character_expressions_json, []),
        "location_id": r.location_id, "object_ids": _json(r.object_ids_json, []),
        "background": r.background, "foreground": r.foreground, "lighting": r.lighting,
        "composition": r.composition, "visual_description": r.visual_description,
        "dialogue_reference": r.dialogue_reference, "narration_reference": r.narration_reference,
        "estimated_duration_seconds": r.estimated_duration_seconds,
        "entry_condition": r.entry_condition, "exit_condition": r.exit_condition,
        "transition": r.transition, "generation_prompt": r.generation_prompt,
        "continuity_requirements": _json(r.continuity_requirements_json, []),
        "approval_status": r.approval_status, "version": r.version,
        "created_at": r.created_at.isoformat(), "updated_at": r.updated_at.isoformat(),
    }


def _performance_dict(r: ShotPerformance) -> dict[str, Any]:
    return {
        "id": r.id, "project_id": r.project_id, "blueprint_id": r.blueprint_id,
        "scene_id": r.scene_id, "shot_id": r.shot_id, "character_id": r.character_id,
        "character_position": r.character_position, "physical_action": r.physical_action,
        "facial_expression": r.facial_expression, "body_language": r.body_language,
        "gesture": r.gesture, "eye_direction": r.eye_direction, "emotion": r.emotion,
        "emotional_intensity": r.emotional_intensity, "dialogue_delivery": r.dialogue_delivery,
        "interaction_with_objects": r.interaction_with_objects,
        "interaction_with_characters": r.interaction_with_characters,
        "performance_notes": r.performance_notes, "confidence": r.confidence,
        "approval_status": r.approval_status, "version": r.version,
        "created_at": r.created_at.isoformat(), "updated_at": r.updated_at.isoformat(),
    }


def _cinematography_dict(r: CinematographyDirection) -> dict[str, Any]:
    return {
        "id": r.id, "project_id": r.project_id, "blueprint_id": r.blueprint_id,
        "scene_id": r.scene_id, "shot_id": r.shot_id,
        "camera_angle": r.camera_angle, "camera_height": r.camera_height,
        "camera_movement": r.camera_movement, "camera_distance": r.camera_distance,
        "lens_characteristics": r.lens_characteristics, "focal_length_suggestion": r.focal_length_suggestion,
        "depth_of_field": r.depth_of_field, "composition": r.composition, "lighting": r.lighting,
        "contrast": r.contrast, "colour_treatment": r.colour_treatment, "focus": r.focus,
        "visual_emphasis": r.visual_emphasis, "narrative_justification": r.narrative_justification,
        "emotional_justification": r.emotional_justification,
        "approval_status": r.approval_status, "version": r.version,
        "created_at": r.created_at.isoformat(), "updated_at": r.updated_at.isoformat(),
    }


def _continuity_dict(r: ContinuityCheck) -> dict[str, Any]:
    return {
        "id": r.id, "project_id": r.project_id, "blueprint_id": r.blueprint_id,
        "from_scene_id": r.from_scene_id, "to_scene_id": r.to_scene_id,
        "from_shot_id": r.from_shot_id, "to_shot_id": r.to_shot_id,
        "category": r.category, "severity": r.severity, "warning": r.warning,
        "explanation": r.explanation, "suggested_correction": r.suggested_correction,
        "affected_entity_ids": _json(r.affected_entity_ids_json, []),
        "approval_status": r.approval_status,
        "created_at": r.created_at.isoformat(), "updated_at": r.updated_at.isoformat(),
    }


def _asset_req_dict(r: ProductionAssetRequirement) -> dict[str, Any]:
    return {
        "id": r.id, "project_id": r.project_id, "blueprint_id": r.blueprint_id,
        "asset_category": r.asset_category, "canonical_entity_type": r.canonical_entity_type,
        "canonical_entity_id": r.canonical_entity_id, "description": r.description,
        "required_scene_ids": _json(r.required_scene_ids_json, []),
        "required_shot_ids": _json(r.required_shot_ids_json, []),
        "visual_characteristics": r.visual_characteristics, "priority": r.priority,
        "reuse_potential": r.reuse_potential, "dependencies": _json(r.dependencies_json, []),
        "status": r.status, "approval_status": r.approval_status, "version": r.version,
        "created_at": r.created_at.isoformat(), "updated_at": r.updated_at.isoformat(),
    }

# ---------------------------------------------------------------------------
# AI generation (mockable)
# ---------------------------------------------------------------------------

STRATEGY_SYSTEM = """You are a film production strategist. Use only the supplied approved creative blueprint. Do not invent source facts; mark creative assumptions explicitly. Return JSON only."""
SEQUENCE_SYSTEM = """You are a screenplay analyst. Organize the supplied narrative events into production sequences. Every sequence must reference actual event_ids from input. Preserve narrative meaning. Return JSON only."""
SCENE_SYSTEM = """You are a scene planner and storyboard director. Break the sequence into concrete scenes. Each scene must reference actual source_event_ids from the sequence. Do not invent facts; mark creative decisions in continuity_requirements/source_evidence when needed. Return JSON only."""
SHOT_SYSTEM = """You are a shot designer and cinematographer. Break the scene into meaningful shots. Each shot must have a distinct visual/storytelling purpose. Do not create repetitive shots. Return JSON only."""
PERF_SYSTEM = """You are a character performance director. Define grounded performance for each character appearance in the scene/shots using canonical character IDs only. Do not invent new characters. Return JSON only."""
CINE_SYSTEM = """You are a cinematographer. Define cinematography direction for each shot with narrative/emotional justification. Keep visual language consistent. Return JSON only."""


def generate_production_strategy(ctx: dict[str, Any], model: str) -> dict[str, Any]:
    project = ctx["project"]
    schema = {
        "type": "object",
        "properties": {
            "production_type": {"type": "string"}, "format": {"type": "string"},
            "target_audience": {"type": "string"}, "target_duration": {"type": "string"},
            "aspect_ratio": {"type": "string"}, "visual_style": {"type": "string"},
            "art_direction": {"type": "string"}, "cinematic_language": {"type": "string"},
            "narrative_pacing": {"type": "string"}, "emotional_tone": {"type": "string"},
            "colour_palette": {"type": "array", "items": {"type": "string"}},
            "lighting_direction": {"type": "string"}, "camera_philosophy": {"type": "string"},
            "scene_complexity": {"type": "string"},
            "production_constraints": {"type": "array", "items": {"type": "string"}},
            "creative_assumptions": {"type": "array", "items": {"type": "string"}},
        },
        "required": ["production_type", "format", "target_audience", "target_duration", "aspect_ratio", "visual_style", "narrative_pacing", "emotional_tone"]
    }
    user = json.dumps({
        "project": project,
        "summary": ctx.get("summary"),
        "genre": ctx.get("genre"),
        "themes": ctx.get("themes"),
        "creative_direction": ctx.get("creative_direction"),
        "narrative_structure": ctx.get("narrative_structure"),
        "emotional_progression": ctx.get("emotional_progression"),
        "characters": [{"id": c.get("id"), "name": c.get("name")} for c in ctx.get("characters", [])],
        "locations": [{"id": l.get("id"), "name": l.get("name")} for l in ctx.get("locations", [])],
        "objects": [{"id": o.get("id"), "name": o.get("name")} for o in ctx.get("objects", [])],
        "narrative_events_count": len(ctx.get("narrative_events", [])),
        "unresolved_decisions": ctx.get("unresolved_decisions", []),
    }, ensure_ascii=False)
    out = _llm_json(model, STRATEGY_SYSTEM, user, "production_strategy", schema)
    # fill defaults
    out.setdefault("production_type", project.get("production_type", "STORY_FILM"))
    out.setdefault("format", "short form")
    out.setdefault("target_audience", project.get("target_audience", "General"))
    out.setdefault("target_duration", "60-120 seconds")
    out.setdefault("aspect_ratio", "16:9")
    out.setdefault("visual_style", project.get("visual_style", "cinematic"))
    out.setdefault("art_direction", out.get("visual_style", ""))
    out.setdefault("cinematic_language", "clear motivated camera")
    out.setdefault("narrative_pacing", "balanced")
    out.setdefault("emotional_tone", "grounded")
    out.setdefault("colour_palette", [])
    out.setdefault("lighting_direction", "motivated lighting")
    out.setdefault("camera_philosophy", "story-first framing")
    out.setdefault("scene_complexity", "moderate")
    out.setdefault("production_constraints", [])
    out.setdefault("creative_assumptions", [])
    return out


def generate_narrative_sequences(ctx: dict[str, Any], strategy: dict[str, Any], model: str) -> list[dict[str, Any]]:
    events = ctx.get("narrative_events", [])
    if not events:
        return [{"sequence_number": 1, "title": "Main Sequence", "act": "Act 1", "summary": ctx.get("summary", ""), "purpose": "Present the full narrative.", "dramatic_progression": "", "emotional_progression": "", "conflict_progression": "", "event_ids": [], "confidence": 0.5}]
    schema = SequenceBatch.model_json_schema()
    user = json.dumps({
        "project": ctx["project"],
        "strategy": {k: strategy.get(k) for k in ["production_type", "format", "narrative_pacing", "emotional_tone"]},
        "narrative_structure": ctx.get("narrative_structure", []),
        "emotional_progression": ctx.get("emotional_progression", []),
        "events": [{"id": e.get("id"), "sequence_number": e.get("sequence_number"), "title": e.get("title"), "description": e.get("description"), "narrative_position": e.get("narrative_position"), "importance": e.get("importance")} for e in events],
    }, ensure_ascii=False)
    out = _llm_json(model, SEQUENCE_SYSTEM, user, "narrative_sequences", schema)
    batch = SequenceBatch.model_validate(out)
    valid_ids = {e.get("id") for e in events if e.get("id")}
    seqs = []
    covered: set[str] = set()
    for s in batch.sequences:
        ids = [eid for eid in s.event_ids if eid in valid_ids]
        covered.update(ids)
        seqs.append({**s.model_dump(), "event_ids": ids})
    # ensure every event is covered
    missing = [e.get("id") for e in events if e.get("id") and e.get("id") not in covered]
    if missing:
        if seqs:
            seqs[-1]["event_ids"] = list(dict.fromkeys(seqs[-1]["event_ids"] + missing))
        else:
            seqs.append({"sequence_number": 1, "title": "Main Sequence", "act": "Act 1", "summary": ctx.get("summary", ""), "purpose": "Cover all narrative events.", "dramatic_progression": "", "emotional_progression": "", "conflict_progression": "", "event_ids": missing, "confidence": 0.5})
    for i, s in enumerate(seqs, start=1):
        s["sequence_number"] = i
    return seqs

def generate_scenes_for_sequence(ctx: dict[str, Any], strategy: dict[str, Any], sequence: dict[str, Any], model: str) -> list[dict[str, Any]]:
    events = [e for e in ctx.get("narrative_events", []) if e.get("id") in set(sequence.get("event_ids", []))]
    if not events:
        # still create one scene
        events = ctx.get("narrative_events", [])[:1]
    schema = SceneBatch.model_json_schema()
    user = json.dumps({
        "project": ctx["project"],
        "strategy": {k: strategy.get(k) for k in ["production_type","format","visual_style","cinematic_language","narrative_pacing","emotional_tone","aspect_ratio"]},
        "sequence": sequence,
        "events": events,
        "characters": ctx.get("characters", []),
        "locations": ctx.get("locations", []),
        "objects": ctx.get("objects", []),
    }, ensure_ascii=False)
    out = _llm_json(model, SCENE_SYSTEM, user, "scene_breakdown", schema)
    batch = SceneBatch.model_validate(out)
    valid_event_ids = {e.get("id") for e in ctx.get("narrative_events", []) if e.get("id")}
    valid_loc_ids = {l.get("id") for l in ctx.get("locations", []) if l.get("id")}
    valid_char_ids = {c.get("id") for c in ctx.get("characters", []) if c.get("id")}
    valid_obj_ids = {o.get("id") for o in ctx.get("objects", []) if o.get("id")}
    scenes = []
    covered: set[str] = set()
    for sc in batch.scenes:
        d = sc.model_dump()
        d["source_event_ids"] = [eid for eid in d.get("source_event_ids", []) if eid in valid_event_ids]
        if d.get("location_id") not in valid_loc_ids:
            # try to infer from events
            ev_locs = [e.get("location", {}).get("id") if isinstance(e.get("location"), dict) else None for e in events]
            d["location_id"] = next((x for x in ev_locs if x in valid_loc_ids), (next(iter(valid_loc_ids)) if valid_loc_ids else None))
        d["character_ids"] = [cid for cid in d.get("character_ids", []) if cid in valid_char_ids]
        d["object_ids"] = [oid for oid in d.get("object_ids", []) if oid in valid_obj_ids]
        covered.update(d["source_event_ids"])
        scenes.append(d)
    missing = [e.get("id") for e in events if e.get("id") and e.get("id") not in covered]
    if missing and scenes:
        scenes[-1]["source_event_ids"] = list(dict.fromkeys(scenes[-1]["source_event_ids"] + missing))
    elif missing and not scenes:
        e = events[0]
        loc = e.get("location_id")
        scenes = [{"sequence_number": sequence.get("sequence_number",1), "scene_number": 1, "title": e.get("title") or "Scene 1", "purpose": "Convey the event.", "summary": e.get("description",""), "source_event_ids": missing, "location_id": loc if loc in valid_loc_ids else None, "interior_exterior":"unknown","time_of_day":"unknown","weather":"unknown","character_ids":[], "object_ids":[], "main_action": e.get("description",""), "emotional_objective":"", "visual_description": e.get("description",""), "scene_opening":"", "scene_ending":"", "estimated_duration_seconds": 20, "continuity_requirements":[], "production_complexity":"medium", "source_evidence":[e.get("source_text","")][:1], "confidence":0.5}]
    for i, sc in enumerate(scenes, start=1):
        sc["scene_number"] = i
        sc["sequence_number"] = sequence.get("sequence_number", 1)
    return scenes


def generate_shots_for_scene(ctx: dict[str, Any], strategy: dict[str, Any], scene: dict[str, Any], model: str) -> list[dict[str, Any]]:
    schema = ShotBatch.model_json_schema()
    user = json.dumps({
        "project": ctx["project"],
        "strategy": {k: strategy.get(k) for k in ["visual_style","cinematic_language","camera_philosophy","emotional_tone","aspect_ratio"]},
        "scene": scene,
        "characters": [c for c in ctx.get("characters", []) if c.get("id") in set(scene.get("character_ids", []))] or ctx.get("characters", [])[:4],
        "locations": [l for l in ctx.get("locations", []) if l.get("id") == scene.get("location_id")] or ctx.get("locations", [])[:1],
        "objects": [o for o in ctx.get("objects", []) if o.get("id") in set(scene.get("object_ids", []))] or [],
    }, ensure_ascii=False)
    out = _llm_json(model, SHOT_SYSTEM, user, "shot_breakdown", schema)
    batch = ShotBatch.model_validate(out)
    valid_char_ids = {c.get("id") for c in ctx.get("characters", []) if c.get("id")}
    valid_obj_ids = {o.get("id") for o in ctx.get("objects", []) if o.get("id")}
    valid_loc_ids = {l.get("id") for l in ctx.get("locations", []) if l.get("id")}
    shots = []
    for sh in batch.shots:
        d = sh.model_dump()
        d["character_ids"] = [cid for cid in d.get("character_ids", []) if cid in valid_char_ids]
        d["object_ids"] = [oid for oid in d.get("object_ids", []) if oid in valid_obj_ids]
        if d.get("location_id") not in valid_loc_ids:
            d["location_id"] = scene.get("location_id")
        if not d.get("generation_prompt"):
            d["generation_prompt"] = f"{d.get('shot_type','Shot')} of {d.get('subject') or scene.get('title')}. {d.get('visual_description') or scene.get('visual_description','')}. {d.get('lighting','')}. {strategy.get('visual_style','')}".strip()
        shots.append(d)
    if not shots:
        shots = [{"shot_number":1,"title":scene.get("title","Establishing shot"),"purpose":"Establish the scene.","shot_type":"Establishing Shot","camera_angle":"eye level","camera_movement":"static","lens_suggestion":"35mm","framing":"wide","subject":scene.get("title","scene"),"subject_position":"center","character_ids":scene.get("character_ids",[]),"character_actions":[],"character_expressions":[],"location_id":scene.get("location_id"),"object_ids":scene.get("object_ids",[]),"background":scene.get("visual_description",""),"foreground":"","lighting":strategy.get("lighting_direction",""),"composition":"rule of thirds","visual_description":scene.get("visual_description",""),"dialogue_reference":"","narration_reference":"","estimated_duration_seconds":5,"entry_condition":"scene start","exit_condition":"action begins","transition":"cut","generation_prompt":scene.get("visual_description",scene.get("title","")),"continuity_requirements":[]}]
    for i, sh in enumerate(shots, start=1):
        sh["shot_number"] = i
    return shots


def generate_performances_for_scene(ctx: dict[str, Any], scene: dict[str, Any], shots: list[dict[str, Any]], model: str) -> list[dict[str, Any]]:
    chars = [c for c in ctx.get("characters", []) if c.get("id") in set(scene.get("character_ids", []))]
    if not chars:
        return []
    schema = PerformanceBatch.model_json_schema()
    user = json.dumps({
        "scene": {"id": scene.get("id"), "title": scene.get("title"), "summary": scene.get("summary"), "main_action": scene.get("main_action"), "emotional_objective": scene.get("emotional_objective"), "character_ids": scene.get("character_ids", [])},
        "shots": [{"shot_number": s.get("shot_number"), "title": s.get("title"), "purpose": s.get("purpose"), "subject": s.get("subject"), "character_ids": s.get("character_ids", []), "visual_description": s.get("visual_description")} for s in shots],
        "characters": chars,
    }, ensure_ascii=False)
    out = _llm_json(model, PERF_SYSTEM, user, "character_performance", schema)
    batch = PerformanceBatch.model_validate(out)
    valid = {c.get("id") for c in chars}
    shot_nums = {s.get("shot_number") for s in shots}
    perfs = []
    for p in batch.performances:
        d = p.model_dump()
        if d.get("character_id") not in valid:
            continue
        if d.get("shot_number") not in shot_nums:
            d["shot_number"] = None
        perfs.append(d)
    return perfs


def generate_cinematography_for_scene(ctx: dict[str, Any], strategy: dict[str, Any], scene: dict[str, Any], shots: list[dict[str, Any]], model: str) -> list[dict[str, Any]]:
    schema = CinematographyBatch.model_json_schema()
    user = json.dumps({
        "strategy": {k: strategy.get(k) for k in ["visual_style","cinematic_language","camera_philosophy","lighting_direction","colour_palette","emotional_tone"]},
        "scene": {"id": scene.get("id"), "title": scene.get("title"), "emotional_objective": scene.get("emotional_objective"), "visual_description": scene.get("visual_description")},
        "shots": [{"shot_number": s.get("shot_number"), "title": s.get("title"), "shot_type": s.get("shot_type"), "purpose": s.get("purpose"), "camera_angle": s.get("camera_angle"), "camera_movement": s.get("camera_movement"), "visual_description": s.get("visual_description")} for s in shots],
    }, ensure_ascii=False)
    out = _llm_json(model, CINE_SYSTEM, user, "cinematography_direction", schema)
    batch = CinematographyBatch.model_validate(out)
    shot_nums = {s.get("shot_number") for s in shots}
    dirs = []
    for d in batch.directions:
        row = d.model_dump()
        if row.get("shot_number") not in shot_nums:
            row["shot_number"] = None
        dirs.append(row)
    return dirs

# ---------------------------------------------------------------------------
# Persistence / orchestration
# ---------------------------------------------------------------------------

def _get_or_create_production_blueprint(project_id: str, source_cb: dict[str, Any]) -> ProductionBlueprint:
    with Session.begin() as s:
        row = s.scalar(select(ProductionBlueprint).where(ProductionBlueprint.project_id == project_id))
        if row is None:
            row = ProductionBlueprint(project_id=project_id, source_creative_blueprint_id=source_cb["blueprint_id"], source_creative_blueprint_version=source_cb["version"], current_version=0, approval_status="DRAFT", validation_status="VALID")
            s.add(row)
            s.flush()
        else:
            row.source_creative_blueprint_id = source_cb["blueprint_id"]
            row.source_creative_blueprint_version = source_cb["version"]
            row.updated_at = utcnow()
        return_id = row.id
    with Session() as s:
        return s.get(ProductionBlueprint, return_id)


def _clear_generated(project_id: str, blueprint_id: str, *, keep_approved: bool = False) -> None:
    with Session.begin() as s:
        def del_model(model, extra=None):
            q = select(model).where(model.project_id == project_id, model.blueprint_id == blueprint_id)
            rows = list(s.scalars(q))
            for r in rows:
                if keep_approved and getattr(r, "approval_status", "") == "APPROVED":
                    continue
                if extra and not extra(r):
                    continue
                s.delete(r)
        # order matters for FKs
        for m in (ContinuityCheck, ProductionAssetRequirement, ShotPerformance, CinematographyDirection, ProductionShot, ProductionScene, NarrativeSequence, ProductionStrategy):
            del_model(m)


def _stage_get_or_create(run_id: str, stage_name: str) -> ProductionRunStage:
    with Session.begin() as s:
        row = s.scalar(select(ProductionRunStage).where(ProductionRunStage.run_id == run_id, ProductionRunStage.stage_name == stage_name))
        if row is None:
            row = ProductionRunStage(run_id=run_id, stage_name=stage_name, status="PENDING")
            s.add(row); s.flush()
        return_id = row.id
    with Session() as s:
        return s.get(ProductionRunStage, return_id)


def _stage_mark(run_id: str, stage_name: str, status: str, *, output: Any = None, error: str = "") -> None:
    with Session.begin() as s:
        row = s.scalar(select(ProductionRunStage).where(ProductionRunStage.run_id == run_id, ProductionRunStage.stage_name == stage_name))
        if row is None:
            row = ProductionRunStage(run_id=run_id, stage_name=stage_name, status=status)
            s.add(row); s.flush()
        row.status = status
        if status == "RUNNING":
            row.started_at = utcnow()
            row.error_message = ""
        if status in ("COMPLETED", "FAILED", "SKIPPED"):
            row.completed_at = utcnow()
        if output is not None:
            row.output_json = _jd(output)
        if error:
            row.error_message = error[:4000]
        run = s.get(ProductionRun, run_id)
        if run:
            run.current_stage = stage_name
            run.updated_at = utcnow()
            if status == "FAILED":
                run.status = "FAILED"
                run.error_message = error[:4000]
            elif status == "RUNNING":
                run.status = "RUNNING"


def _load_stage_output(run_id: str, stage_name: str) -> Any:
    with Session() as s:
        row = s.scalar(select(ProductionRunStage).where(ProductionRunStage.run_id == run_id, ProductionRunStage.stage_name == stage_name))
        if not row or row.status != "COMPLETED":
            return None
        return _json(row.output_json, None)


def _save_strategy(project_id: str, blueprint_id: str, source_cb_id: str, data: dict[str, Any]) -> ProductionStrategy:
    with Session.begin() as s:
        row = s.scalar(select(ProductionStrategy).where(ProductionStrategy.blueprint_id == blueprint_id))
        if row is None:
            row = ProductionStrategy(project_id=project_id, blueprint_id=blueprint_id, source_creative_blueprint_id=source_cb_id)
            s.add(row); s.flush()
        else:
            row.version += 1
        for k in ["production_type","format","target_audience","target_duration","aspect_ratio","visual_style","art_direction","cinematic_language","narrative_pacing","emotional_tone","lighting_direction","camera_philosophy","scene_complexity"]:
            if k in data and data[k] is not None:
                setattr(row, k, str(data[k]))
        row.colour_palette = _jd(data.get("colour_palette") or [])
        row.production_constraints = _jd(data.get("production_constraints") or [])
        row.creative_assumptions = _jd(data.get("creative_assumptions") or [])
        row.payload_json = _jd(data)
        row.updated_at = utcnow()
        rid = row.id
    with Session() as s:
        return s.get(ProductionStrategy, rid)


def _replace_sequences(project_id: str, blueprint_id: str, seqs: list[dict[str, Any]], *, keep_approved: bool = True) -> list[NarrativeSequence]:
    with Session.begin() as s:
        existing = list(s.scalars(select(NarrativeSequence).where(NarrativeSequence.blueprint_id == blueprint_id).order_by(NarrativeSequence.sequence_number)))
        keep = {r.id for r in existing if keep_approved and r.approval_status == "APPROVED"}
        for r in existing:
            if r.id not in keep:
                s.delete(r)
        for d in seqs:
            row = NarrativeSequence(project_id=project_id, blueprint_id=blueprint_id, sequence_number=int(d.get("sequence_number",1)), title=d.get("title") or f"Sequence {d.get('sequence_number',1)}", act=d.get("act",""), summary=d.get("summary",""), purpose=d.get("purpose",""), dramatic_progression=d.get("dramatic_progression",""), emotional_progression=d.get("emotional_progression",""), conflict_progression=d.get("conflict_progression",""), event_ids_json=_jd(d.get("event_ids",[])), source_refs_json=_jd(d.get("source_refs",[])), confidence=float(d.get("confidence",0.7) or 0.7))
            s.add(row)
    with Session() as s:
        return list(s.scalars(select(NarrativeSequence).where(NarrativeSequence.blueprint_id == blueprint_id).order_by(NarrativeSequence.sequence_number)))


def _replace_scenes(project_id: str, blueprint_id: str, scenes: list[dict[str, Any]], seq_map: dict[int,str], *, keep_approved: bool = True) -> list[ProductionScene]:
    with Session.begin() as s:
        existing = list(s.scalars(select(ProductionScene).where(ProductionScene.blueprint_id == blueprint_id).order_by(ProductionScene.scene_number)))
        keep = {r.id for r in existing if keep_approved and r.approval_status == "APPROVED"}
        # delete dependent rows for scenes being replaced
        for r in existing:
            if r.id in keep: continue
            for model in (ContinuityCheck, ProductionAssetRequirement, ShotPerformance, CinematographyDirection, ProductionShot):
                for child in list(s.scalars(select(model).where(model.scene_id == r.id))):
                    if getattr(child, 'approval_status', '') == 'APPROVED':
                        continue
                    s.delete(child)
            s.delete(r)
        for d in scenes:
            seq_id = seq_map.get(int(d.get("sequence_number", 0))) or d.get("sequence_id")
            row = ProductionScene(project_id=project_id, blueprint_id=blueprint_id, sequence_id=seq_id, scene_number=int(d.get("scene_number",1)), title=d.get("title") or f"Scene {d.get('scene_number',1)}", purpose=d.get("purpose",""), summary=d.get("summary",""), source_event_ids_json=_jd(d.get("source_event_ids",[])), location_id=d.get("location_id"), interior_exterior=d.get("interior_exterior","unknown"), time_of_day=d.get("time_of_day","unknown"), weather=d.get("weather","unknown"), character_ids_json=_jd(d.get("character_ids",[])), object_ids_json=_jd(d.get("object_ids",[])), main_action=d.get("main_action",""), emotional_objective=d.get("emotional_objective",""), visual_description=d.get("visual_description",""), scene_opening=d.get("scene_opening",""), scene_ending=d.get("scene_ending",""), estimated_duration_seconds=int(d.get("estimated_duration_seconds",0) or 0), continuity_requirements_json=_jd(d.get("continuity_requirements",[])), production_complexity=d.get("production_complexity","medium"), source_evidence_json=_jd(d.get("source_evidence",[])), confidence=float(d.get("confidence",0.7) or 0.7))
            s.add(row)
    with Session() as s:
        return list(s.scalars(select(ProductionScene).where(ProductionScene.blueprint_id == blueprint_id).order_by(ProductionScene.scene_number)))

def _replace_shots_for_scene(project_id: str, blueprint_id: str, scene_id: str, shots: list[dict[str, Any]], *, keep_approved: bool = True) -> list[ProductionShot]:
    with Session.begin() as s:
        existing = list(s.scalars(select(ProductionShot).where(ProductionShot.scene_id == scene_id).order_by(ProductionShot.shot_number)))
        keep = {r.id for r in existing if keep_approved and r.approval_status == "APPROVED"}
        for r in existing:
            if r.id in keep: continue
            for model in (ShotPerformance, CinematographyDirection):
                for child in list(s.scalars(select(model).where(model.shot_id == r.id))):
                    if getattr(child, 'approval_status', '') == 'APPROVED': continue
                    s.delete(child)
            for cc in list(s.scalars(select(ContinuityCheck).where((ContinuityCheck.from_shot_id==r.id)|(ContinuityCheck.to_shot_id==r.id)))):
                s.delete(cc)
            s.delete(r)
        for d in shots:
            row = ProductionShot(project_id=project_id, blueprint_id=blueprint_id, scene_id=scene_id, shot_number=int(d.get("shot_number",1)), title=d.get("title") or f"Shot {d.get('shot_number',1)}", purpose=d.get("purpose",""), shot_type=d.get("shot_type",""), camera_angle=d.get("camera_angle",""), camera_movement=d.get("camera_movement",""), lens_suggestion=d.get("lens_suggestion",""), framing=d.get("framing",""), subject=d.get("subject",""), subject_position=d.get("subject_position",""), character_ids_json=_jd(d.get("character_ids",[])), character_actions_json=_jd(d.get("character_actions",[])), character_expressions_json=_jd(d.get("character_expressions",[])), location_id=d.get("location_id"), object_ids_json=_jd(d.get("object_ids",[])), background=d.get("background",""), foreground=d.get("foreground",""), lighting=d.get("lighting",""), composition=d.get("composition",""), visual_description=d.get("visual_description",""), dialogue_reference=d.get("dialogue_reference",""), narration_reference=d.get("narration_reference",""), estimated_duration_seconds=int(d.get("estimated_duration_seconds",0) or 0), entry_condition=d.get("entry_condition",""), exit_condition=d.get("exit_condition",""), transition=d.get("transition","cut"), generation_prompt=d.get("generation_prompt",""), continuity_requirements_json=_jd(d.get("continuity_requirements",[])))
            s.add(row)
    with Session() as s:
        return list(s.scalars(select(ProductionShot).where(ProductionShot.scene_id == scene_id).order_by(ProductionShot.shot_number)))


def _replace_performances(project_id: str, blueprint_id: str, scene_id: str, shots_by_num: dict[int,str], perfs: list[dict[str, Any]], *, keep_approved: bool = True) -> None:
    with Session.begin() as s:
        existing = list(s.scalars(select(ShotPerformance).where(ShotPerformance.scene_id == scene_id)))
        for r in existing:
            if keep_approved and r.approval_status == 'APPROVED': continue
            s.delete(r)
        for d in perfs:
            s.add(ShotPerformance(project_id=project_id, blueprint_id=blueprint_id, scene_id=scene_id, shot_id=shots_by_num.get(d.get("shot_number")), character_id=d.get("character_id"), character_position=d.get("character_position",""), physical_action=d.get("physical_action",""), facial_expression=d.get("facial_expression",""), body_language=d.get("body_language",""), gesture=d.get("gesture",""), eye_direction=d.get("eye_direction",""), emotion=d.get("emotion",""), emotional_intensity=d.get("emotional_intensity","medium"), dialogue_delivery=d.get("dialogue_delivery",""), interaction_with_objects=d.get("interaction_with_objects",""), interaction_with_characters=d.get("interaction_with_characters",""), performance_notes=d.get("performance_notes",""), confidence=float(d.get("confidence",0.7) or 0.7)))


def _replace_cinematography(project_id: str, blueprint_id: str, scene_id: str, shots_by_num: dict[int,str], dirs: list[dict[str, Any]], *, keep_approved: bool = True) -> None:
    with Session.begin() as s:
        existing = list(s.scalars(select(CinematographyDirection).where(CinematographyDirection.scene_id == scene_id)))
        for r in existing:
            if keep_approved and r.approval_status == 'APPROVED': continue
            s.delete(r)
        for d in dirs:
            s.add(CinematographyDirection(project_id=project_id, blueprint_id=blueprint_id, scene_id=scene_id, shot_id=shots_by_num.get(d.get("shot_number")), camera_angle=d.get("camera_angle",""), camera_height=d.get("camera_height",""), camera_movement=d.get("camera_movement",""), camera_distance=d.get("camera_distance",""), lens_characteristics=d.get("lens_characteristics",""), focal_length_suggestion=d.get("focal_length_suggestion",""), depth_of_field=d.get("depth_of_field",""), composition=d.get("composition",""), lighting=d.get("lighting",""), contrast=d.get("contrast",""), colour_treatment=d.get("colour_treatment",""), focus=d.get("focus",""), visual_emphasis=d.get("visual_emphasis",""), narrative_justification=d.get("narrative_justification",""), emotional_justification=d.get("emotional_justification","")))


def build_asset_requirements(ctx: dict[str, Any], scenes: list[dict[str, Any]], shots: list[dict[str, Any]]) -> list[dict[str, Any]]:
    reqs = []
    by_char: dict[str, dict[str, Any]] = {}
    by_loc: dict[str, dict[str, Any]] = {}
    by_obj: dict[str, dict[str, Any]] = {}
    scene_ids_by_entity: dict[str, set[str]] = {}
    shot_ids_by_entity: dict[str, set[str]] = {}
    def add(ent_key, scene_id, shot_id=None):
        scene_ids_by_entity.setdefault(ent_key, set()).add(scene_id)
        if shot_id: shot_ids_by_entity.setdefault(ent_key, set()).add(shot_id)
    for sc in scenes:
        for cid in sc.get("character_ids", []): add(f"CHARACTER:{cid}", sc["id"])
        if sc.get("location_id"): add(f"LOCATION:{sc['location_id']}", sc["id"])
        for oid in sc.get("object_ids", []): add(f"OBJECT:{oid}", sc["id"])
    for sh in shots:
        for cid in sh.get("character_ids", []): add(f"CHARACTER:{cid}", sh["scene_id"], sh["id"])
        if sh.get("location_id"): add(f"LOCATION:{sh['location_id']}", sh["scene_id"], sh["id"])
        for oid in sh.get("object_ids", []): add(f"OBJECT:{oid}", sh["scene_id"], sh["id"])
    for c in ctx.get("characters", []):
        k=f"CHARACTER:{c['id']}"
        reqs.append({"asset_category":"character_reference","canonical_entity_type":"CHARACTER","canonical_entity_id":c["id"],"description":f"Reference for character {c.get('name','')}.","required_scene_ids":sorted(scene_ids_by_entity.get(k,[])),"required_shot_ids":sorted(shot_ids_by_entity.get(k,[])),"visual_characteristics":json.dumps(c.get('attributes',{}),ensure_ascii=False),"priority":"high","reuse_potential":"high","dependencies":[],"status":"required"})
    for l in ctx.get("locations", []):
        k=f"LOCATION:{l['id']}"
        reqs.append({"asset_category":"location_reference","canonical_entity_type":"LOCATION","canonical_entity_id":l["id"],"description":f"Reference for location {l.get('name','')}.","required_scene_ids":sorted(scene_ids_by_entity.get(k,[])),"required_shot_ids":sorted(shot_ids_by_entity.get(k,[])),"visual_characteristics":l.get('description','') or json.dumps(l.get('attributes',{}),ensure_ascii=False),"priority":"high","reuse_potential":"high","dependencies":[],"status":"required"})
    for o in ctx.get("objects", []):
        k=f"OBJECT:{o['id']}"
        reqs.append({"asset_category":"object_reference","canonical_entity_type":"OBJECT","canonical_entity_id":o["id"],"description":f"Reference for object {o.get('name','')}.","required_scene_ids":sorted(scene_ids_by_entity.get(k,[])),"required_shot_ids":sorted(shot_ids_by_entity.get(k,[])),"visual_characteristics":o.get('description','') or json.dumps(o.get('attributes',{}),ensure_ascii=False),"priority":"medium" if o.get('importance')!='high' else "high","reuse_potential":"medium","dependencies":[],"status":"required"})
    return reqs


def _replace_asset_requirements(project_id: str, blueprint_id: str, reqs: list[dict[str, Any]], *, keep_approved: bool = True) -> None:
    with Session.begin() as s:
        existing = list(s.scalars(select(ProductionAssetRequirement).where(ProductionAssetRequirement.blueprint_id == blueprint_id)))
        for r in existing:
            if keep_approved and r.approval_status == 'APPROVED': continue
            s.delete(r)
        for d in reqs:
            s.add(ProductionAssetRequirement(project_id=project_id, blueprint_id=blueprint_id, asset_category=d.get("asset_category","other"), canonical_entity_type=d.get("canonical_entity_type",""), canonical_entity_id=d.get("canonical_entity_id"), description=d.get("description",""), required_scene_ids_json=_jd(d.get("required_scene_ids",[])), required_shot_ids_json=_jd(d.get("required_shot_ids",[])), visual_characteristics=d.get("visual_characteristics",""), priority=d.get("priority","medium"), reuse_potential=d.get("reuse_potential","medium"), dependencies_json=_jd(d.get("dependencies",[])), status=d.get("status","required")))

def run_continuity_checks_for_blueprint(project_id: str, blueprint_id: str) -> list[ContinuityCheck]:
    with Session() as s:
        scenes = list(s.scalars(select(ProductionScene).where(ProductionScene.blueprint_id == blueprint_id).order_by(ProductionScene.scene_number)))
        shots = list(s.scalars(select(ProductionShot).where(ProductionShot.blueprint_id == blueprint_id).order_by(ProductionShot.scene_id, ProductionShot.shot_number)))
    shots_by_scene: dict[str, list[ProductionShot]] = {}
    for sh in shots:
        shots_by_scene.setdefault(sh.scene_id, []).append(sh)
    checks: list[dict[str, Any]] = []
    # scene-to-scene
    for a, b in zip(scenes, scenes[1:]):
        a_chars = set(_json(a.character_ids_json, [])); b_chars = set(_json(b.character_ids_json, []))
        a_objs = set(_json(a.object_ids_json, [])); b_objs = set(_json(b.object_ids_json, []))
        if a.location_id and b.location_id and a.location_id == b.location_id and a.time_of_day != b.time_of_day and 'unknown' not in (a.time_of_day, b.time_of_day):
            checks.append({"from_scene_id":a.id,"to_scene_id":b.id,"category":"time_of_day","severity":"warning","warning":"Time of day changes within same location without explicit transition.","explanation":f"Scene {a.scene_number} is {a.time_of_day} but Scene {b.scene_number} is {b.time_of_day} at same location.","suggested_correction":"Add a transition scene or justify the time jump in scene opening.","affected_entity_ids":[a.location_id]})
        if a.location_id and b.location_id and a.location_id != b.location_id and not b.scene_opening and not b.visual_description:
            checks.append({"from_scene_id":a.id,"to_scene_id":b.id,"category":"location_transition","severity":"info","warning":"Location changes without a clear establishing description.","explanation":f"Scene {a.scene_number} and {b.scene_number} use different locations.","suggested_correction":"Add an establishing opening/visual description for the new location.","affected_entity_ids":[a.location_id,b.location_id]})
        # object disappears abruptly
        missing_objs = (a_objs - b_objs)
        if missing_objs and a.location_id == b.location_id and a.location_id:
            checks.append({"from_scene_id":a.id,"to_scene_id":b.id,"category":"object_continuity","severity":"info","warning":"Objects present in previous scene are not listed in next scene at same location.","explanation":f"Objects {sorted(missing_objs)} are not carried forward.","suggested_correction":"Confirm whether objects remain, are removed, or should be listed for continuity.","affected_entity_ids":sorted(missing_objs)})
        # character appears in incompatible positions (basic: same time/location but not listed though action references?) skip complex semantic
    # shot-to-shot within scene
    for scene in scenes:
        sshots = shots_by_scene.get(scene.id, [])
        for a,b in zip(sshots, sshots[1:]):
            a_chars = set(_json(a.character_ids_json, [])); b_chars = set(_json(b.character_ids_json, []))
            a_objs = set(_json(a.object_ids_json, [])); b_objs = set(_json(b.object_ids_json, []))
            if a.location_id and b.location_id and a.location_id != b.location_id:
                checks.append({"from_scene_id":scene.id,"to_scene_id":scene.id,"from_shot_id":a.id,"to_shot_id":b.id,"category":"location","severity":"warning","warning":"Location changes between shots in the same scene.","explanation":f"Shot {a.shot_number} and {b.shot_number} reference different locations.","suggested_correction":"Align shot locations or split into separate scenes.","affected_entity_ids":[a.location_id,b.location_id]})
            if a_chars and b_chars and a_chars.isdisjoint(b_chars) and not (set(['Establishing Shot','Insert Shot']) & {a.shot_type, b.shot_type}):
                # not necessarily error; flag as info
                pass
            missing = a_objs - b_objs
            if missing and a.shot_type not in ('Insert Shot',) and b.shot_type not in ('Insert Shot',):
                checks.append({"from_scene_id":scene.id,"to_scene_id":scene.id,"from_shot_id":a.id,"to_shot_id":b.id,"category":"object_position","severity":"info","warning":"Object disappears between adjacent shots.","explanation":f"Objects {sorted(missing)} appear in shot {a.shot_number} but not shot {b.shot_number}.","suggested_correction":"Carry object forward or mark it as removed in action/continuity notes.","affected_entity_ids":sorted(missing)})
            if a.transition == 'cut' and a.exit_condition and b.entry_condition and a.exit_condition != b.entry_condition:
                checks.append({"from_scene_id":scene.id,"to_scene_id":scene.id,"from_shot_id":a.id,"to_shot_id":b.id,"category":"action_continuity","severity":"warning","warning":"Shot exit/entry continuity mismatch.","explanation":f"Shot {a.shot_number} exits with '{a.exit_condition}' but shot {b.shot_number} enters with '{b.entry_condition}'.","suggested_correction":"Align entry/exit conditions or adjust transition.","affected_entity_ids":[]})
    with Session.begin() as s:
        # remove old non-approved checks
        for r in list(s.scalars(select(ContinuityCheck).where(ContinuityCheck.blueprint_id == blueprint_id))):
            if r.approval_status == 'APPROVED':
                continue
            s.delete(r)
        rows = []
        for d in checks:
            row = ContinuityCheck(project_id=project_id, blueprint_id=blueprint_id, from_scene_id=d.get('from_scene_id'), to_scene_id=d.get('to_scene_id'), from_shot_id=d.get('from_shot_id'), to_shot_id=d.get('to_shot_id'), category=d.get('category',''), severity=d.get('severity','warning'), warning=d.get('warning',''), explanation=d.get('explanation',''), suggested_correction=d.get('suggested_correction',''), affected_entity_ids_json=_jd(d.get('affected_entity_ids',[])))
            s.add(row); rows.append(row)
        s.flush()
        ids = [r.id for r in rows]
    with Session() as s:
        return list(s.scalars(select(ContinuityCheck).where(ContinuityCheck.blueprint_id == blueprint_id).order_by(ContinuityCheck.created_at)))

def _validate_production(project_id: str, blueprint_id: str) -> dict[str, Any]:
    with Session() as s:
        scenes = list(s.scalars(select(ProductionScene).where(ProductionScene.blueprint_id == blueprint_id).order_by(ProductionScene.scene_number)))
        shots = list(s.scalars(select(ProductionShot).where(ProductionShot.blueprint_id == blueprint_id)))
        sequences = list(s.scalars(select(NarrativeSequence).where(NarrativeSequence.blueprint_id == blueprint_id)))
        strategy = s.scalar(select(ProductionStrategy).where(ProductionStrategy.blueprint_id == blueprint_id))
        continuity = list(s.scalars(select(ContinuityCheck).where(ContinuityCheck.blueprint_id == blueprint_id)))
        asset_reqs = list(s.scalars(select(ProductionAssetRequirement).where(ProductionAssetRequirement.blueprint_id == blueprint_id)))
        chars = {x for (x,) in s.execute(select(Character.id).where(Character.project_id==project_id)).all()}
        locs = {x for (x,) in s.execute(select(Location.id).where(Location.project_id==project_id)).all()}
        objs = {x for (x,) in s.execute(select(ObjectEntity.id).where(ObjectEntity.project_id==project_id)).all()}
        events = {x for (x,) in s.execute(select(NarrativeEvent.id).where(NarrativeEvent.project_id==project_id)).all()}
    errors = []
    warnings = []
    if not strategy: errors.append("Production strategy is missing.")
    if not sequences: errors.append("No narrative sequences exist.")
    if not scenes: errors.append("No scenes exist.")
    scene_ids = {sc.id for sc in scenes}
    seq_ids = {sq.id for sq in sequences}
    seen_scene_nums = set()
    for sc in scenes:
        if sc.scene_number in seen_scene_nums: errors.append(f"Duplicate scene number {sc.scene_number}.")
        seen_scene_nums.add(sc.scene_number)
        if sc.sequence_id and sc.sequence_id not in seq_ids: errors.append(f"Scene {sc.scene_number} references missing sequence {sc.sequence_id}.")
        for eid in _json(sc.source_event_ids_json, []):
            if eid not in events: errors.append(f"Scene {sc.scene_number} references missing event {eid}.")
        if sc.location_id and sc.location_id not in locs: errors.append(f"Scene {sc.scene_number} references missing location {sc.location_id}.")
        for cid in _json(sc.character_ids_json, []):
            if cid not in chars: errors.append(f"Scene {sc.scene_number} references missing character {cid}.")
        for oid in _json(sc.object_ids_json, []):
            if oid not in objs: errors.append(f"Scene {sc.scene_number} references missing object {oid}.")
    seen_shot_keys = set()
    shots_by_scene: dict[str, list[ProductionShot]] = {}
    for sh in shots:
        if sh.scene_id not in scene_ids: errors.append(f"Shot {sh.id} references missing scene {sh.scene_id}.")
        key=(sh.scene_id, sh.shot_number)
        if key in seen_shot_keys: errors.append(f"Duplicate shot number {sh.shot_number} in scene {sh.scene_id}.")
        seen_shot_keys.add(key)
        shots_by_scene.setdefault(sh.scene_id, []).append(sh)
        if sh.location_id and sh.location_id not in locs: errors.append(f"Shot {sh.shot_number} references missing location {sh.location_id}.")
        for cid in _json(sh.character_ids_json, []):
            if cid not in chars: errors.append(f"Shot {sh.shot_number} references missing character {cid}.")
        for oid in _json(sh.object_ids_json, []):
            if oid not in objs: errors.append(f"Shot {sh.shot_number} references missing object {oid}.")
    for sc in scenes:
        if not shots_by_scene.get(sc.id): errors.append(f"Scene {sc.scene_number} has no shots.")
    # event coverage
    covered_events = set()
    for sc in scenes:
        covered_events.update(_json(sc.source_event_ids_json, []))
    uncovered = sorted(events - covered_events)
    if uncovered:
        warnings.append(f"{len(uncovered)} narrative event(s) are not covered by any scene.")
    unresolved = [c.warning for c in continuity if c.severity in ('warning','error') and c.approval_status != 'APPROVED']
    if unresolved:
        warnings.append(f"{len(unresolved)} unresolved continuity warning(s).")
    status = 'INVALID' if errors else ('NEEDS_REVIEW' if warnings else 'VALID')
    return {"status": status, "errors": errors, "warnings": warnings, "unresolved_continuity_warnings": len(unresolved), "uncovered_event_ids": uncovered}


def assemble_production_blueprint_payload(project_id: str, blueprint_id: str) -> dict[str, Any]:
    with Session() as s:
        project = s.get(Project, project_id)
        bp = s.get(ProductionBlueprint, blueprint_id)
        if not project or not bp: raise HTTPException(404, 'Production blueprint not found')
        strategy = s.scalar(select(ProductionStrategy).where(ProductionStrategy.blueprint_id == blueprint_id))
        sequences = list(s.scalars(select(NarrativeSequence).where(NarrativeSequence.blueprint_id == blueprint_id).order_by(NarrativeSequence.sequence_number)))
        scenes = list(s.scalars(select(ProductionScene).where(ProductionScene.blueprint_id == blueprint_id).order_by(ProductionScene.scene_number)))
        shots = list(s.scalars(select(ProductionShot).where(ProductionShot.blueprint_id == blueprint_id).order_by(ProductionShot.shot_number)))
        perfs = list(s.scalars(select(ShotPerformance).where(ShotPerformance.blueprint_id == blueprint_id)))
        cines = list(s.scalars(select(CinematographyDirection).where(CinematographyDirection.blueprint_id == blueprint_id)))
        continuity = list(s.scalars(select(ContinuityCheck).where(ContinuityCheck.blueprint_id == blueprint_id).order_by(ContinuityCheck.created_at)))
        assets = list(s.scalars(select(ProductionAssetRequirement).where(ProductionAssetRequirement.blueprint_id == blueprint_id)))
        cb = _load_approved_creative_blueprint(project_id)
    validation = _validate_production(project_id, blueprint_id)
    # unresolved decisions from phase2 + continuity
    unresolved = list(cb['payload'].get('unresolved_decisions') or [])
    for c in continuity:
        if c.approval_status != 'APPROVED':
            unresolved.append(f"Continuity: {c.warning}")
    # dedupe preserve order
    seen=set(); unresolved2=[]
    for u in unresolved:
        if u not in seen: seen.add(u); unresolved2.append(u)
    return {
        "schema_version": "1.0",
        "project_information": {"id": project.id, "name": project.project_name, "production_type": project.production_type, "language": project.language, "target_audience": project.target_audience, "visual_style": project.visual_style, "operating_mode": project.operating_mode},
        "source_creative_blueprint_reference": {"id": cb['blueprint_id'], "version": cb['version'], "approval_status": cb['approval_status'], "validation_status": cb['validation_status']},
        "production_strategy": _strategy_dict(strategy) if strategy else None,
        "narrative_organization": {"sequences": [_sequence_dict(x) for x in sequences]},
        "sequence_registry": [_sequence_dict(x) for x in sequences],
        "scene_registry": [_scene_dict(x) for x in scenes],
        "shot_registry": [_shot_dict(x) for x in shots],
        "camera_and_cinematography": [_cinematography_dict(x) for x in cines],
        "character_performance": [_performance_dict(x) for x in perfs],
        "continuity_requirements": [_continuity_dict(x) for x in continuity],
        "production_asset_requirements": [_asset_req_dict(x) for x in assets],
        "unresolved_decisions": unresolved2,
        "validation_report": validation,
        "approval_information": {"status": bp.approval_status},
        "version_information": {"blueprint_id": bp.id, "current_version": bp.current_version, "updated_at": bp.updated_at.isoformat()},
    }

def _new_blueprint_version(project_id: str, blueprint_id: str, *, created_by: str = 'system') -> dict[str, Any]:
    payload = assemble_production_blueprint_payload(project_id, blueprint_id)
    with Session.begin() as s:
        bp = s.get(ProductionBlueprint, blueprint_id)
        bp.current_version = int(bp.current_version or 0) + 1
        bp.validation_status = payload['validation_report']['status']
        bp.updated_at = utcnow()
        s.add(ProductionBlueprintVersion(blueprint_id=blueprint_id, version=bp.current_version, payload_json=_jd(payload), created_by=created_by))
        v = bp.current_version
    payload['version_information']['current_version'] = v
    return payload


def _run_stage(run_id: str, name: str, fn):
    existing = _load_stage_output(run_id, name)
    if existing is not None:
        return existing
    _stage_mark(run_id, name, 'RUNNING')
    try:
        out = fn()
        _stage_mark(run_id, name, 'COMPLETED', output=out)
        return out
    except Exception as e:
        _stage_mark(run_id, name, 'FAILED', error=str(e))
        raise


def orchestrate_production(project_id: str, req: GenerateRequest) -> dict[str, Any]:
    project = _require_project(project_id)
    source_cb = _load_approved_creative_blueprint(project_id)
    ctx = _phase2_context(project_id)
    model = _resolve_model(req.model_id)
    bp = _get_or_create_production_blueprint(project_id, source_cb)

    # resume existing run for same blueprint version unless force
    run = None
    with Session() as s:
        q = select(ProductionRun).where(ProductionRun.project_id==project_id, ProductionRun.source_blueprint_id==source_cb['blueprint_id'], ProductionRun.source_blueprint_version==source_cb['version']).order_by(ProductionRun.created_at.desc())
        run = s.scalar(q)
        if run and (req.force or (not req.resume) or run.status == 'COMPLETED'):
            run = None
    if run is None:
        with Session.begin() as s:
            run = ProductionRun(project_id=project_id, source_blueprint_id=source_cb['blueprint_id'], source_blueprint_version=source_cb['version'], model_id=model, status='RUNNING', current_stage='start', options_json=_jd(req.model_dump()))
            s.add(run); s.flush(); run_id = run.id
    else:
        run_id = run.id
        with Session.begin() as s:
            r=s.get(ProductionRun, run_id); r.status='RUNNING'; r.error_message=''; r.updated_at=utcnow(); r.model_id=model

    # If force, clear generated non-approved data and reset stages
    if req.force:
        _clear_generated(project_id, bp.id, keep_approved=True)
        with Session.begin() as s:
            for st in list(s.scalars(select(ProductionRunStage).where(ProductionRunStage.run_id==run_id))):
                s.delete(st)

    def stage_strategy():
        data = generate_production_strategy(ctx, model)
        _save_strategy(project_id, bp.id, source_cb['blueprint_id'], data)
        return data
    strategy = _run_stage(run_id, 'strategy', stage_strategy)
    # ensure strategy row exists (resume case)
    if not isinstance(strategy, dict):
        strategy = _json(strategy, {})
    _save_strategy(project_id, bp.id, source_cb['blueprint_id'], strategy)

    def stage_sequences():
        seqs = generate_narrative_sequences(ctx, strategy, model)
        rows = _replace_sequences(project_id, bp.id, seqs, keep_approved=True)
        return [_sequence_dict(r) for r in rows]
    seqs_out = _run_stage(run_id, 'sequences', stage_sequences)
    seq_rows = {int(s['sequence_number']): s['id'] for s in seqs_out} if isinstance(seqs_out, list) else {}

    def stage_scenes():
        all_scenes = []
        for seq in (seqs_out if isinstance(seqs_out,list) else []):
            scenes = generate_scenes_for_sequence(ctx, strategy, seq, model)
            for sc in scenes: sc['sequence_number'] = seq.get('sequence_number')
            all_scenes.extend(scenes)
        # normalize scene numbers globally
        for i, sc in enumerate(all_scenes, start=1): sc['scene_number']=i
        rows = _replace_scenes(project_id, bp.id, all_scenes, seq_rows, keep_approved=True)
        return [_scene_dict(r) for r in rows]
    scenes_out = _run_stage(run_id, 'scenes', stage_scenes)

    def stage_shots():
        # per scene, skip approved scenes that already have shots unless force? keep approved shots handled by replace
        result = []
        for sc in (scenes_out if isinstance(scenes_out,list) else []):
            shots = generate_shots_for_scene(ctx, strategy, sc, model)
            rows = _replace_shots_for_scene(project_id, bp.id, sc['id'], shots, keep_approved=True)
            result.append({'scene_id': sc['id'], 'shots': [_shot_dict(r) for r in rows]})
        return result
    shots_out = _run_stage(run_id, 'shots', stage_shots)

    # map shot numbers by scene
    def _scene_shots(scene_id):
        with Session() as s:
            rows = list(s.scalars(select(ProductionShot).where(ProductionShot.scene_id==scene_id).order_by(ProductionShot.shot_number)))
            return [_shot_dict(r) for r in rows], {r.shot_number:r.id for r in rows}

    def stage_performance():
        total=0
        for sc in (scenes_out if isinstance(scenes_out,list) else []):
            shots_list, shots_by_num = _scene_shots(sc['id'])
            perfs = generate_performances_for_scene(ctx, sc, shots_list, model)
            _replace_performances(project_id, bp.id, sc['id'], shots_by_num, perfs, keep_approved=True)
            total += len(perfs)
        return {"performance_records": total}
    _run_stage(run_id, 'performance', stage_performance)

    def stage_cinematography():
        total=0
        for sc in (scenes_out if isinstance(scenes_out,list) else []):
            shots_list, shots_by_num = _scene_shots(sc['id'])
            dirs = generate_cinematography_for_scene(ctx, strategy, sc, shots_list, model)
            _replace_cinematography(project_id, bp.id, sc['id'], shots_by_num, dirs, keep_approved=True)
            total += len(dirs)
        return {"cinematography_records": total}
    _run_stage(run_id, 'cinematography', stage_cinematography)

    def stage_continuity():
        rows = run_continuity_checks_for_blueprint(project_id, bp.id)
        return {"checks": len(rows)}
    _run_stage(run_id, 'continuity', stage_continuity)

    def stage_assets():
        with Session() as s:
            scene_rows = list(s.scalars(select(ProductionScene).where(ProductionScene.blueprint_id==bp.id)))
            shot_rows = list(s.scalars(select(ProductionShot).where(ProductionShot.blueprint_id==bp.id)))
        reqs = build_asset_requirements(ctx, [_scene_dict(r) for r in scene_rows], [_shot_dict(r) for r in shot_rows])
        _replace_asset_requirements(project_id, bp.id, reqs, keep_approved=True)
        return {"asset_requirements": len(reqs)}
    _run_stage(run_id, 'asset_requirements', stage_assets)

    payload = _new_blueprint_version(project_id, bp.id, created_by='system')
    with Session.begin() as s:
        r=s.get(ProductionRun, run_id); r.status='COMPLETED'; r.current_stage='completed'; r.completed_at=utcnow(); r.updated_at=utcnow()
    return {"run_id": run_id, "blueprint_id": bp.id, "version": payload['version_information']['current_version'], "payload": payload}

# ---------------------------------------------------------------------------
# API
# ---------------------------------------------------------------------------

@router.post('/api/v1/projects/{project_id}/production/generate')
def generate_production(project_id: str, req: GenerateRequest = GenerateRequest()):
    try:
        return orchestrate_production(project_id, req)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Production generation failed: {e}")


@router.get('/api/v1/projects/{project_id}/production')
def get_project_production(project_id: str):
    _require_project(project_id)
    source_cb = None
    try:
        source_cb = _load_approved_creative_blueprint(project_id)
    except HTTPException as e:
        source_cb = {"error": e.detail}
    with Session() as s:
        bp = s.scalar(select(ProductionBlueprint).where(ProductionBlueprint.project_id==project_id))
        if not bp:
            return {"production_blueprint": None, "versions": [], "source_creative_blueprint": source_cb, "components": None}
        versions = list(s.scalars(select(ProductionBlueprintVersion).where(ProductionBlueprintVersion.blueprint_id==bp.id).order_by(ProductionBlueprintVersion.version.desc())))
        latest = versions[0] if versions else None
        strategy = s.scalar(select(ProductionStrategy).where(ProductionStrategy.blueprint_id==bp.id))
        seqs = list(s.scalars(select(NarrativeSequence).where(NarrativeSequence.blueprint_id==bp.id).order_by(NarrativeSequence.sequence_number)))
        scenes = list(s.scalars(select(ProductionScene).where(ProductionScene.blueprint_id==bp.id).order_by(ProductionScene.scene_number)))
        shots = list(s.scalars(select(ProductionShot).where(ProductionShot.blueprint_id==bp.id).order_by(ProductionShot.scene_id, ProductionShot.shot_number)))
        perfs = list(s.scalars(select(ShotPerformance).where(ShotPerformance.blueprint_id==bp.id)))
        cines = list(s.scalars(select(CinematographyDirection).where(CinematographyDirection.blueprint_id==bp.id)))
        continuity = list(s.scalars(select(ContinuityCheck).where(ContinuityCheck.blueprint_id==bp.id).order_by(ContinuityCheck.created_at)))
        assets = list(s.scalars(select(ProductionAssetRequirement).where(ProductionAssetRequirement.blueprint_id==bp.id)))
        run = s.scalar(select(ProductionRun).where(ProductionRun.project_id==project_id).order_by(ProductionRun.created_at.desc()))
        stages = list(s.scalars(select(ProductionRunStage).where(ProductionRunStage.run_id==run.id))) if run else []
        return {
            "production_blueprint": {"id": bp.id, "project_id": bp.project_id, "source_creative_blueprint_id": bp.source_creative_blueprint_id, "source_creative_blueprint_version": bp.source_creative_blueprint_version, "current_version": bp.current_version, "approval_status": bp.approval_status, "validation_status": bp.validation_status, "updated_at": bp.updated_at.isoformat()},
            "versions": [{"version": v.version, "created_at": v.created_at.isoformat(), "created_by": v.created_by, "payload": _json(v.payload_json,{})} for v in versions],
            "source_creative_blueprint": source_cb,
            "components": {
                "strategy": _strategy_dict(strategy) if strategy else None,
                "sequences": [_sequence_dict(x) for x in seqs],
                "scenes": [_scene_dict(x) for x in scenes],
                "shots": [_shot_dict(x) for x in shots],
                "performances": [_performance_dict(x) for x in perfs],
                "cinematography": [_cinematography_dict(x) for x in cines],
                "continuity": [_continuity_dict(x) for x in continuity],
                "asset_requirements": [_asset_req_dict(x) for x in assets],
            },
            "latest_run": {"id": run.id, "status": run.status, "current_stage": run.current_stage, "error_message": run.error_message, "model_id": run.model_id, "updated_at": run.updated_at.isoformat(), "stages": [{"stage_name": st.stage_name, "status": st.status, "error_message": st.error_message} for st in stages]} if run else None,
            "payload": _json(latest.payload_json, None) if latest else None,
        }


@router.get('/api/v1/production/{blueprint_id}')
def get_production_blueprint(blueprint_id: str):
    with Session() as s:
        bp = s.get(ProductionBlueprint, blueprint_id)
        if not bp: raise HTTPException(404, 'Production blueprint not found')
        version = s.scalar(select(ProductionBlueprintVersion).where(ProductionBlueprintVersion.blueprint_id==blueprint_id, ProductionBlueprintVersion.version==bp.current_version))
    return {"id": bp.id, "project_id": bp.project_id, "current_version": bp.current_version, "approval_status": bp.approval_status, "validation_status": bp.validation_status, "payload": _json(version.payload_json, None) if version else None}


def _touch_bp(blueprint_id: str):
    with Session.begin() as s:
        bp=s.get(ProductionBlueprint, blueprint_id)
        if bp: bp.updated_at=utcnow(); bp.approval_status='DRAFT'


@router.put('/api/v1/production/strategies/{strategy_id}')
def update_strategy(strategy_id: str, data: dict[str, Any]):
    with Session.begin() as s:
        row=s.get(ProductionStrategy, strategy_id)
        if not row: raise HTTPException(404,'Strategy not found')
        for k in ["production_type","format","target_audience","target_duration","aspect_ratio","visual_style","art_direction","cinematic_language","narrative_pacing","emotional_tone","lighting_direction","camera_philosophy","scene_complexity","approval_status"]:
            if k in data and data[k] is not None: setattr(row,k, data[k])
        for k, col in [("colour_palette","colour_palette"),("production_constraints","production_constraints"),("creative_assumptions","creative_assumptions")]:
            if k in data and data[k] is not None: setattr(row,col,_jd(data[k]))
        row.version += 1; row.updated_at = utcnow()
        bp_id=row.blueprint_id; project_id=row.project_id
    _touch_bp(bp_id)
    payload=_new_blueprint_version(project_id, bp_id, created_by='user')
    return {"strategy": payload['production_strategy'], "version": payload['version_information']['current_version']}


@router.put('/api/v1/production/sequences/{sequence_id}')
def update_sequence(sequence_id: str, data: dict[str, Any]):
    with Session.begin() as s:
        row=s.get(NarrativeSequence, sequence_id)
        if not row: raise HTTPException(404,'Sequence not found')
        for k in ["title","act","summary","purpose","dramatic_progression","emotional_progression","conflict_progression","approval_status"]:
            if k in data and data[k] is not None: setattr(row,k,data[k])
        if "sequence_number" in data and data["sequence_number"] is not None: row.sequence_number=int(data["sequence_number"])
        if "event_ids" in data and data["event_ids"] is not None: row.event_ids_json=_jd(data["event_ids"])
        row.version+=1; row.updated_at=utcnow(); bp_id=row.blueprint_id; project_id=row.project_id
    _touch_bp(bp_id); _new_blueprint_version(project_id,bp_id,created_by='user')
    with Session() as s: return _sequence_dict(s.get(NarrativeSequence, sequence_id))


@router.post('/api/v1/projects/{project_id}/production/scenes')
def add_scene(project_id: str, data: dict[str, Any]):
    _require_project(project_id)
    with Session() as s:
        bp=s.scalar(select(ProductionBlueprint).where(ProductionBlueprint.project_id==project_id))
        if not bp: raise HTTPException(409,'No production blueprint. Generate first.')
        maxn = max([sc.scene_number for sc in s.scalars(select(ProductionScene).where(ProductionScene.blueprint_id==bp.id))] or [0])
    with Session.begin() as s:
        row=ProductionScene(project_id=project_id, blueprint_id=bp.id, sequence_id=data.get('sequence_id'), scene_number=int(data.get('scene_number') or (maxn+1)), title=data.get('title') or f'Scene {maxn+1}', purpose=data.get('purpose',''), summary=data.get('summary',''), source_event_ids_json=_jd(data.get('source_event_ids',[])), location_id=data.get('location_id'), interior_exterior=data.get('interior_exterior','unknown'), time_of_day=data.get('time_of_day','unknown'), weather=data.get('weather','unknown'), character_ids_json=_jd(data.get('character_ids',[])), object_ids_json=_jd(data.get('object_ids',[])), main_action=data.get('main_action',''), emotional_objective=data.get('emotional_objective',''), visual_description=data.get('visual_description',''), scene_opening=data.get('scene_opening',''), scene_ending=data.get('scene_ending',''), estimated_duration_seconds=int(data.get('estimated_duration_seconds',0) or 0), continuity_requirements_json=_jd(data.get('continuity_requirements',[])), production_complexity=data.get('production_complexity','medium'), source_evidence_json=_jd(data.get('source_evidence',[])), confidence=float(data.get('confidence',1.0) or 1.0), approval_status=data.get('approval_status','DRAFT'))
        s.add(row); s.flush(); rid=row.id
    _touch_bp(bp.id); _new_blueprint_version(project_id,bp.id,created_by='user')
    with Session() as s: return _scene_dict(s.get(ProductionScene,rid))


@router.put('/api/v1/production/scenes/{scene_id}')
def update_scene(scene_id: str, data: ScenePatch):
    with Session.begin() as s:
        row=s.get(ProductionScene, scene_id)
        if not row: raise HTTPException(404,'Scene not found')
        payload=data.model_dump(exclude_none=True)
        for k in ['title','purpose','summary','location_id','interior_exterior','time_of_day','weather','main_action','emotional_objective','visual_description','scene_opening','scene_ending','production_complexity','approval_status','sequence_id']:
            if k in payload: setattr(row,k,payload[k])
        if 'scene_number' in payload: row.scene_number=int(payload['scene_number'])
        if 'estimated_duration_seconds' in payload: row.estimated_duration_seconds=int(payload['estimated_duration_seconds'] or 0)
        for k,col in [('source_event_ids','source_event_ids_json'),('character_ids','character_ids_json'),('object_ids','object_ids_json'),('continuity_requirements','continuity_requirements_json'),('source_evidence','source_evidence_json')]:
            if k in payload: setattr(row,col,_jd(payload[k]))
        row.version+=1; row.updated_at=utcnow(); bp_id=row.blueprint_id; project_id=row.project_id
    _touch_bp(bp_id); _new_blueprint_version(project_id,bp_id,created_by='user')
    with Session() as s: return _scene_dict(s.get(ProductionScene,scene_id))


@router.delete('/api/v1/production/scenes/{scene_id}')
def delete_scene(scene_id: str):
    with Session() as s:
        row=s.get(ProductionScene, scene_id)
        if not row: raise HTTPException(404,'Scene not found')
        shots=list(s.scalars(select(ProductionShot).where(ProductionShot.scene_id==scene_id)))
        approved=[sh for sh in shots if sh.approval_status=='APPROVED']
        if row.approval_status=='APPROVED':
            raise HTTPException(409,'Cannot delete an approved scene. Unapprove or create a new version first.')
        if approved:
            raise HTTPException(409,{'message':'Cannot delete scene with approved shots.','approved_shot_ids':[sh.id for sh in approved]})
        bp_id=row.blueprint_id; project_id=row.project_id
    with Session.begin() as s:
        for model in (ContinuityCheck, ProductionAssetRequirement, ShotPerformance, CinematographyDirection, ProductionShot):
            # asset requirements are blueprint-level; skip
            if model == ProductionAssetRequirement: continue
            for child in list(s.scalars(select(model).where(getattr(model,'scene_id')==scene_id) if hasattr(model,'scene_id') else select(model).where(False))):
                s.delete(child)
        # also continuity refs by shot? shots deleted cascade by manual
        for sh in list(s.scalars(select(ProductionShot).where(ProductionShot.scene_id==scene_id))):
            for cc in list(s.scalars(select(ContinuityCheck).where((ContinuityCheck.from_shot_id==sh.id)|(ContinuityCheck.to_shot_id==sh.id)))): s.delete(cc)
            s.delete(sh)
        for cc in list(s.scalars(select(ContinuityCheck).where((ContinuityCheck.from_scene_id==scene_id)|(ContinuityCheck.to_scene_id==scene_id)))): s.delete(cc)
        row=s.get(ProductionScene,scene_id)
        if row: s.delete(row)
    _touch_bp(bp_id); _new_blueprint_version(project_id,bp_id,created_by='user')
    return {'deleted': scene_id}

@router.post('/api/v1/production/scenes/{scene_id}/shots')
def add_shot(scene_id: str, data: dict[str, Any]):
    with Session() as s:
        scene=s.get(ProductionScene, scene_id)
        if not scene: raise HTTPException(404,'Scene not found')
        maxn=max([sh.shot_number for sh in s.scalars(select(ProductionShot).where(ProductionShot.scene_id==scene_id))] or [0])
    with Session.begin() as s:
        row=ProductionShot(project_id=scene.project_id, blueprint_id=scene.blueprint_id, scene_id=scene_id, shot_number=int(data.get('shot_number') or (maxn+1)), title=data.get('title') or f'Shot {maxn+1}', purpose=data.get('purpose',''), shot_type=data.get('shot_type','Medium Shot'), camera_angle=data.get('camera_angle','eye level'), camera_movement=data.get('camera_movement','static'), lens_suggestion=data.get('lens_suggestion','50mm'), framing=data.get('framing',''), subject=data.get('subject',''), subject_position=data.get('subject_position','center'), character_ids_json=_jd(data.get('character_ids',[])), character_actions_json=_jd(data.get('character_actions',[])), character_expressions_json=_jd(data.get('character_expressions',[])), location_id=data.get('location_id', scene.location_id), object_ids_json=_jd(data.get('object_ids',[])), background=data.get('background',''), foreground=data.get('foreground',''), lighting=data.get('lighting',''), composition=data.get('composition',''), visual_description=data.get('visual_description',''), dialogue_reference=data.get('dialogue_reference',''), narration_reference=data.get('narration_reference',''), estimated_duration_seconds=int(data.get('estimated_duration_seconds',4) or 4), entry_condition=data.get('entry_condition',''), exit_condition=data.get('exit_condition',''), transition=data.get('transition','cut'), generation_prompt=data.get('generation_prompt',''), continuity_requirements_json=_jd(data.get('continuity_requirements',[])), approval_status=data.get('approval_status','DRAFT'))
        s.add(row); s.flush(); rid=row.id; bp_id=scene.blueprint_id; project_id=scene.project_id
    _touch_bp(bp_id); _new_blueprint_version(project_id,bp_id,created_by='user')
    with Session() as s: return _shot_dict(s.get(ProductionShot,rid))


@router.put('/api/v1/production/shots/{shot_id}')
def update_shot(shot_id: str, data: ShotPatch):
    with Session.begin() as s:
        row=s.get(ProductionShot, shot_id)
        if not row: raise HTTPException(404,'Shot not found')
        payload=data.model_dump(exclude_none=True)
        for k in ['title','purpose','shot_type','camera_angle','camera_movement','lens_suggestion','framing','subject','subject_position','location_id','background','foreground','lighting','composition','visual_description','dialogue_reference','narration_reference','entry_condition','exit_condition','transition','generation_prompt','approval_status','scene_id']:
            if k in payload: setattr(row,k,payload[k])
        if 'shot_number' in payload: row.shot_number=int(payload['shot_number'])
        if 'estimated_duration_seconds' in payload: row.estimated_duration_seconds=int(payload['estimated_duration_seconds'] or 0)
        for k,col in [('character_ids','character_ids_json'),('character_actions','character_actions_json'),('character_expressions','character_expressions_json'),('object_ids','object_ids_json'),('continuity_requirements','continuity_requirements_json')]:
            if k in payload: setattr(row,col,_jd(payload[k]))
        row.version+=1; row.updated_at=utcnow(); bp_id=row.blueprint_id; project_id=row.project_id
    _touch_bp(bp_id); _new_blueprint_version(project_id,bp_id,created_by='user')
    with Session() as s: return _shot_dict(s.get(ProductionShot,shot_id))


@router.delete('/api/v1/production/shots/{shot_id}')
def delete_shot(shot_id: str):
    with Session() as s:
        row=s.get(ProductionShot, shot_id)
        if not row: raise HTTPException(404,'Shot not found')
        if row.approval_status=='APPROVED': raise HTTPException(409,'Cannot delete an approved shot. Unapprove or create a new version first.')
        bp_id=row.blueprint_id; project_id=row.project_id
    with Session.begin() as s:
        for model in (ShotPerformance, CinematographyDirection):
            for child in list(s.scalars(select(model).where(model.shot_id==shot_id))): s.delete(child)
        for cc in list(s.scalars(select(ContinuityCheck).where((ContinuityCheck.from_shot_id==shot_id)|(ContinuityCheck.to_shot_id==shot_id)))): s.delete(cc)
        row=s.get(ProductionShot,shot_id)
        if row: s.delete(row)
    _touch_bp(bp_id); _new_blueprint_version(project_id,bp_id,created_by='user')
    return {'deleted': shot_id}


@router.post('/api/v1/production/{blueprint_id}/scenes/reorder')
def reorder_scenes(blueprint_id: str, req: ReorderRequest):
    with Session.begin() as s:
        bp=s.get(ProductionBlueprint, blueprint_id)
        if not bp: raise HTTPException(404,'Production blueprint not found')
        for item in req.items:
            row=s.get(ProductionScene, item.id)
            if row and row.blueprint_id==blueprint_id: row.scene_number=int(item.number); row.updated_at=utcnow()
        project_id=bp.project_id
    _touch_bp(blueprint_id); _new_blueprint_version(project_id,blueprint_id,created_by='user')
    return {'status':'ok'}


@router.post('/api/v1/production/scenes/{scene_id}/shots/reorder')
def reorder_shots(scene_id: str, req: ReorderRequest):
    with Session() as s:
        scene=s.get(ProductionScene, scene_id)
        if not scene: raise HTTPException(404,'Scene not found')
        bp_id=scene.blueprint_id; project_id=scene.project_id
    with Session.begin() as s:
        for item in req.items:
            row=s.get(ProductionShot, item.id)
            if row and row.scene_id==scene_id: row.shot_number=int(item.number); row.updated_at=utcnow()
    _touch_bp(bp_id); _new_blueprint_version(project_id,bp_id,created_by='user')
    return {'status':'ok'}


@router.post('/api/v1/production/{blueprint_id}/continuity/run')
def run_continuity_endpoint(blueprint_id: str):
    with Session() as s:
        bp=s.get(ProductionBlueprint, blueprint_id)
        if not bp: raise HTTPException(404,'Production blueprint not found')
        project_id=bp.project_id
    rows = run_continuity_checks_for_blueprint(project_id, blueprint_id)
    _touch_bp(blueprint_id); payload=_new_blueprint_version(project_id,blueprint_id,created_by='user')
    return {'checks': [_continuity_dict(r) for r in rows], 'version': payload['version_information']['current_version']}


def _approve_entity(model, entity_id: str, status: str = 'APPROVED'):
    with Session.begin() as s:
        row=s.get(model, entity_id)
        if not row: raise HTTPException(404, f'{model.__name__} not found')
        row.approval_status=status; row.updated_at=utcnow()
        if hasattr(row,'version') and status=='APPROVED': pass
        bp_id=row.blueprint_id; project_id=row.project_id; etype=model.__name__
    with Session.begin() as s:
        s.add(ProductionApproval(project_id=project_id, blueprint_id=bp_id, entity_type=etype, entity_id=entity_id, status=status))
    _touch_bp(bp_id); _new_blueprint_version(project_id,bp_id,created_by='user')
    return {'id': entity_id, 'status': status}

@router.post('/api/v1/production/strategies/{id}/approve')
def approve_strategy(id: str): return _approve_entity(ProductionStrategy, id)
@router.post('/api/v1/production/sequences/{id}/approve')
def approve_sequence(id: str): return _approve_entity(NarrativeSequence, id)
@router.post('/api/v1/production/scenes/{id}/approve')
def approve_scene(id: str): return _approve_entity(ProductionScene, id)
@router.post('/api/v1/production/shots/{id}/approve')
def approve_shot(id: str): return _approve_entity(ProductionShot, id)
@router.post('/api/v1/production/continuity/{id}/approve')
def approve_continuity(id: str): return _approve_entity(ContinuityCheck, id)
@router.post('/api/v1/production/asset-requirements/{id}/approve')
def approve_asset_req(id: str): return _approve_entity(ProductionAssetRequirement, id)


@router.post('/api/v1/production/{blueprint_id}/approve-all')
def approve_all(blueprint_id: str):
    with Session() as s:
        bp=s.get(ProductionBlueprint, blueprint_id)
        if not bp: raise HTTPException(404,'Production blueprint not found')
        project_id=bp.project_id
    validation=_validate_production(project_id, blueprint_id)
    # dependency-aware: block if invalid
    approved=[]; blocked=[]; failed=[]
    if validation['errors']:
        # block everything
        blocked.append({'entity_type':'ProductionBlueprint','id':blueprint_id,'reason':'validation_errors','errors':validation['errors']})
        return {'approved':approved,'blocked':blocked,'failed':failed,'validation':validation}
    # approve in dependency order
    with Session.begin() as s:
        for model, etype in [(ProductionStrategy,'ProductionStrategy'),(NarrativeSequence,'NarrativeSequence'),(ProductionScene,'ProductionScene'),(ProductionShot,'ProductionShot'),(CinematographyDirection,'CinematographyDirection'),(ShotPerformance,'ShotPerformance'),(ProductionAssetRequirement,'ProductionAssetRequirement'),(ContinuityCheck,'ContinuityCheck')]:
            rows=list(s.scalars(select(model).where(model.blueprint_id==blueprint_id)))
            for row in rows:
                if row.approval_status=='APPROVED':
                    approved.append({'entity_type':etype,'id':row.id,'status':'already_approved'})
                    continue
                row.approval_status='APPROVED'; row.updated_at=utcnow()
                s.add(ProductionApproval(project_id=project_id, blueprint_id=blueprint_id, entity_type=etype, entity_id=row.id, status='APPROVED'))
                approved.append({'entity_type':etype,'id':row.id,'status':'approved'})
        bp=s.get(ProductionBlueprint, blueprint_id); bp.approval_status='APPROVED'; bp.validation_status=validation['status']; bp.updated_at=utcnow()
    payload=_new_blueprint_version(project_id, blueprint_id, created_by='user')
    # mark the versioned payload as approved too
    with Session.begin() as s:
        v=s.scalar(select(ProductionBlueprintVersion).where(ProductionBlueprintVersion.blueprint_id==blueprint_id, ProductionBlueprintVersion.version==bp.current_version))
        if v:
            p=_json(v.payload_json,{}) ; p['approval_information']={'status':'APPROVED'}; p['validation_report']=validation; v.payload_json=_jd(p)
    return {'approved':approved,'blocked':blocked,'failed':failed,'validation':validation, 'blueprint_status':'APPROVED'}


@router.post('/api/v1/production/{blueprint_id}/versions')
def create_production_version(blueprint_id: str, req: BlueprintVersionRequest):
    with Session() as s:
        bp=s.get(ProductionBlueprint, blueprint_id)
        if not bp: raise HTTPException(404,'Production blueprint not found')
        project_id=bp.project_id
    if req.version is not None:
        # restore old version as new draft (payload only snapshot; component rows remain current - simple approach)
        with Session() as s:
            old=s.scalar(select(ProductionBlueprintVersion).where(ProductionBlueprintVersion.blueprint_id==blueprint_id, ProductionBlueprintVersion.version==req.version))
            if not old: raise HTTPException(404,'Version not found')
            old_payload=_json(old.payload_json,{})
        # restore component rows from snapshot where possible
        _restore_components_from_payload(project_id, blueprint_id, old_payload)
        payload=_new_blueprint_version(project_id, blueprint_id, created_by='restore')
        return {'version': payload['version_information']['current_version'], 'payload': payload}
    payload=_new_blueprint_version(project_id, blueprint_id, created_by='user')
    return {'version': payload['version_information']['current_version'], 'payload': payload}


def _restore_components_from_payload(project_id: str, blueprint_id: str, payload: dict[str, Any]) -> None:
    # pragmatic restore: strategy/sequences/scenes/shots/performances/cinematography/continuity/assets
    with Session.begin() as s:
        for model in (ContinuityCheck, ProductionAssetRequirement, ShotPerformance, CinematographyDirection, ProductionShot, ProductionScene, NarrativeSequence, ProductionStrategy):
            for row in list(s.scalars(select(model).where(model.blueprint_id==blueprint_id))): s.delete(row)
        strat = payload.get('production_strategy') or {}
        if strat:
            s.add(ProductionStrategy(id=strat.get('id') or _uid(), project_id=project_id, blueprint_id=blueprint_id, source_creative_blueprint_id=payload.get('source_creative_blueprint_reference',{}).get('id',''), production_type=strat.get('production_type',''), format=strat.get('format',''), target_audience=strat.get('target_audience',''), target_duration=strat.get('target_duration',''), aspect_ratio=strat.get('aspect_ratio',''), visual_style=strat.get('visual_style',''), art_direction=strat.get('art_direction',''), cinematic_language=strat.get('cinematic_language',''), narrative_pacing=strat.get('narrative_pacing',''), emotional_tone=strat.get('emotional_tone',''), colour_palette=_jd(strat.get('colour_palette',[])), lighting_direction=strat.get('lighting_direction',''), camera_philosophy=strat.get('camera_philosophy',''), scene_complexity=strat.get('scene_complexity',''), production_constraints=_jd(strat.get('production_constraints',[])), creative_assumptions=_jd(strat.get('creative_assumptions',[])), payload_json=_jd(strat), approval_status=strat.get('approval_status','DRAFT'), version=int(strat.get('version',1) or 1)))
        for seq in payload.get('sequence_registry',[]) or []:
            s.add(NarrativeSequence(id=seq.get('id') or _uid(), project_id=project_id, blueprint_id=blueprint_id, sequence_number=int(seq.get('sequence_number',1) or 1), title=seq.get('title',''), act=seq.get('act',''), summary=seq.get('summary',''), purpose=seq.get('purpose',''), dramatic_progression=seq.get('dramatic_progression',''), emotional_progression=seq.get('emotional_progression',''), conflict_progression=seq.get('conflict_progression',''), event_ids_json=_jd(seq.get('event_ids',[])), source_refs_json=_jd(seq.get('source_refs',[])), confidence=float(seq.get('confidence',0.0) or 0.0), approval_status=seq.get('approval_status','DRAFT'), version=int(seq.get('version',1) or 1)))
        for sc in payload.get('scene_registry',[]) or []:
            s.add(ProductionScene(id=sc.get('id') or _uid(), project_id=project_id, blueprint_id=blueprint_id, sequence_id=sc.get('sequence_id'), scene_number=int(sc.get('scene_number',1) or 1), title=sc.get('title',''), purpose=sc.get('purpose',''), summary=sc.get('summary',''), source_event_ids_json=_jd(sc.get('source_event_ids',[])), location_id=sc.get('location_id'), interior_exterior=sc.get('interior_exterior','unknown'), time_of_day=sc.get('time_of_day','unknown'), weather=sc.get('weather','unknown'), character_ids_json=_jd(sc.get('character_ids',[])), object_ids_json=_jd(sc.get('object_ids',[])), main_action=sc.get('main_action',''), emotional_objective=sc.get('emotional_objective',''), visual_description=sc.get('visual_description',''), scene_opening=sc.get('scene_opening',''), scene_ending=sc.get('scene_ending',''), estimated_duration_seconds=int(sc.get('estimated_duration_seconds',0) or 0), continuity_requirements_json=_jd(sc.get('continuity_requirements',[])), production_complexity=sc.get('production_complexity','medium'), source_evidence_json=_jd(sc.get('source_evidence',[])), confidence=float(sc.get('confidence',0.0) or 0.0), approval_status=sc.get('approval_status','DRAFT'), version=int(sc.get('version',1) or 1)))
        for sh in payload.get('shot_registry',[]) or []:
            s.add(ProductionShot(id=sh.get('id') or _uid(), project_id=project_id, blueprint_id=blueprint_id, scene_id=sh.get('scene_id'), shot_number=int(sh.get('shot_number',1) or 1), title=sh.get('title',''), purpose=sh.get('purpose',''), shot_type=sh.get('shot_type',''), camera_angle=sh.get('camera_angle',''), camera_movement=sh.get('camera_movement',''), lens_suggestion=sh.get('lens_suggestion',''), framing=sh.get('framing',''), subject=sh.get('subject',''), subject_position=sh.get('subject_position',''), character_ids_json=_jd(sh.get('character_ids',[])), character_actions_json=_jd(sh.get('character_actions',[])), character_expressions_json=_jd(sh.get('character_expressions',[])), location_id=sh.get('location_id'), object_ids_json=_jd(sh.get('object_ids',[])), background=sh.get('background',''), foreground=sh.get('foreground',''), lighting=sh.get('lighting',''), composition=sh.get('composition',''), visual_description=sh.get('visual_description',''), dialogue_reference=sh.get('dialogue_reference',''), narration_reference=sh.get('narration_reference',''), estimated_duration_seconds=int(sh.get('estimated_duration_seconds',0) or 0), entry_condition=sh.get('entry_condition',''), exit_condition=sh.get('exit_condition',''), transition=sh.get('transition','cut'), generation_prompt=sh.get('generation_prompt',''), continuity_requirements_json=_jd(sh.get('continuity_requirements',[])), approval_status=sh.get('approval_status','DRAFT'), version=int(sh.get('version',1) or 1)))
        for p in payload.get('character_performance',[]) or []:
            s.add(ShotPerformance(id=p.get('id') or _uid(), project_id=project_id, blueprint_id=blueprint_id, scene_id=p.get('scene_id'), shot_id=p.get('shot_id'), character_id=p.get('character_id'), character_position=p.get('character_position',''), physical_action=p.get('physical_action',''), facial_expression=p.get('facial_expression',''), body_language=p.get('body_language',''), gesture=p.get('gesture',''), eye_direction=p.get('eye_direction',''), emotion=p.get('emotion',''), emotional_intensity=p.get('emotional_intensity',''), dialogue_delivery=p.get('dialogue_delivery',''), interaction_with_objects=p.get('interaction_with_objects',''), interaction_with_characters=p.get('interaction_with_characters',''), performance_notes=p.get('performance_notes',''), confidence=float(p.get('confidence',0.0) or 0.0), approval_status=p.get('approval_status','DRAFT'), version=int(p.get('version',1) or 1)))
        for c in payload.get('camera_and_cinematography',[]) or []:
            s.add(CinematographyDirection(id=c.get('id') or _uid(), project_id=project_id, blueprint_id=blueprint_id, scene_id=c.get('scene_id'), shot_id=c.get('shot_id'), camera_angle=c.get('camera_angle',''), camera_height=c.get('camera_height',''), camera_movement=c.get('camera_movement',''), camera_distance=c.get('camera_distance',''), lens_characteristics=c.get('lens_characteristics',''), focal_length_suggestion=c.get('focal_length_suggestion',''), depth_of_field=c.get('depth_of_field',''), composition=c.get('composition',''), lighting=c.get('lighting',''), contrast=c.get('contrast',''), colour_treatment=c.get('colour_treatment',''), focus=c.get('focus',''), visual_emphasis=c.get('visual_emphasis',''), narrative_justification=c.get('narrative_justification',''), emotional_justification=c.get('emotional_justification',''), approval_status=c.get('approval_status','DRAFT'), version=int(c.get('version',1) or 1)))
        for cc in payload.get('continuity_requirements',[]) or []:
            s.add(ContinuityCheck(id=cc.get('id') or _uid(), project_id=project_id, blueprint_id=blueprint_id, from_scene_id=cc.get('from_scene_id'), to_scene_id=cc.get('to_scene_id'), from_shot_id=cc.get('from_shot_id'), to_shot_id=cc.get('to_shot_id'), category=cc.get('category',''), severity=cc.get('severity','warning'), warning=cc.get('warning',''), explanation=cc.get('explanation',''), suggested_correction=cc.get('suggested_correction',''), affected_entity_ids_json=_jd(cc.get('affected_entity_ids',[])), approval_status=cc.get('approval_status','DRAFT')))
        for a in payload.get('production_asset_requirements',[]) or []:
            s.add(ProductionAssetRequirement(id=a.get('id') or _uid(), project_id=project_id, blueprint_id=blueprint_id, asset_category=a.get('asset_category',''), canonical_entity_type=a.get('canonical_entity_type',''), canonical_entity_id=a.get('canonical_entity_id'), description=a.get('description',''), required_scene_ids_json=_jd(a.get('required_scene_ids',[])), required_shot_ids_json=_jd(a.get('required_shot_ids',[])), visual_characteristics=a.get('visual_characteristics',''), priority=a.get('priority','medium'), reuse_potential=a.get('reuse_potential','medium'), dependencies_json=_jd(a.get('dependencies',[])), status=a.get('status','required'), approval_status=a.get('approval_status','DRAFT'), version=int(a.get('version',1) or 1)))
        bp=s.get(ProductionBlueprint, blueprint_id)
        if bp: bp.approval_status='DRAFT'; bp.updated_at=utcnow()


# Router registration
from app.main import include_router_once
include_router_once('production_intelligence', router)

@router.post('/api/v1/production/scenes/{scene_id}/regenerate')
def regenerate_scene(scene_id: str, req: GenerateRequest = GenerateRequest()):
    with Session() as s:
        scene=s.get(ProductionScene, scene_id)
        if not scene: raise HTTPException(404,'Scene not found')
        project_id=scene.project_id; bp_id=scene.blueprint_id
    if scene.approval_status=='APPROVED':
        raise HTTPException(409,'Cannot regenerate an approved scene. Unapprove or create a new version first.')
    ctx=_phase2_context(project_id)
    model=_resolve_model(req.model_id)
    # get strategy/sequence
    with Session() as s:
        strategy_row=s.scalar(select(ProductionStrategy).where(ProductionStrategy.blueprint_id==bp_id))
        seq=s.get(NarrativeSequence, scene.sequence_id) if scene.sequence_id else None
    strategy=_strategy_dict(strategy_row) if strategy_row else generate_production_strategy(ctx, model)
    seq_dict=_sequence_dict(seq) if seq else {"sequence_number":1,"title":"Sequence","event_ids":_json(scene.source_event_ids_json,[])}
    # regenerate only this scene's shots/perf/cine; keep scene shell but update
    new_scenes = generate_scenes_for_sequence(ctx, strategy, {**seq_dict, "event_ids": _json(scene.source_event_ids_json,[]) or seq_dict.get("event_ids",[])}, model)
    new_scene = new_scenes[0] if new_scenes else None
    if new_scene:
        with Session.begin() as s:
            row=s.get(ProductionScene, scene_id)
            row.title=new_scene.get('title',row.title); row.purpose=new_scene.get('purpose',row.purpose); row.summary=new_scene.get('summary',row.summary)
            row.main_action=new_scene.get('main_action',row.main_action); row.emotional_objective=new_scene.get('emotional_objective',row.emotional_objective)
            row.visual_description=new_scene.get('visual_description',row.visual_description); row.scene_opening=new_scene.get('scene_opening',row.scene_opening)
            row.scene_ending=new_scene.get('scene_ending',row.scene_ending); row.estimated_duration_seconds=int(new_scene.get('estimated_duration_seconds',row.estimated_duration_seconds) or 0)
            row.continuity_requirements_json=_jd(new_scene.get('continuity_requirements',_json(row.continuity_requirements_json,[])))
            row.source_evidence_json=_jd(new_scene.get('source_evidence',_json(row.source_evidence_json,[])))
            row.version+=1; row.updated_at=utcnow()
    with Session() as s:
        sc=s.get(ProductionScene, scene_id); sc_dict=_scene_dict(sc)
    shots = generate_shots_for_scene(ctx, strategy, sc_dict, model)
    _replace_shots_for_scene(project_id, bp_id, scene_id, shots, keep_approved=True)
    shots_list, shots_by_num = (lambda: (
        (lambda rows: ([_shot_dict(r) for r in rows], {r.shot_number:r.id for r in rows}))(list(__import__('app.production_intelligence',fromlist=['Session']).Session().scalars(select(ProductionShot).where(ProductionShot.scene_id==scene_id).order_by(ProductionShot.shot_number))))
    ))()
    # simpler: requery
    with Session() as s:
        rows=list(s.scalars(select(ProductionShot).where(ProductionShot.scene_id==scene_id).order_by(ProductionShot.shot_number)))
        shots_list=[_shot_dict(r) for r in rows]; shots_by_num={r.shot_number:r.id for r in rows}
    perfs = generate_performances_for_scene(ctx, sc_dict, shots_list, model)
    _replace_performances(project_id, bp_id, scene_id, shots_by_num, perfs, keep_approved=True)
    cines = generate_cinematography_for_scene(ctx, strategy, sc_dict, shots_list, model)
    _replace_cinematography(project_id, bp_id, scene_id, shots_by_num, cines, keep_approved=True)
    run_continuity_checks_for_blueprint(project_id, bp_id)
    _touch_bp(bp_id); payload=_new_blueprint_version(project_id,bp_id,created_by='user')
    return {'scene_id': scene_id, 'version': payload['version_information']['current_version']}


@router.post('/api/v1/production/shots/{shot_id}/regenerate')
def regenerate_shot(shot_id: str, req: GenerateRequest = GenerateRequest()):
    with Session() as s:
        shot=s.get(ProductionShot, shot_id)
        if not shot: raise HTTPException(404,'Shot not found')
        if shot.approval_status=='APPROVED': raise HTTPException(409,'Cannot regenerate an approved shot.')
        scene=s.get(ProductionScene, shot.scene_id)
        project_id=shot.project_id; bp_id=shot.blueprint_id; scene_id=shot.scene_id
    ctx=_phase2_context(project_id)
    model=_resolve_model(req.model_id)
    with Session() as s:
        strategy_row=s.scalar(select(ProductionStrategy).where(ProductionStrategy.blueprint_id==bp_id))
    strategy=_strategy_dict(strategy_row) if strategy_row else generate_production_strategy(ctx, model)
    sc_dict=_scene_dict(scene)
    # generate shots for scene but only apply to this shot number
    shots = generate_shots_for_scene(ctx, strategy, sc_dict, model)
    replacement = shots[0] if shots else None
    if replacement:
        replacement['shot_number']=shot.shot_number
        with Session.begin() as s:
            row=s.get(ProductionShot, shot_id)
            for k in ['title','purpose','shot_type','camera_angle','camera_movement','lens_suggestion','framing','subject','subject_position','background','foreground','lighting','composition','visual_description','dialogue_reference','narration_reference','entry_condition','exit_condition','transition','generation_prompt']:
                if replacement.get(k) is not None: setattr(row,k,replacement.get(k))
            row.character_ids_json=_jd(replacement.get('character_ids',_json(row.character_ids_json,[])))
            row.character_actions_json=_jd(replacement.get('character_actions',_json(row.character_actions_json,[])))
            row.character_expressions_json=_jd(replacement.get('character_expressions',_json(row.character_expressions_json,[])))
            row.object_ids_json=_jd(replacement.get('object_ids',_json(row.object_ids_json,[])))
            row.continuity_requirements_json=_jd(replacement.get('continuity_requirements',_json(row.continuity_requirements_json,[])))
            row.estimated_duration_seconds=int(replacement.get('estimated_duration_seconds',row.estimated_duration_seconds) or 0)
            row.version+=1; row.updated_at=utcnow()
    # refresh perf/cine for shot
    with Session() as s:
        row=s.get(ProductionShot, shot_id); shots_list=[_shot_dict(row)]; shots_by_num={row.shot_number:row.id}; sc=s.get(ProductionScene, scene_id); sc_dict=_scene_dict(sc)
    perfs = generate_performances_for_scene(ctx, sc_dict, shots_list, model)
    _replace_performances(project_id, bp_id, scene_id, shots_by_num, perfs, keep_approved=True)
    cines = generate_cinematography_for_scene(ctx, strategy, sc_dict, shots_list, model)
    _replace_cinematography(project_id, bp_id, scene_id, shots_by_num, cines, keep_approved=True)
    run_continuity_checks_for_blueprint(project_id, bp_id)
    _touch_bp(bp_id); payload=_new_blueprint_version(project_id,bp_id,created_by='user')
    return {'shot_id': shot_id, 'version': payload['version_information']['current_version']}

