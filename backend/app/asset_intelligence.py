"""Phase 4: Asset Intelligence & Generation Engine.

Local-first asset specs, ComfyUI generation, persistent jobs, versioned library,
review/approval, quality checks, and production blueprint linkage.
"""
from __future__ import annotations
import hashlib, json, os, shutil, uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, select
from sqlalchemy.orm import Mapped, mapped_column

from app.main import Base, Project, Session, Setting, dump, now as _now
from app.creative_intelligence import (
    Asset, AssetVersion, Character, Location, ObjectEntity, CreativeBlueprint, BlueprintVersion,
)
from app.production_intelligence import (
    ProductionBlueprint, ProductionBlueprintVersion, ProductionScene, ProductionShot,
    ProductionAssetRequirement, _json as _pj, _jd as _pjd,
)

router = APIRouter(tags=["Asset Intelligence"])

def utcnow() -> datetime:
    return datetime.now(timezone.utc)

def _uid() -> str:
    return str(uuid.uuid4())

def _j(value: Any, default: Any) -> Any:
    if value is None or value == "":
        return default
    if isinstance(value, (dict, list)):
        return value
    try:
        return json.loads(value)
    except Exception:
        return default

def _jd(value: Any) -> str:
    return json.dumps(value if value is not None else {}, ensure_ascii=False)

def _project(project_id: str) -> Project:
    with Session() as s:
        p = s.get(Project, project_id)
        if not p:
            raise HTTPException(404, "Project not found")
        return p

def _project_path(project_id: str) -> Path:
    p = _project(project_id)
    return Path(p.storage_path)

def _safe_name(name: str) -> str:
    keep = [c if c.isalnum() or c in ("-", "_", ".") else "_" for c in (name or "asset")]
    out = "".join(keep).strip("._") or "asset"
    return out[:120]

def _setting(key: str, default: Any = None) -> Any:
    with Session() as s:
        row = s.get(Setting, key)
        return json.loads(row.value) if row else default

def _provider_url(provider_key: str, fallback: str) -> str:
    # Prefer provider table, then settings, then fallback
    from app.main import Provider
    with Session() as s:
        row = s.scalar(select(Provider).where(Provider.provider_key == provider_key))
        if row and row.base_url:
            return row.base_url.rstrip("/")
    return str(_setting(f"{provider_key}_base_url", fallback)).rstrip("/")


class VisualStyleBible(Base):
    __tablename__ = "visual_style_bibles"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(200), default="Project Visual Style Bible")
    art_direction: Mapped[str] = mapped_column(Text, default="")
    visual_genre: Mapped[str] = mapped_column(String(120), default="")
    rendering_style: Mapped[str] = mapped_column(String(120), default="")
    realism_level: Mapped[str] = mapped_column(String(120), default="")
    color_palette_json: Mapped[str] = mapped_column(Text, default="[]")
    lighting_philosophy: Mapped[str] = mapped_column(Text, default="")
    contrast: Mapped[str] = mapped_column(String(120), default="")
    materials: Mapped[str] = mapped_column(Text, default="")
    texture: Mapped[str] = mapped_column(Text, default="")
    environmental_mood: Mapped[str] = mapped_column(Text, default="")
    camera_aesthetic: Mapped[str] = mapped_column(Text, default="")
    composition_preferences: Mapped[str] = mapped_column(Text, default="")
    image_quality_targets_json: Mapped[str] = mapped_column(Text, default="{}")
    reference_image_ids_json: Mapped[str] = mapped_column(Text, default="[]")
    approval_status: Mapped[str] = mapped_column(String(24), default="DRAFT", index=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AssetSpecification(Base):
    __tablename__ = "asset_specifications"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    canonical_entity_type: Mapped[str] = mapped_column(String(24), index=True)  # CHARACTER/LOCATION/OBJECT/STYLE/ENVIRONMENT
    canonical_entity_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    name: Mapped[str] = mapped_column(String(255))
    description: Mapped[str] = mapped_column(Text, default="")
    spec_json: Mapped[str] = mapped_column(Text, default="{}")
    reference_prompt: Mapped[str] = mapped_column(Text, default="")
    negative_prompt: Mapped[str] = mapped_column(Text, default="")
    generation_settings_json: Mapped[str] = mapped_column(Text, default="{}")
    preferred_provider: Mapped[str] = mapped_column(String(60), default="comfyui")
    preferred_model: Mapped[str] = mapped_column(String(255), default="")
    preferred_workflow: Mapped[str] = mapped_column(String(255), default="")
    style_bible_id: Mapped[str | None] = mapped_column(ForeignKey("visual_style_bibles.id", ondelete="SET NULL"), nullable=True, index=True)
    master_image_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    approval_status: Mapped[str] = mapped_column(String(24), default="DRAFT", index=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AssetImage(Base):
    __tablename__ = "asset_images"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    spec_id: Mapped[str | None] = mapped_column(ForeignKey("asset_specifications.id", ondelete="SET NULL"), nullable=True, index=True)
    canonical_entity_type: Mapped[str] = mapped_column(String(24), index=True)
    canonical_entity_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    asset_category: Mapped[str] = mapped_column(String(40), index=True)  # character/location/object/environment/style_reference
    asset_type: Mapped[str] = mapped_column(String(80), default="reference")  # master/front/side/back/closeup/variation...
    name: Mapped[str] = mapped_column(String(255))
    file_path: Mapped[str] = mapped_column(Text, default="")
    thumbnail_path: Mapped[str] = mapped_column(Text, default="")
    file_format: Mapped[str] = mapped_column(String(20), default="")
    width: Mapped[int | None] = mapped_column(Integer, nullable=True)
    height: Mapped[int | None] = mapped_column(Integer, nullable=True)
    file_size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sha256: Mapped[str] = mapped_column(String(64), default="", index=True)
    parent_image_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    generation_source: Mapped[str] = mapped_column(String(40), default="comfyui")  # comfyui/manual/import
    provider: Mapped[str] = mapped_column(String(60), default="")
    model: Mapped[str] = mapped_column(String(255), default="")
    workflow: Mapped[str] = mapped_column(String(255), default="")
    prompt_text: Mapped[str] = mapped_column(Text, default="")
    negative_prompt_text: Mapped[str] = mapped_column(Text, default="")
    generation_settings_json: Mapped[str] = mapped_column(Text, default="{}")
    seed: Mapped[int | None] = mapped_column(Integer, nullable=True)
    approval_status: Mapped[str] = mapped_column(String(24), default="NEEDS_REVIEW", index=True)
    is_master: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    reuse_status: Mapped[str] = mapped_column(String(24), default="ACTIVE")  # ACTIVE/ARCHIVED/DEPRECATED
    metadata_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AssetGenerationJob(Base):
    __tablename__ = "asset_generation_jobs"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    spec_id: Mapped[str | None] = mapped_column(ForeignKey("asset_specifications.id", ondelete="SET NULL"), nullable=True, index=True)
    asset_image_id: Mapped[str | None] = mapped_column(ForeignKey("asset_images.id", ondelete="SET NULL"), nullable=True, index=True)
    canonical_entity_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    asset_category: Mapped[str] = mapped_column(String(40), default="")
    asset_type: Mapped[str] = mapped_column(String(80), default="")
    generation_type: Mapped[str] = mapped_column(String(40), default="text_to_image")  # text_to_image/image_to_image/variation
    provider: Mapped[str] = mapped_column(String(60), default="comfyui")
    model: Mapped[str] = mapped_column(String(255), default="")
    workflow: Mapped[str] = mapped_column(String(255), default="")
    prompt: Mapped[str] = mapped_column(Text, default="")
    negative_prompt: Mapped[str] = mapped_column(Text, default="")
    input_reference_images_json: Mapped[str] = mapped_column(Text, default="[]")
    generation_settings_json: Mapped[str] = mapped_column(Text, default="{}")
    seed: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="PENDING", index=True)  # PENDING/QUEUED/INITIALIZING/RUNNING/COMPLETED/FAILED/CANCELLED/NEEDS_REVIEW
    progress: Mapped[float] = mapped_column(default=0.0)
    progress_message: Mapped[str] = mapped_column(Text, default="")
    error_message: Mapped[str] = mapped_column(Text, default="")
    output_image_ids_json: Mapped[str] = mapped_column(Text, default="[]")
    provider_job_id: Mapped[str] = mapped_column(String(255), default="")  # comfyui prompt_id
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AssetQualityCheck(Base):
    __tablename__ = "asset_quality_checks"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    asset_image_id: Mapped[str] = mapped_column(ForeignKey("asset_images.id", ondelete="CASCADE"), index=True)
    check_name: Mapped[str] = mapped_column(String(120))
    status: Mapped[str] = mapped_column(String(24), default="PENDING")  # PASSED/WARNING/FAILED/PENDING/MANUAL_REVIEW
    severity: Mapped[str] = mapped_column(String(16), default="info")
    message: Mapped[str] = mapped_column(Text, default="")
    details_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AssetApproval(Base):
    __tablename__ = "asset_approvals"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    asset_image_id: Mapped[str | None] = mapped_column(ForeignKey("asset_images.id", ondelete="CASCADE"), nullable=True, index=True)
    spec_id: Mapped[str | None] = mapped_column(ForeignKey("asset_specifications.id", ondelete="CASCADE"), nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(40))  # APPROVED/REJECTED/SET_MASTER/OVERRIDE_WARNING/ARCHIVED
    notes: Mapped[str] = mapped_column(Text, default="")
    actor: Mapped[str] = mapped_column(String(80), default="user")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AssetDependency(Base):
    __tablename__ = "asset_dependencies"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    spec_id: Mapped[str | None] = mapped_column(ForeignKey("asset_specifications.id", ondelete="CASCADE"), nullable=True, index=True)
    asset_image_id: Mapped[str | None] = mapped_column(ForeignKey("asset_images.id", ondelete="SET NULL"), nullable=True, index=True)
    depends_on_spec_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    depends_on_image_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    scene_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    shot_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    relation_type: Mapped[str] = mapped_column(String(60), default="requires")  # requires/derived_from/used_in
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

from app.main import include_router_once
include_router_once("asset_intelligence", router)

# -----------------------------
# Schemas
# -----------------------------

class StyleBibleIn(BaseModel):
    name: str = "Project Visual Style Bible"
    art_direction: str = ""
    visual_genre: str = ""
    rendering_style: str = ""
    realism_level: str = ""
    color_palette: list[str] = []
    lighting_philosophy: str = ""
    contrast: str = ""
    materials: str = ""
    texture: str = ""
    environmental_mood: str = ""
    camera_aesthetic: str = ""
    composition_preferences: str = ""
    image_quality_targets: dict[str, Any] = {}
    reference_image_ids: list[str] = []

class AssetSpecIn(BaseModel):
    canonical_entity_type: str
    canonical_entity_id: str | None = None
    name: str
    description: str = ""
    spec: dict[str, Any] = {}
    reference_prompt: str = ""
    negative_prompt: str = ""
    generation_settings: dict[str, Any] = {}
    preferred_provider: str = "comfyui"
    preferred_model: str = ""
    preferred_workflow: str = ""
    style_bible_id: str | None = None

class GenerateAssetIn(BaseModel):
    spec_id: str | None = None
    project_id: str | None = None
    canonical_entity_type: str | None = None
    canonical_entity_id: str | None = None
    asset_category: str = "character"
    asset_type: str = "master"
    name: str | None = None
    prompt: str = ""
    negative_prompt: str = ""
    provider: str = "comfyui"
    model: str = ""
    workflow: str = ""
    generation_type: str = "text_to_image"  # text_to_image|image_to_image|variation
    input_reference_images: list[str] = []  # asset_image_ids or file paths
    generation_settings: dict[str, Any] = {}
    seed: int | None = None
    parent_image_id: str | None = None

class ApproveImageIn(BaseModel):
    status: Literal["APPROVED", "REJECTED", "NEEDS_REVIEW"] = "APPROVED"
    notes: str = ""
    set_as_master: bool = False

class QualityOverrideIn(BaseModel):
    check_name: str
    notes: str


def _style_bible_dict(r: VisualStyleBible) -> dict[str, Any]:
    return {
        "id": r.id, "project_id": r.project_id, "name": r.name,
        "art_direction": r.art_direction, "visual_genre": r.visual_genre,
        "rendering_style": r.rendering_style, "realism_level": r.realism_level,
        "color_palette": _j(r.color_palette_json, []),
        "lighting_philosophy": r.lighting_philosophy, "contrast": r.contrast,
        "materials": r.materials, "texture": r.texture,
        "environmental_mood": r.environmental_mood, "camera_aesthetic": r.camera_aesthetic,
        "composition_preferences": r.composition_preferences,
        "image_quality_targets": _j(r.image_quality_targets_json, {}),
        "reference_image_ids": _j(r.reference_image_ids_json, []),
        "approval_status": r.approval_status, "version": r.version,
        "created_at": r.created_at.isoformat() if r.created_at else None,
        "updated_at": r.updated_at.isoformat() if r.updated_at else None,
    }

def _spec_dict(r: AssetSpecification) -> dict[str, Any]:
    return {
        "id": r.id, "project_id": r.project_id,
        "canonical_entity_type": r.canonical_entity_type,
        "canonical_entity_id": r.canonical_entity_id,
        "name": r.name, "description": r.description,
        "spec": _j(r.spec_json, {}),
        "reference_prompt": r.reference_prompt,
        "negative_prompt": r.negative_prompt,
        "generation_settings": _j(r.generation_settings_json, {}),
        "preferred_provider": r.preferred_provider,
        "preferred_model": r.preferred_model,
        "preferred_workflow": r.preferred_workflow,
        "style_bible_id": r.style_bible_id,
        "master_image_id": r.master_image_id,
        "approval_status": r.approval_status,
        "version": r.version,
        "created_at": r.created_at.isoformat() if r.created_at else None,
        "updated_at": r.updated_at.isoformat() if r.updated_at else None,
    }

def _image_dict(r: AssetImage) -> dict[str, Any]:
    return {
        "id": r.id, "project_id": r.project_id, "spec_id": r.spec_id,
        "canonical_entity_type": r.canonical_entity_type,
        "canonical_entity_id": r.canonical_entity_id,
        "asset_category": r.asset_category, "asset_type": r.asset_type,
        "name": r.name, "file_path": r.file_path, "thumbnail_path": r.thumbnail_path,
        "file_format": r.file_format, "width": r.width, "height": r.height,
        "file_size_bytes": r.file_size_bytes, "sha256": r.sha256,
        "parent_image_id": r.parent_image_id, "version": r.version,
        "generation_source": r.generation_source, "provider": r.provider,
        "model": r.model, "workflow": r.workflow,
        "prompt_text": r.prompt_text, "negative_prompt_text": r.negative_prompt_text,
        "generation_settings": _j(r.generation_settings_json, {}),
        "seed": r.seed, "approval_status": r.approval_status,
        "is_master": bool(r.is_master), "reuse_status": r.reuse_status,
        "metadata": _j(r.metadata_json, {}),
        "created_at": r.created_at.isoformat() if r.created_at else None,
        "updated_at": r.updated_at.isoformat() if r.updated_at else None,
    }

def _job_dict(r: AssetGenerationJob) -> dict[str, Any]:
    return {
        "id": r.id, "project_id": r.project_id, "spec_id": r.spec_id,
        "asset_image_id": r.asset_image_id, "canonical_entity_id": r.canonical_entity_id,
        "asset_category": r.asset_category, "asset_type": r.asset_type,
        "generation_type": r.generation_type, "provider": r.provider,
        "model": r.model, "workflow": r.workflow,
        "prompt": r.prompt, "negative_prompt": r.negative_prompt,
        "input_reference_images": _j(r.input_reference_images_json, []),
        "generation_settings": _j(r.generation_settings_json, {}),
        "seed": r.seed, "status": r.status, "progress": r.progress,
        "progress_message": r.progress_message, "error_message": r.error_message,
        "output_image_ids": _j(r.output_image_ids_json, []),
        "provider_job_id": r.provider_job_id,
        "started_at": r.started_at.isoformat() if r.started_at else None,
        "completed_at": r.completed_at.isoformat() if r.completed_at else None,
        "created_at": r.created_at.isoformat() if r.created_at else None,
        "updated_at": r.updated_at.isoformat() if r.updated_at else None,
    }

# -----------------------------
# ComfyUI adapter (local)
# -----------------------------

class ComfyUIError(RuntimeError):
    pass

class ComfyUIAdapter:
    def __init__(self, base_url: str | None = None, timeout: float = 30.0):
        self.base_url = (base_url or _provider_url("comfyui", "http://localhost:8188")).rstrip("/")
        self.timeout = timeout

    def _get(self, path: str, **kw):
        r = httpx.get(self.base_url + path, timeout=kw.pop("timeout", self.timeout), **kw)
        r.raise_for_status()
        return r

    def _post(self, path: str, json_body: dict | None = None, **kw):
        r = httpx.post(self.base_url + path, json=json_body, timeout=kw.pop("timeout", self.timeout), **kw)
        r.raise_for_status()
        return r

    def health(self) -> dict[str, Any]:
        try:
            r = self._get("/system_stats", timeout=5.0)
            data = r.json()
            return {"available": True, "base_url": self.base_url, "system": data.get("system", {}), "devices": data.get("devices", [])}
        except Exception as e:
            return {"available": False, "base_url": self.base_url, "error": str(e)}

    def object_info(self) -> dict[str, Any]:
        r = self._get("/object_info", timeout=30.0)
        return r.json()

    def discover(self) -> dict[str, Any]:
        """Discover capabilities/models/workflows without assuming installation."""
        result: dict[str, Any] = {"provider": "comfyui", "base_url": self.base_url, "available": False, "workflows": [], "models": {}, "capabilities": []}
        health = self.health()
        result.update({"available": health.get("available", False), "system": health.get("system"), "devices": health.get("devices", []), "health_error": health.get("error")})
        if not result["available"]:
            return result
        # workflows from local folder
        result["workflows"] = self.list_workflows()
        # object_info-derived model names (best effort)
        try:
            info = self.object_info()
            models: dict[str, list[str]] = {}
            def _extract(node_class: str, input_name: str, key: str):
                node = info.get(node_class) or {}
                inputs = (((node.get("input") or {}).get("required") or {}))
                values = inputs.get(input_name)
                if isinstance(values, list) and values and isinstance(values[0], list):
                    models[key] = [str(v) for v in values[0]]
            _extract("CheckpointLoaderSimple", "ckpt_name", "checkpoints")
            _extract("CheckpointLoader", "ckpt_name", "checkpoints")
            _extract("UNETLoader", "unet_name", "unets")
            _extract("VAELoader", "vae_name", "vaes")
            _extract("LoraLoader", "lora_name", "loras")
            _extract("ControlNetLoader", "control_net_name", "controlnets")
            result["models"] = models
            caps = ["text_to_image"]
            if "LoadImage" in info:
                caps.append("image_to_image")
            if models.get("controlnets"):
                caps.append("reference_conditioning_possible")
            result["capabilities"] = caps
            result["node_count"] = len(info)
        except Exception as e:
            result["object_info_error"] = str(e)
        return result

    def workflows_dir(self) -> Path:
        root = Path(os.getenv("SANSKRITI_DATA_ROOT", str(Path.home() / "SanskritiData"))).expanduser().resolve()
        d = root / "workflows" / "comfyui"
        d.mkdir(parents=True, exist_ok=True)
        return d

    def list_workflows(self) -> list[dict[str, Any]]:
        d = self.workflows_dir()
        out = []
        for p in sorted(d.glob("*.json")):
            item = {"name": p.stem, "filename": p.name, "path": str(p), "size_bytes": p.stat().st_size}
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                # Heuristic: API prompt format is dict of node_id -> {class_type, inputs}
                is_api = isinstance(data, dict) and any(isinstance(v, dict) and "class_type" in v for v in data.values())
                item["format"] = "comfyui_api_prompt" if is_api else "unknown_json"
                item["node_count"] = len(data) if isinstance(data, dict) else None
            except Exception as e:
                item["format"] = "invalid_json"
                item["error"] = str(e)
            out.append(item)
        return out

    def load_workflow(self, workflow: str) -> dict[str, Any]:
        """Load a workflow by filename/name/path (must be local JSON). Returns API prompt graph dict."""
        if not workflow:
            raise ComfyUIError("No workflow selected. Choose a compatible ComfyUI workflow JSON.")
        cand = Path(workflow)
        candidates = []
        if cand.is_absolute():
            candidates.append(cand)
        else:
            d = self.workflows_dir()
            candidates.extend([d / workflow, d / f"{workflow}.json", d / workflow.replace("/", os.sep)])
        found = next((p for p in candidates if p.exists() and p.is_file()), None)
        if not found:
            raise ComfyUIError(f"Workflow not found: {workflow}. Place compatible ComfyUI API prompt JSON files in {self.workflows_dir()}")
        try:
            data = json.loads(found.read_text(encoding="utf-8"))
        except Exception as e:
            raise ComfyUIError(f"Workflow JSON invalid: {found.name}: {e}") from e
        if not isinstance(data, dict) or not any(isinstance(v, dict) and "class_type" in v for v in data.values()):
            raise ComfyUIError(
                f"Workflow '{found.name}' is not in ComfyUI API prompt format (node_id -> {{class_type, inputs}}). "
                "Export the workflow in API format or provide a compatible API prompt JSON."
            )
        return data

    def apply_settings(self, prompt_graph: dict[str, Any], *, positive_prompt: str = "", negative_prompt: str = "",
                       seed: int | None = None, steps: int | None = None, cfg: float | None = None,
                       sampler_name: str | None = None, scheduler: str | None = None,
                       width: int | None = None, height: int | None = None, batch_size: int | None = None,
                       model: str = "", denoise: float | None = None, input_image_filename: str | None = None) -> dict[str, Any]:
        """Best-effort parameter injection into known ComfyUI node types. Does not change unknown structure."""
        g = json.loads(json.dumps(prompt_graph))  # deep copy
        # Find likely text encode nodes: use heuristics based on title/inputs
        positive_nodes = []
        negative_nodes = []
        for nid, node in g.items():
            if not isinstance(node, dict):
                continue
            ct = str(node.get("class_type", ""))
            inputs = node.get("inputs") or {}
            meta_title = str(((node.get("_meta") or {}).get("title") or "")).lower()
            if "cliptextencode" in ct.lower() and isinstance(inputs, dict) and "text" in inputs:
                if "neg" in meta_title:
                    negative_nodes.append(node)
                elif "pos" in meta_title:
                    positive_nodes.append(node)
                else:
                    # unknown role; collect later
                    pass
        # fallback: if exactly 2 CLIPTextEncode nodes, assign by current text emptiness/length heuristically
        clip_nodes = [n for n in g.values() if isinstance(n, dict) and "cliptextencode" in str(n.get("class_type","")).lower() and isinstance(n.get("inputs"), dict) and "text" in n.get("inputs")]
        if not positive_nodes and not negative_nodes and len(clip_nodes) >= 2:
            # common pattern: first encountered is positive, second negative; but safer to use meta or keep order
            # We'll leave as-is unless user gave prompt and there are clear slots.
            positive_nodes = [clip_nodes[0]]
            negative_nodes = [clip_nodes[1]]
        if positive_prompt and positive_nodes:
            for n in positive_nodes:
                n["inputs"]["text"] = positive_prompt
        if negative_prompt and negative_nodes:
            for n in negative_nodes:
                n["inputs"]["text"] = negative_prompt

        for node in g.values():
            if not isinstance(node, dict):
                continue
            ct = str(node.get("class_type", ""))
            inputs = node.get("inputs")
            if not isinstance(inputs, dict):
                continue
            if "KSampler" in ct:
                if seed is not None: inputs["seed"] = int(seed)
                if steps is not None: inputs["steps"] = int(steps)
                if cfg is not None: inputs["cfg"] = float(cfg)
                if sampler_name: inputs["sampler_name"] = sampler_name
                if scheduler: inputs["scheduler"] = scheduler
                if denoise is not None: inputs["denoise"] = float(denoise)
            if ct in ("EmptyLatentImage",) or ct.endswith("EmptyLatentImage"):
                if width is not None: inputs["width"] = int(width)
                if height is not None: inputs["height"] = int(height)
                if batch_size is not None: inputs["batch_size"] = int(batch_size)
            if model and ct in ("CheckpointLoaderSimple", "CheckpointLoader", "UNETLoader"):
                for k in ("ckpt_name", "unet_name"):
                    if k in inputs:
                        inputs[k] = model
            if input_image_filename and ct == "LoadImage" and "image" in inputs:
                inputs["image"] = input_image_filename
        return g

    def upload_image(self, file_path: Path, subfolder: str = "", image_type: str = "input") -> dict[str, Any]:
        with file_path.open("rb") as f:
            r = httpx.post(self.base_url + "/upload/image", data={"subfolder": subfolder, "type": image_type}, files={"image": (file_path.name, f)}, timeout=60.0)
        r.raise_for_status()
        return r.json()

    def submit_prompt(self, prompt_graph: dict[str, Any], client_id: str | None = None) -> str:
        body: dict[str, Any] = {"prompt": prompt_graph}
        if client_id:
            body["client_id"] = client_id
        r = self._post("/prompt", json_body=body, timeout=60.0)
        data = r.json()
        prompt_id = data.get("prompt_id")
        if not prompt_id:
            raise ComfyUIError(f"ComfyUI did not return prompt_id: {data}")
        # ComfyUI returns node_errors / error sometimes
        if data.get("node_errors"):
            raise ComfyUIError(f"ComfyUI node errors: {data.get('node_errors')}")
        return str(prompt_id)

    def history(self, prompt_id: str) -> dict[str, Any]:
        r = self._get(f"/history/{prompt_id}", timeout=30.0)
        return r.json()

    def queue(self) -> dict[str, Any]:
        r = self._get("/queue", timeout=10.0)
        return r.json()

    def interrupt(self) -> None:
        try:
            self._post("/interrupt", json_body={}, timeout=10.0)
        except Exception:
            pass

    def download_view(self, filename: str, subfolder: str = "", folder_type: str = "output") -> bytes:
        r = self._get("/view", params={"filename": filename, "subfolder": subfolder, "type": folder_type}, timeout=120.0)
        return r.content

# -----------------------------
# Quality checks / storage
# -----------------------------

def _asset_images_dir(project_id: str) -> Path:
    d = _project_path(project_id) / "assets" / "generated"
    d.mkdir(parents=True, exist_ok=True)
    return d

def _asset_thumbs_dir(project_id: str) -> Path:
    d = _project_path(project_id) / "assets" / "thumbnails"
    d.mkdir(parents=True, exist_ok=True)
    return d

def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def _image_dimensions_format(data: bytes) -> tuple[int | None, int | None, str]:
    # Minimal header parsing for PNG/JPEG/WEBP to avoid hard dependency on PIL.
    try:
        if data.startswith(b"\x89PNG\r\n\x1a\n") and len(data) >= 24:
            w = int.from_bytes(data[16:20], "big")
            h = int.from_bytes(data[20:24], "big")
            return w, h, "png"
        if data.startswith(b"\xff\xd8"):
            # JPEG SOF scan
            i = 2
            while i < len(data) - 9:
                if data[i] != 0xFF:
                    i += 1; continue
                marker = data[i+1]
                if marker in (0xD8, 0xD9) or 0xD0 <= marker <= 0xD7:
                    i += 2; continue
                seglen = int.from_bytes(data[i+2:i+4], "big")
                if seglen < 2: break
                if 0xC0 <= marker <= 0xC2 and i + 8 < len(data):
                    h = int.from_bytes(data[i+5:i+7], "big")
                    w = int.from_bytes(data[i+7:i+9], "big")
                    return w, h, "jpg"
                i += 2 + seglen
            return None, None, "jpg"
        if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
            # VP8X/VP8/VP8L basic
            if data[12:16] == b"VP8X" and len(data) >= 30:
                w = int.from_bytes(data[24:27], "little") + 1
                h = int.from_bytes(data[27:30], "little") + 1
                return w, h, "webp"
            return None, None, "webp"
    except Exception:
        pass
    return None, None, ""

def _make_thumbnail(src: Path, dst: Path, max_size: int = 512) -> bool:
    # Try PIL if available; otherwise skip (thumbnail is optional but we record it).
    try:
        from PIL import Image  # type: ignore
        with Image.open(src) as im:
            im.thumbnail((max_size, max_size))
            im.save(dst, format="PNG")
        return True
    except Exception:
        return False

def _run_quality_checks(project_id: str, image: AssetImage) -> list[dict[str, Any]]:
    checks: list[dict[str, Any]] = []
    def add(name, status, message, severity="info", details=None):
        checks.append({"check_name": name, "status": status, "message": message, "severity": severity, "details": details or {}})

    p = Path(image.file_path)
    exists = p.exists() and p.is_file()
    add("file_exists", "PASSED" if exists else "FAILED", "File exists on disk." if exists else f"Missing file: {image.file_path}", "error" if not exists else "info")
    if not exists:
        return checks
    data = p.read_bytes()
    size = len(data)
    add("file_size", "PASSED" if size > 0 else "FAILED", f"File size {size} bytes.", "error" if size == 0 else "info", {"file_size_bytes": size})
    fmt = (image.file_format or "").lower().lstrip(".")
    allowed = {"png", "jpg", "jpeg", "webp"}
    add("file_format", "PASSED" if fmt in allowed else "FAILED", f"Format '{fmt or 'unknown'}' {'is supported' if fmt in allowed else 'is not in supported set (png/jpg/webp)'}", "error" if fmt not in allowed else "info")
    w, h, detected = _image_dimensions_format(data)
    if w and h:
        add("image_dimensions", "PASSED", f"Dimensions {w}x{h}.", "info", {"width": w, "height": h, "detected_format": detected})
        # aspect ratio sanity / resolution check
        if w < 256 or h < 256:
            add("resolution_minimum", "WARNING", f"Image is small ({w}x{h}); may be unsuitable as a master reference.", "warning")
        else:
            add("resolution_minimum", "PASSED", f"Resolution {w}x{h} meets minimum.", "info")
    else:
        add("image_dimensions", "WARNING", "Could not parse dimensions from header; manual review required.", "warning")
    # corrupt check via PIL if available
    pil_ok = None
    try:
        from PIL import Image  # type: ignore
        with Image.open(p) as im:
            im.verify()
        pil_ok = True
    except Exception as e:
        if "No module named" in str(e):
            pil_ok = None
        else:
            pil_ok = False
            add("image_corrupt", "FAILED", f"Image appears corrupt: {e}", "error")
    if pil_ok is True:
        add("image_corrupt", "PASSED", "Image opened and verified.", "info")
    elif pil_ok is None:
        add("image_corrupt", "MANUAL_REVIEW", "PIL not available for deep corruption check; header checks passed.", "warning")
    # duplicate hash
    with Session() as s:
        dup = s.scalar(select(AssetImage.id).where(AssetImage.project_id == project_id, AssetImage.sha256 == image.sha256, AssetImage.id != image.id))
    if dup:
        add("duplicate_hash", "WARNING", f"Another asset image has the same SHA256 ({dup}).", "warning", {"duplicate_of": dup})
    else:
        add("duplicate_hash", "PASSED", "No duplicate SHA256 found in project.", "info")
    # metadata/entity association
    if image.canonical_entity_type and (image.canonical_entity_type in ("CHARACTER","LOCATION","OBJECT","STYLE","ENVIRONMENT")):
        add("entity_association_type", "PASSED", f"Canonical entity type '{image.canonical_entity_type}' is valid.", "info")
    else:
        add("entity_association_type", "WARNING", "Missing or unknown canonical entity type; manual review required.", "warning")
    if image.canonical_entity_id:
        add("entity_association_id", "PASSED", "Canonical entity ID is present.", "info")
    elif image.canonical_entity_type in ("CHARACTER","LOCATION","OBJECT"):
        add("entity_association_id", "FAILED", "Canonical entity ID missing for entity-linked asset.", "error")
    else:
        add("entity_association_id", "WARNING", "No canonical entity ID (may be acceptable for style/environment reference).", "warning")
    if image.thumbnail_path and Path(image.thumbnail_path).exists():
        add("thumbnail", "PASSED", "Thumbnail exists.", "info")
    else:
        add("thumbnail", "WARNING", "Thumbnail missing.", "warning")
    # required reference assets check (basic): master should exist for entity specs
    return checks

def _store_quality_checks(project_id: str, asset_image_id: str, checks: list[dict[str, Any]]) -> None:
    with Session.begin() as s:
        old = list(s.scalars(select(AssetQualityCheck).where(AssetQualityCheck.asset_image_id == asset_image_id)))
        for row in old:
            s.delete(row)
        for c in checks:
            s.add(AssetQualityCheck(project_id=project_id, asset_image_id=asset_image_id, check_name=c["check_name"], status=c["status"], severity=c.get("severity","info"), message=c.get("message",""), details_json=_jd(c.get("details") or {})))

# -----------------------------
# Job manager / ComfyUI execution
# -----------------------------

import threading, time as _time

_GPU_LOCK = threading.Lock()
_WORKER_THREAD: threading.Thread | None = None
_WORKER_STOP = False

def _update_job(job_id: str, **fields):
    with Session.begin() as s:
        job = s.get(AssetGenerationJob, job_id)
        if not job:
            return
        for k, v in fields.items():
            setattr(job, k, v)
        job.updated_at = utcnow()

def _mark_interrupted_jobs_on_startup() -> None:
    try:
        with Session.begin() as s:
            rows = list(s.scalars(select(AssetGenerationJob).where(AssetGenerationJob.status.in_(["RUNNING","INITIALIZING","QUEUED"]))))
            for r in rows:
                # QUEUED jobs can remain queued; running/initializing were interrupted.
                if r.status in ("RUNNING","INITIALIZING"):
                    r.status = "FAILED"
                    r.error_message = (r.error_message or "") + (" | " if r.error_message else "") + "Interrupted by application restart. Retry to resubmit."
                    r.completed_at = utcnow()
                    r.updated_at = utcnow()
                elif r.status == "QUEUED":
                    # keep queued; worker will pick up when started
                    r.updated_at = utcnow()
    except Exception:
        pass

def _resolve_reference_image_path(project_id: str, ref: str) -> Path | None:
    # ref can be asset_image_id or a local path
    if not ref:
        return None
    p = Path(ref)
    if p.exists() and p.is_file():
        return p
    with Session() as s:
        img = s.get(AssetImage, ref)
        if img and img.project_id == project_id and img.file_path:
            p2 = Path(img.file_path)
            if p2.exists():
                return p2
    return None

def _create_asset_image_record(*, project_id: str, spec_id: str | None, canonical_entity_type: str, canonical_entity_id: str | None,
                               asset_category: str, asset_type: str, name: str, file_path: Path, parent_image_id: str | None,
                               generation_source: str, provider: str, model: str, workflow: str, prompt_text: str, negative_prompt_text: str,
                               generation_settings: dict[str, Any], seed: int | None, metadata: dict[str, Any] | None = None) -> AssetImage:
    data = file_path.read_bytes()
    w, h, fmt = _image_dimensions_format(data)
    sha = _sha256_bytes(data)
    # version: count existing for same spec+type or same entity+type
    with Session.begin() as s:
        existing = list(s.scalars(select(AssetImage).where(AssetImage.project_id == project_id, AssetImage.spec_id == spec_id, AssetImage.asset_type == asset_type))) if spec_id else []
        version = (max([x.version for x in existing], default=0) + 1)
        thumb_path = ""
        thumb_file = _asset_thumbs_dir(project_id) / f"{file_path.stem}.thumb.png"
        if _make_thumbnail(file_path, thumb_file):
            thumb_path = str(thumb_file)
        row = AssetImage(
            project_id=project_id, spec_id=spec_id,
            canonical_entity_type=canonical_entity_type, canonical_entity_id=canonical_entity_id,
            asset_category=asset_category, asset_type=asset_type, name=name,
            file_path=str(file_path), thumbnail_path=thumb_path,
            file_format=fmt or file_path.suffix.lstrip('.').lower(),
            width=w, height=h, file_size_bytes=len(data), sha256=sha,
            parent_image_id=parent_image_id, version=version,
            generation_source=generation_source, provider=provider, model=model, workflow=workflow,
            prompt_text=prompt_text, negative_prompt_text=negative_prompt_text,
            generation_settings_json=_jd(generation_settings), seed=seed,
            approval_status="NEEDS_REVIEW", is_master=False, reuse_status="ACTIVE",
            metadata_json=_jd(metadata or {}),
        )
        s.add(row)
        s.flush()
        # quality checks
        checks = _run_quality_checks(project_id, row)
        for c in checks:
            s.add(AssetQualityCheck(project_id=project_id, asset_image_id=row.id, check_name=c["check_name"], status=c["status"], severity=c.get("severity","info"), message=c.get("message",""), details_json=_jd(c.get("details") or {})))
        # also create Phase 2 registry Asset entry for visibility? keep as linked metadata record without overwriting existing.
        # We create a registry record of entity_type OTHER is not right; better link via Asset when useful.
        img_id = row.id
    with Session() as s:
        return s.get(AssetImage, img_id)  # type: ignore

def _run_generation_job(job_id: str) -> None:
    with Session() as s:
        job = s.get(AssetGenerationJob, job_id)
        if not job:
            return
        if job.status in ("CANCELLED","COMPLETED"):
            return
        job.status = "INITIALIZING"
        job.started_at = job.started_at or utcnow()
        job.updated_at = utcnow()
        job.progress_message = "Initializing ComfyUI generation"
        s.commit()
        job_snapshot = _job_dict(job)

    # GPU lock - single concurrency
    acquired = _GPU_LOCK.acquire(timeout=1)
    if not acquired:
        _update_job(job_id, status="QUEUED", progress_message="Waiting for GPU lock (another generation is running)")
        # try again later by spawning worker loop check
        return
    try:
        _update_job(job_id, status="RUNNING", progress_message="Submitting workflow to ComfyUI", progress=0.0)
        adapter = ComfyUIAdapter()
        health = adapter.health()
        if not health.get("available"):
            raise ComfyUIError(f"ComfyUI unavailable at {adapter.base_url}: {health.get('error','no response')}")

        # load workflow
        workflow_ref = job_snapshot["workflow"] or ""
        if not workflow_ref:
            raise ComfyUIError("No workflow selected. Select a compatible ComfyUI API workflow JSON before generation.")
        graph = adapter.load_workflow(workflow_ref)
        settings = job_snapshot.get("generation_settings") or {}
        # resolve reference image (image-to-image) - upload to comfy input if local
        input_image_filename = None
        refs = job_snapshot.get("input_reference_images") or []
        if refs:
            ref_path = _resolve_reference_image_path(job_snapshot["project_id"], refs[0])
            if ref_path:
                try:
                    up = adapter.upload_image(ref_path)
                    input_image_filename = up.get("name") or ref_path.name
                except Exception as e:
                    raise ComfyUIError(f"Failed to upload reference image to ComfyUI: {e}") from e
            else:
                raise ComfyUIError(f"Reference image not found: {refs[0]}")

        seed = job_snapshot.get("seed")
        if seed is None:
            # deterministic-ish random seed recorded for traceability
            seed = int(uuid.uuid4().int % 2_147_483_647)
            _update_job(job_id, seed=seed)

        graph = adapter.apply_settings(
            graph,
            positive_prompt=job_snapshot.get("prompt") or "",
            negative_prompt=job_snapshot.get("negative_prompt") or "",
            seed=seed,
            steps=settings.get("steps"),
            cfg=settings.get("cfg"),
            sampler_name=settings.get("sampler_name"),
            scheduler=settings.get("scheduler"),
            width=settings.get("width"),
            height=settings.get("height"),
            batch_size=settings.get("batch_size", 1),
            model=job_snapshot.get("model") or "",
            denoise=settings.get("denoise"),
            input_image_filename=input_image_filename,
        )
        job_name = (settings.get("_name") or job_snapshot.get("asset_type") or "asset")
        canonical_entity_type = (settings.get("_canonical_entity_type") or "STYLE")

        client_id = f"sanskriti-{job_id[:8]}"
        prompt_id = adapter.submit_prompt(graph, client_id=client_id)
        _update_job(job_id, provider_job_id=prompt_id, progress_message="Submitted to ComfyUI. Waiting for execution.", status="RUNNING")

        # Poll history / queue for actual completion. No fake progress.
        deadline = _time.time() + float(settings.get("timeout_seconds", 1800))
        last_msg = ""
        while _time.time() < deadline:
            with Session() as s:
                cur = s.get(AssetGenerationJob, job_id)
                if cur and cur.status == "CANCELLED":
                    try: adapter.interrupt()
                    except Exception: pass
                    return
            try:
                hist = adapter.history(prompt_id)
                item = hist.get(prompt_id) if isinstance(hist, dict) else None
                if item:
                    status = (item.get("status") or {})
                    status_str = status.get("status_str") or status.get("status") or ""
                    if status.get("completed") is True or str(status_str).lower() in ("success","completed"):
                        # collect outputs
                        outputs = item.get("outputs") or {}
                        saved_ids: list[str] = []
                        out_index = 0
                        for _node_id, out in outputs.items():
                            if not isinstance(out, dict):
                                continue
                            images = out.get("images") or []
                            for im in images:
                                filename = im.get("filename")
                                if not filename:
                                    continue
                                subfolder = im.get("subfolder", "")
                                folder_type = im.get("type", "output")
                                data = adapter.download_view(filename, subfolder=subfolder, folder_type=folder_type)
                                # determine extension
                                ext = Path(filename).suffix.lower() or ".png"
                                safe_base = _safe_name(job_snapshot.get("name") or job_snapshot.get("asset_type") or "asset")
                                out_dir = _asset_images_dir(job_snapshot["project_id"])
                                stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                                fname = f"{safe_base}_{job_snapshot.get('asset_type','asset')}_{stamp}_{job_id[:8]}_{out_index}{ext}"
                                out_path = out_dir / fname
                                # immutable: never overwrite
                                n = 1
                                while out_path.exists():
                                    out_path = out_dir / f"{safe_base}_{job_snapshot.get('asset_type','asset')}_{stamp}_{job_id[:8]}_{out_index}_{n}{ext}"
                                    n += 1
                                out_path.write_bytes(data)
                                img_row = _create_asset_image_record(
                                    project_id=job_snapshot["project_id"], spec_id=job_snapshot.get("spec_id"),
                                    canonical_entity_type=canonical_entity_type,
                                    canonical_entity_id=job_snapshot.get("canonical_entity_id"),
                                    asset_category=job_snapshot.get("asset_category") or "character",
                                    asset_type=job_snapshot.get("asset_type") or "reference",
                                    name=job_name,
                                    file_path=out_path, parent_image_id=None,
                                    generation_source="comfyui", provider="comfyui", model=job_snapshot.get("model") or "",
                                    workflow=job_snapshot.get("workflow") or "",
                                    prompt_text=job_snapshot.get("prompt") or "", negative_prompt_text=job_snapshot.get("negative_prompt") or "",
                                    generation_settings=settings, seed=seed,
                                    metadata={"comfyui_prompt_id": prompt_id, "source_filename": filename, "source_subfolder": subfolder, "source_type": folder_type},
                                )
                                saved_ids.append(img_row.id)
                                out_index += 1
                        if not saved_ids:
                            raise ComfyUIError("ComfyUI completed but returned no output images. Check workflow outputs (SaveImage/PreviewImage).")
                        _update_job(job_id, status="COMPLETED", progress=100.0, progress_message=f"Completed. {len(saved_ids)} image(s) saved.", output_image_ids_json=_jd(saved_ids), completed_at=utcnow(), asset_image_id=saved_ids[0])
                        # link first image to spec master if spec has none
                        with Session.begin() as s:
                            job = s.get(AssetGenerationJob, job_id)
                            if job and job.spec_id:
                                spec = s.get(AssetSpecification, job.spec_id)
                                if spec and not spec.master_image_id:
                                    # do not auto-approve; but set as candidate master reference only when no master exists? safer to not set.
                                    pass
                        return
                    if str(status_str).lower() in ("error","failed"):
                        msgs = status.get("messages") or []
                        raise ComfyUIError(f"ComfyUI execution failed: {msgs or status}")
                # queue position / pending
                q = adapter.queue()
                running = q.get("queue_running") or []
                pending = q.get("queue_pending") or []
                pos_msg = "Running in ComfyUI" if any((x[1] == prompt_id) for x in running if isinstance(x, list) and len(x) > 1) else None
                if not pos_msg:
                    for idx, x in enumerate(pending):
                        if isinstance(x, list) and len(x) > 1 and x[1] == prompt_id:
                            pos_msg = f"Queued in ComfyUI (position {idx+1})"
                            break
                pos_msg = pos_msg or "Waiting for ComfyUI history"
                if pos_msg != last_msg:
                    _update_job(job_id, progress_message=pos_msg)
                    last_msg = pos_msg
            except ComfyUIError:
                raise
            except Exception as e:
                # transient polling error; keep job running
                _update_job(job_id, progress_message=f"Polling ComfyUI: {e}")
            _time.sleep(2.0)
        raise ComfyUIError("Timed out waiting for ComfyUI result. Check ComfyUI queue/history; you may retry.")
    except Exception as e:
        _update_job(job_id, status="FAILED", error_message=str(e), progress_message="Failed", completed_at=utcnow())
    finally:
        try:
            _GPU_LOCK.release()
        except RuntimeError:
            pass

def _next_queued_job_id() -> str | None:
    with Session() as s:
        row = s.scalar(select(AssetGenerationJob).where(AssetGenerationJob.status.in_(["QUEUED","PENDING"])).order_by(AssetGenerationJob.created_at))
        return row.id if row else None

def _worker_loop():
    global _WORKER_THREAD
    while not _WORKER_STOP:
        job_id = _next_queued_job_id()
        if not job_id:
            _time.sleep(1.0)
            continue
        # mark queued->running inside runner
        try:
            _run_generation_job(job_id)
        except Exception:
            # _run_generation_job handles its own failures
            _time.sleep(1.0)
        _time.sleep(0.2)

def _ensure_worker():
    global _WORKER_THREAD
    if _WORKER_THREAD and _WORKER_THREAD.is_alive():
        return
    _WORKER_THREAD = threading.Thread(target=_worker_loop, name="asset-generation-worker", daemon=True)
    _WORKER_THREAD.start()

def _recover_and_start_worker():
    _mark_interrupted_jobs_on_startup()
    # If there are queued jobs, start worker
    if _next_queued_job_id():
        _ensure_worker()

# -----------------------------
# API: Style Bible
# -----------------------------

@router.get("/api/v1/projects/{project_id}/style-bible")
def get_style_bible(project_id: str):
    _project(project_id)
    with Session() as s:
        row = s.scalar(select(VisualStyleBible).where(VisualStyleBible.project_id == project_id).order_by(VisualStyleBible.updated_at.desc()))
        return _style_bible_dict(row) if row else None

@router.put("/api/v1/projects/{project_id}/style-bible")
def upsert_style_bible(project_id: str, data: StyleBibleIn):
    _project(project_id)
    with Session.begin() as s:
        row = s.scalar(select(VisualStyleBible).where(VisualStyleBible.project_id == project_id).order_by(VisualStyleBible.updated_at.desc()))
        if row is None:
            row = VisualStyleBible(project_id=project_id)
            s.add(row)
            s.flush()
        row.name = data.name
        row.art_direction = data.art_direction
        row.visual_genre = data.visual_genre
        row.rendering_style = data.rendering_style
        row.realism_level = data.realism_level
        row.color_palette_json = _jd(data.color_palette)
        row.lighting_philosophy = data.lighting_philosophy
        row.contrast = data.contrast
        row.materials = data.materials
        row.texture = data.texture
        row.environmental_mood = data.environmental_mood
        row.camera_aesthetic = data.camera_aesthetic
        row.composition_preferences = data.composition_preferences
        row.image_quality_targets_json = _jd(data.image_quality_targets)
        row.reference_image_ids_json = _jd(data.reference_image_ids)
        row.version += 1
        row.updated_at = utcnow()
        s.flush()
        return _style_bible_dict(row)

@router.post("/api/v1/projects/{project_id}/style-bible/approve")
def approve_style_bible(project_id: str):
    _project(project_id)
    with Session.begin() as s:
        row = s.scalar(select(VisualStyleBible).where(VisualStyleBible.project_id == project_id).order_by(VisualStyleBible.updated_at.desc()))
        if not row:
            raise HTTPException(404, "No style bible found")
        row.approval_status = "APPROVED"
        row.updated_at = utcnow()
        s.add(AssetApproval(project_id=project_id, spec_id=None, action="APPROVED_STYLE_BIBLE", notes=row.id))
        return _style_bible_dict(row)


# -----------------------------
# API: ComfyUI discovery
# -----------------------------

@router.get("/api/v1/providers/comfyui/discover")
def comfyui_discover():
    return ComfyUIAdapter().discover()

@router.get("/api/v1/providers/comfyui/workflows")
def comfyui_workflows():
    return {"workflows": ComfyUIAdapter().list_workflows(), "workflows_dir": str(ComfyUIAdapter().workflows_dir())}


# -----------------------------
# API: Specs / requirement extraction
# -----------------------------

def _latest_approved_production_blueprint(project_id: str) -> dict[str, Any] | None:
    with Session() as s:
        pb = s.scalar(select(ProductionBlueprint).where(ProductionBlueprint.project_id == project_id).order_by(ProductionBlueprint.updated_at.desc()))
        if not pb:
            return None
        # prefer approved version payload
        row = s.scalar(select(ProductionBlueprintVersion).where(ProductionBlueprintVersion.blueprint_id == pb.id).order_by(ProductionBlueprintVersion.version.desc()))
        if row:
            payload = _j(row.payload_json, {})
            payload["_blueprint_id"] = pb.id
            payload["_version"] = row.version
            payload["_approval_status"] = row.approval_status
            return payload
        return None

def _latest_approved_creative(project_id: str) -> dict[str, Any] | None:
    with Session() as s:
        row = s.scalar(select(BlueprintVersion).join(CreativeBlueprint, CreativeBlueprint.id == BlueprintVersion.blueprint_id).where(CreativeBlueprint.project_id == project_id).order_by(BlueprintVersion.version.desc()))
        if not row:
            return None
        return _j(row.payload_json, {})

def _build_character_spec(entity: dict[str, Any], style: dict[str, Any] | None) -> dict[str, Any]:
    attrs = entity.get("attributes") or {}
    return {
        "character_id": entity.get("id"),
        "character_name": entity.get("name"),
        "canonical_description": entity.get("description") or attrs.get("appearance") or "",
        "physical_appearance": attrs.get("appearance", "unknown"),
        "face_structure": attrs.get("face", attrs.get("face_structure", "unknown")),
        "hair": attrs.get("hair", "unknown"),
        "skin_appearance": attrs.get("skin", "as described by approved design; do not invent unspecified details"),
        "body_characteristics": attrs.get("body", attrs.get("build", "unknown")),
        "clothing": attrs.get("clothing", "unknown"),
        "accessories": attrs.get("accessories", "unknown"),
        "distinctive_features": attrs.get("distinctive_features", attrs.get("marks", "unknown")),
        "age": attrs.get("age", "unknown"),
        "role": entity.get("narrative_role") or entity.get("role") or "unknown",
        "approved_visual_style": (style or {}).get("rendering_style") or (style or {}).get("art_direction") or "",
    }

def _build_location_spec(entity: dict[str, Any], style: dict[str, Any] | None) -> dict[str, Any]:
    attrs = entity.get("attributes") or {}
    return {
        "location_id": entity.get("id"),
        "location_name": entity.get("name"),
        "location_category": entity.get("category", "unknown"),
        "canonical_description": entity.get("description") or "",
        "architecture": attrs.get("architecture", "unknown"),
        "interior_exterior": attrs.get("interior_exterior", attrs.get("type", "unknown")),
        "geography": attrs.get("geography", "unknown"),
        "environment": attrs.get("environment", "unknown"),
        "materials": attrs.get("materials", "unknown"),
        "lighting": attrs.get("lighting", "unknown"),
        "colour_palette": attrs.get("colour_palette", attrs.get("color_palette", [])),
        "atmosphere": attrs.get("atmosphere", "unknown"),
        "important_visual_elements": attrs.get("important_visual_elements", attrs.get("landmarks", [])),
        "approved_visual_style": (style or {}).get("rendering_style") or "",
    }

def _build_object_spec(entity: dict[str, Any], style: dict[str, Any] | None) -> dict[str, Any]:
    attrs = entity.get("attributes") or {}
    return {
        "object_id": entity.get("id"),
        "object_name": entity.get("name"),
        "category": entity.get("category", "other"),
        "canonical_description": entity.get("description") or "",
        "physical_characteristics": attrs.get("physical_characteristics", attrs.get("appearance", "unknown")),
        "material": attrs.get("material", "unknown"),
        "colour": attrs.get("colour", attrs.get("color", "unknown")),
        "shape": attrs.get("shape", "unknown"),
        "proportions": attrs.get("proportions", "unknown"),
        "condition": attrs.get("condition", "unknown"),
        "functional_details": attrs.get("functional_details", "unknown"),
        "distinctive_features": attrs.get("distinctive_features", "unknown"),
        "importance": entity.get("importance", "unknown"),
        "approved_visual_style": (style or {}).get("rendering_style") or "",
    }

def _default_prompt_for_spec(kind: str, spec: dict[str, Any], style: dict[str, Any] | None) -> str:
    style_bits = []
    if style:
        for k in ["rendering_style", "visual_genre", "art_direction", "camera_aesthetic", "lighting_philosophy", "environmental_mood"]:
            v = style.get(k)
            if v: style_bits.append(f"{k.replace('_',' ')}: {v}")
        pal = style.get("color_palette") or []
        if pal: style_bits.append("color palette: " + ", ".join(map(str, pal)))
    style_text = "; ".join(style_bits)
    if kind == "CHARACTER":
        parts = [f"Character reference: {spec.get('character_name','')}", spec.get('canonical_description',''),
                 f"appearance: {spec.get('physical_appearance','')}", f"face: {spec.get('face_structure','')}",
                 f"hair: {spec.get('hair','')}", f"body: {spec.get('body_characteristics','')}",
                 f"clothing: {spec.get('clothing','')}", f"accessories: {spec.get('accessories','')}",
                 f"distinctive features: {spec.get('distinctive_features','')}", "full body, neutral pose, clear silhouette, consistent identity, production reference"]
    elif kind == "LOCATION":
        parts = [f"Location reference: {spec.get('location_name','')}", spec.get('canonical_description',''),
                 f"category: {spec.get('location_category','')}", f"architecture: {spec.get('architecture','')}",
                 f"environment: {spec.get('environment','')}", f"lighting: {spec.get('lighting','')}",
                 f"atmosphere: {spec.get('atmosphere','')}", "establishing view, production reference, clear composition"]
    else:
        parts = [f"Object/prop reference: {spec.get('object_name','')}", spec.get('canonical_description',''),
                 f"material: {spec.get('material','')}", f"colour: {spec.get('colour','')}", f"shape: {spec.get('shape','')}",
                 f"distinctive features: {spec.get('distinctive_features','')}", "clean isolated reference view, production reference"]
    if style_text:
        parts.append("style: " + style_text)
    return ", ".join([p for p in parts if p and str(p).strip() and str(p).strip().lower() != "unknown"])

def _ensure_spec(project_id: str, *, entity_type: str, entity_id: str | None, name: str, description: str, spec: dict[str, Any], prompt: str, style_bible_id: str | None) -> AssetSpecification:
    with Session.begin() as s:
        existing = s.scalar(select(AssetSpecification).where(AssetSpecification.project_id == project_id, AssetSpecification.canonical_entity_type == entity_type, AssetSpecification.canonical_entity_id == entity_id))
        if existing:
            # do not overwrite approved master spec blindly; update only if draft
            if existing.approval_status not in ("APPROVED","LOCKED"):
                existing.name = name
                existing.description = description
                existing.spec_json = _jd(spec)
                if not existing.reference_prompt:
                    existing.reference_prompt = prompt
                existing.style_bible_id = style_bible_id or existing.style_bible_id
                existing.updated_at = utcnow()
            return existing
        row = AssetSpecification(project_id=project_id, canonical_entity_type=entity_type, canonical_entity_id=entity_id, name=name, description=description, spec_json=_jd(spec), reference_prompt=prompt, style_bible_id=style_bible_id)
        s.add(row)
        s.flush()
        return row

@router.post("/api/v1/projects/{project_id}/asset-specs/sync")
def sync_asset_specs(project_id: str):
    """Extract required assets from approved blueprints/entities and create missing specs (no duplicates)."""
    _project(project_id)
    creative = _latest_approved_creative(project_id)
    prod = _latest_approved_production_blueprint(project_id)
    with Session() as s:
        sb = s.scalar(select(VisualStyleBible).where(VisualStyleBible.project_id == project_id).order_by(VisualStyleBible.updated_at.desc()))
    style = _style_bible_dict(sb) if sb else None

    chars = (creative or {}).get("characters") or []
    locs = (creative or {}).get("locations") or []
    objs = (creative or {}).get("objects") or []
    # fallback to DB entities if no creative blueprint
    if not creative:
        with Session() as s:
            chars = [{"id": c.id, "name": c.name, "description": "", "attributes": _j(c.attributes_json, {}), "narrative_role": c.narrative_role} for c in s.scalars(select(Character).where(Character.project_id==project_id, Character.archived_at.is_(None)))]
            locs = [{"id": l.id, "name": l.name, "description": l.description, "attributes": _j(l.attributes_json, {}), "category": l.category} for l in s.scalars(select(Location).where(Location.project_id==project_id, Location.archived_at.is_(None)))]
            objs = [{"id": o.id, "name": o.name, "description": o.description, "attributes": _j(o.attributes_json, {}), "category": o.category, "importance": o.importance} for o in s.scalars(select(ObjectEntity).where(ObjectEntity.project_id==project_id, ObjectEntity.archived_at.is_(None)))]

    created_or_existing = []
    for c in chars:
        spec = _build_character_spec(c, style)
        prompt = _default_prompt_for_spec("CHARACTER", spec, style)
        row = _ensure_spec(project_id, entity_type="CHARACTER", entity_id=c.get("id"), name=c.get("name") or "Unnamed character", description=spec.get("canonical_description",""), spec=spec, prompt=prompt, style_bible_id=(style or {}).get("id"))
        created_or_existing.append(row.id)
    for l in locs:
        spec = _build_location_spec(l, style)
        prompt = _default_prompt_for_spec("LOCATION", spec, style)
        row = _ensure_spec(project_id, entity_type="LOCATION", entity_id=l.get("id"), name=l.get("name") or "Unnamed location", description=spec.get("canonical_description",""), spec=spec, prompt=prompt, style_bible_id=(style or {}).get("id"))
        created_or_existing.append(row.id)
    for o in objs:
        spec = _build_object_spec(o, style)
        prompt = _default_prompt_for_spec("OBJECT", spec, style)
        row = _ensure_spec(project_id, entity_type="OBJECT", entity_id=o.get("id"), name=o.get("name") or "Unnamed object", description=spec.get("canonical_description",""), spec=spec, prompt=prompt, style_bible_id=(style or {}).get("id"))
        created_or_existing.append(row.id)

    # map production requirements to dependencies
    reqs = (prod or {}).get("production_asset_requirements") or []
    with Session.begin() as s:
        for req in reqs:
            et = (req.get("asset_type") or "").upper()
            eid = req.get("entity_id")
            if et not in ("CHARACTER","LOCATION","OBJECT"):
                continue
            spec = s.scalar(select(AssetSpecification).where(AssetSpecification.project_id==project_id, AssetSpecification.canonical_entity_type==et, AssetSpecification.canonical_entity_id==eid))
            if not spec:
                continue
            for sid in (req.get("required_for_scene_ids") or []):
                exists = s.scalar(select(AssetDependency.id).where(AssetDependency.project_id==project_id, AssetDependency.spec_id==spec.id, AssetDependency.scene_id==sid, AssetDependency.relation_type=="required_by_scene"))
                if not exists:
                    s.add(AssetDependency(project_id=project_id, spec_id=spec.id, scene_id=sid, relation_type="required_by_scene", notes=req.get("notes","")))
            for sid in (req.get("required_for_shot_ids") or []):
                exists = s.scalar(select(AssetDependency.id).where(AssetDependency.project_id==project_id, AssetDependency.spec_id==spec.id, AssetDependency.shot_id==sid, AssetDependency.relation_type=="required_by_shot"))
                if not exists:
                    s.add(AssetDependency(project_id=project_id, spec_id=spec.id, shot_id=sid, relation_type="required_by_shot", notes=req.get("notes","")))

    return {"ok": True, "spec_count": len(created_or_existing), "spec_ids": created_or_existing}

@router.get("/api/v1/projects/{project_id}/asset-specs")
def list_asset_specs(project_id: str, entity_type: str | None = None):
    _project(project_id)
    with Session() as s:
        stmt = select(AssetSpecification).where(AssetSpecification.project_id == project_id)
        if entity_type:
            stmt = stmt.where(AssetSpecification.canonical_entity_type == entity_type.upper())
        rows = list(s.scalars(stmt.order_by(AssetSpecification.canonical_entity_type, AssetSpecification.name)))
        return [_spec_dict(r) for r in rows]

@router.put("/api/v1/asset-specs/{spec_id}")
def update_asset_spec(spec_id: str, data: AssetSpecIn):
    with Session.begin() as s:
        row = s.get(AssetSpecification, spec_id)
        if not row:
            raise HTTPException(404, "Asset spec not found")
        row.name = data.name
        row.description = data.description
        row.spec_json = _jd(data.spec)
        row.reference_prompt = data.reference_prompt
        row.negative_prompt = data.negative_prompt
        row.generation_settings_json = _jd(data.generation_settings)
        row.preferred_provider = data.preferred_provider
        row.preferred_model = data.preferred_model
        row.preferred_workflow = data.preferred_workflow
        row.style_bible_id = data.style_bible_id
        row.version += 1
        row.updated_at = utcnow()
        return _spec_dict(row)


# -----------------------------
# API: Generation jobs
# -----------------------------

def _asset_image_to_card(img: AssetImage, checks: list[AssetQualityCheck] | None = None) -> dict[str, Any]:
    d = _image_dict(img)
    if checks is not None:
        d["quality_checks"] = [{"check_name": c.check_name, "status": c.status, "severity": c.severity, "message": c.message, "details": _j(c.details_json, {})} for c in checks]
        d["quality_summary"] = {
            "passed": sum(1 for c in checks if c.status == "PASSED"),
            "warnings": sum(1 for c in checks if c.status == "WARNING"),
            "failed": sum(1 for c in checks if c.status == "FAILED"),
            "manual_review": sum(1 for c in checks if c.status == "MANUAL_REVIEW"),
        }
    return d

@router.post("/api/v1/projects/{project_id}/asset-generation-jobs")
def create_generation_job(project_id: str, data: GenerateAssetIn):
    _project(project_id)
    spec = None
    with Session.begin() as s:
        if data.spec_id:
            spec = s.get(AssetSpecification, data.spec_id)
            if not spec or spec.project_id != project_id:
                raise HTTPException(404, "Asset spec not found for project")
        # duplicate prevention: same spec+type+prompt+model+workflow queued/running
        stmt = select(AssetGenerationJob).where(
            AssetGenerationJob.project_id == project_id,
            AssetGenerationJob.status.in_(["PENDING","QUEUED","INITIALIZING","RUNNING"]),
        )
        if data.spec_id:
            stmt = stmt.where(AssetGenerationJob.spec_id == data.spec_id)
        if data.asset_type:
            stmt = stmt.where(AssetGenerationJob.asset_type == data.asset_type)
        dup = s.scalar(stmt)
        if dup and (dup.prompt == (data.prompt or (spec.reference_prompt if spec else ""))):
            return {"job": _job_dict(dup), "deduped": True, "message": "An identical job is already active."}

        prompt = data.prompt or (spec.reference_prompt if spec else "")
        negative = data.negative_prompt or (spec.negative_prompt if spec else "")
        model = data.model or (spec.preferred_model if spec else "")
        workflow = data.workflow or (spec.preferred_workflow if spec else "")
        entity_type = data.canonical_entity_type or (spec.canonical_entity_type if spec else "STYLE")
        entity_id = data.canonical_entity_id or (spec.canonical_entity_id if spec else None)
        name = data.name or (f"{spec.name} - {data.asset_type}" if spec else f"{data.asset_category} {data.asset_type}")
        job = AssetGenerationJob(
            project_id=project_id,
            spec_id=data.spec_id,
            canonical_entity_id=entity_id,
            asset_category=data.asset_category,
            asset_type=data.asset_type,
            generation_type=data.generation_type,
            provider=data.provider or "comfyui",
            model=model,
            workflow=workflow,
            prompt=prompt,
            negative_prompt=negative,
            input_reference_images_json=_jd(data.input_reference_images),
            generation_settings_json=_jd(data.generation_settings),
            seed=data.seed,
            status="QUEUED",
            progress=0.0,
            progress_message="Queued",
        )
        # store canonical entity type in metadata? we have column? no - but have category; keep entity type via spec. also add to settings metadata
        s.add(job)
        s.flush()
        # stash name/entity_type in generation_settings metadata for runner
        settings = dict(data.generation_settings or {})
        settings.setdefault("_name", name)
        settings.setdefault("_canonical_entity_type", entity_type)
        job.generation_settings_json = _jd(settings)
        job_id = job.id
        job_out = _job_dict(job)
    _ensure_worker()
    return {"job": job_out, "deduped": False}

@router.get("/api/v1/projects/{project_id}/asset-generation-jobs")
def list_generation_jobs(project_id: str, status: str | None = None):
    _project(project_id)
    with Session() as s:
        stmt = select(AssetGenerationJob).where(AssetGenerationJob.project_id == project_id)
        if status:
            stmt = stmt.where(AssetGenerationJob.status == status.upper())
        rows = list(s.scalars(stmt.order_by(AssetGenerationJob.created_at.desc()).limit(200)))
        return [_job_dict(r) for r in rows]

@router.get("/api/v1/asset-generation-jobs/{job_id}")
def get_generation_job(job_id: str):
    with Session() as s:
        row = s.get(AssetGenerationJob, job_id)
        if not row:
            raise HTTPException(404, "Job not found")
        return _job_dict(row)

@router.post("/api/v1/asset-generation-jobs/{job_id}/cancel")
def cancel_generation_job(job_id: str):
    with Session.begin() as s:
        row = s.get(AssetGenerationJob, job_id)
        if not row:
            raise HTTPException(404, "Job not found")
        if row.status in ("PENDING","QUEUED","INITIALIZING","RUNNING"):
            row.status = "CANCELLED"
            row.completed_at = utcnow()
            row.progress_message = "Cancelled by user"
            row.updated_at = utcnow()
    return get_generation_job(job_id)

@router.post("/api/v1/asset-generation-jobs/{job_id}/retry")
def retry_generation_job(job_id: str):
    with Session() as s:
        row = s.get(AssetGenerationJob, job_id)
        if not row:
            raise HTTPException(404, "Job not found")
        if row.status not in ("FAILED","CANCELLED"):
            raise HTTPException(409, "Only failed or cancelled jobs can be retried")
        data = GenerateAssetIn(
            spec_id=row.spec_id,
            canonical_entity_id=row.canonical_entity_id,
            asset_category=row.asset_category,
            asset_type=row.asset_type,
            generation_type=row.generation_type,
            prompt=row.prompt,
            negative_prompt=row.negative_prompt,
            provider=row.provider,
            model=row.model,
            workflow=row.workflow,
            input_reference_images=_j(row.input_reference_images_json, []),
            generation_settings=_j(row.generation_settings_json, {}),
            seed=row.seed,
        )
    return create_generation_job(row.project_id, data)


# -----------------------------
# API: Asset images / review / approval
# -----------------------------

from fastapi.responses import FileResponse

@router.get("/api/v1/projects/{project_id}/asset-images")
def list_asset_images(project_id: str, asset_category: str | None = None, entity_id: str | None = None, spec_id: str | None = None, include_archived: bool = False):
    _project(project_id)
    with Session() as s:
        stmt = select(AssetImage).where(AssetImage.project_id == project_id)
        if asset_category:
            stmt = stmt.where(AssetImage.asset_category == asset_category)
        if entity_id:
            stmt = stmt.where(AssetImage.canonical_entity_id == entity_id)
        if spec_id:
            stmt = stmt.where(AssetImage.spec_id == spec_id)
        if not include_archived:
            stmt = stmt.where(AssetImage.reuse_status != "ARCHIVED")
        rows = list(s.scalars(stmt.order_by(AssetImage.created_at.desc()).limit(500)))
        result = []
        for img in rows:
            checks = list(s.scalars(select(AssetQualityCheck).where(AssetQualityCheck.asset_image_id == img.id)))
            result.append(_asset_image_to_card(img, checks))
        return result

@router.get("/api/v1/asset-images/{image_id}")
def get_asset_image(image_id: str):
    with Session() as s:
        img = s.get(AssetImage, image_id)
        if not img:
            raise HTTPException(404, "Asset image not found")
        checks = list(s.scalars(select(AssetQualityCheck).where(AssetQualityCheck.asset_image_id == img.id)))
        approvals = list(s.scalars(select(AssetApproval).where(AssetApproval.asset_image_id == image_id).order_by(AssetApproval.created_at.desc())))
        d = _asset_image_to_card(img, checks)
        d["approvals"] = [{"id":a.id,"action":a.action,"notes":a.notes,"actor":a.actor,"created_at":a.created_at.isoformat()} for a in approvals]
        return d

def _serve_project_file(project_id: str, file_path: str):
    p = Path(file_path)
    if not p.exists() or not p.is_file():
        raise HTTPException(404, "File not found")
    project_root = _project_path(project_id).resolve()
    resolved = p.resolve()
    if project_root not in resolved.parents and resolved != project_root:
        raise HTTPException(403, "Access denied")
    return FileResponse(str(resolved))

@router.get("/api/v1/asset-images/{image_id}/file")
def get_asset_image_file(image_id: str):
    with Session() as s:
        img = s.get(AssetImage, image_id)
        if not img:
            raise HTTPException(404, "Asset image not found")
        return _serve_project_file(img.project_id, img.file_path)

@router.get("/api/v1/asset-images/{image_id}/thumbnail")
def get_asset_image_thumbnail(image_id: str):
    with Session() as s:
        img = s.get(AssetImage, image_id)
        if not img:
            raise HTTPException(404, "Asset image not found")
        path = img.thumbnail_path or img.file_path
        return _serve_project_file(img.project_id, path)

@router.post("/api/v1/asset-images/{image_id}/approve")
def approve_asset_image(image_id: str, data: ApproveImageIn):
    with Session.begin() as s:
        img = s.get(AssetImage, image_id)
        if not img:
            raise HTTPException(404, "Asset image not found")
        # validation before approval
        if data.status == "APPROVED":
            p = Path(img.file_path)
            if not p.exists():
                raise HTTPException(409, "Cannot approve: file is missing on disk.")
            checks = list(s.scalars(select(AssetQualityCheck).where(AssetQualityCheck.asset_image_id == img.id)))
            failed = [c for c in checks if c.status == "FAILED"]
            if failed:
                raise HTTPException(409, {"message": "Cannot approve: failed quality checks must be resolved.", "failed_checks": [{"check_name": c.check_name, "message": c.message} for c in failed]})
            # ensure minimal metadata
            if img.canonical_entity_type in ("CHARACTER","LOCATION","OBJECT") and not img.canonical_entity_id:
                raise HTTPException(409, "Cannot approve: canonical entity association is missing.")
        img.approval_status = data.status
        img.updated_at = utcnow()
        s.add(AssetApproval(project_id=img.project_id, asset_image_id=img.id, spec_id=img.spec_id, action=data.status, notes=data.notes))
        if data.set_as_master and data.status == "APPROVED":
            # unset other masters for same spec
            if img.spec_id:
                others = list(s.scalars(select(AssetImage).where(AssetImage.spec_id == img.spec_id, AssetImage.id != img.id, AssetImage.is_master == True)))
                for o in others:
                    o.is_master = False
                    o.updated_at = utcnow()
                spec = s.get(AssetSpecification, img.spec_id)
                if spec:
                    spec.master_image_id = img.id
                    spec.updated_at = utcnow()
            img.is_master = True
            s.add(AssetApproval(project_id=img.project_id, asset_image_id=img.id, spec_id=img.spec_id, action="SET_MASTER", notes=data.notes))
        img_id = img.id
    return get_asset_image(img_id)

@router.post("/api/v1/asset-images/{image_id}/set-master")
def set_master_asset_image(image_id: str):
    return approve_asset_image(image_id, ApproveImageIn(status="APPROVED", notes="Set as master reference", set_as_master=True))

@router.post("/api/v1/asset-images/{image_id}/archive")
def archive_asset_image(image_id: str):
    with Session.begin() as s:
        img = s.get(AssetImage, image_id)
        if not img:
            raise HTTPException(404, "Asset image not found")
        if img.is_master:
            raise HTTPException(409, "Cannot archive the current master reference. Set another master first.")
        img.reuse_status = "ARCHIVED"
        img.updated_at = utcnow()
        s.add(AssetApproval(project_id=img.project_id, asset_image_id=img.id, spec_id=img.spec_id, action="ARCHIVED", notes=""))
        return _image_dict(img)

@router.post("/api/v1/asset-images/{image_id}/unarchive")
def unarchive_asset_image(image_id: str):
    with Session.begin() as s:
        img = s.get(AssetImage, image_id)
        if not img:
            raise HTTPException(404, "Asset image not found")
        img.reuse_status = "ACTIVE"
        img.updated_at = utcnow()
        return _image_dict(img)

@router.get("/api/v1/asset-images/{image_id}/quality-checks")
def get_asset_quality_checks(image_id: str):
    with Session() as s:
        img = s.get(AssetImage, image_id)
        if not img:
            raise HTTPException(404, "Asset image not found")
        checks = list(s.scalars(select(AssetQualityCheck).where(AssetQualityCheck.asset_image_id == image_id)))
        return [{"check_name": c.check_name, "status": c.status, "severity": c.severity, "message": c.message, "details": _j(c.details_json, {})} for c in checks]

@router.post("/api/v1/asset-images/{image_id}/quality-checks/run")
def rerun_asset_quality_checks(image_id: str):
    with Session() as s:
        img = s.get(AssetImage, image_id)
        if not img:
            raise HTTPException(404, "Asset image not found")
        project_id = img.project_id
    # run outside tx for file reads, then store
    with Session() as s:
        img = s.get(AssetImage, image_id)
        checks = _run_quality_checks(project_id, img)  # type: ignore
    _store_quality_checks(project_id, image_id, checks)
    return get_asset_quality_checks(image_id)

# -----------------------------
# API: Overview / dependencies / spec detail
# -----------------------------

@router.get("/api/v1/projects/{project_id}/asset-studio/overview")
def asset_studio_overview(project_id: str):
    _project(project_id)
    with Session() as s:
        specs = list(s.scalars(select(AssetSpecification).where(AssetSpecification.project_id == project_id)))
        images = list(s.scalars(select(AssetImage).where(AssetImage.project_id == project_id)))
        jobs = list(s.scalars(select(AssetGenerationJob).where(AssetGenerationJob.project_id == project_id)))
        active_images = [i for i in images if i.reuse_status != "ARCHIVED"]
        by_cat = {}
        for sp in specs:
            by_cat.setdefault(sp.canonical_entity_type, {"specs":0,"approved_specs":0,"master_images":0})
            by_cat[sp.canonical_entity_type]["specs"] += 1
            if sp.approval_status == "APPROVED": by_cat[sp.canonical_entity_type]["approved_specs"] += 1
            if sp.master_image_id: by_cat[sp.canonical_entity_type]["master_images"] += 1
        missing_master_specs = [ {"id":sp.id,"name":sp.name,"entity_type":sp.canonical_entity_type,"entity_id":sp.canonical_entity_id} for sp in specs if not sp.master_image_id ]
        return {
            "project_id": project_id,
            "total_specs": len(specs),
            "total_images": len(active_images),
            "approved_images": sum(1 for i in active_images if i.approval_status == "APPROVED"),
            "pending_images": sum(1 for i in active_images if i.approval_status in ("NEEDS_REVIEW","PENDING","DRAFT")),
            "failed_jobs": sum(1 for j in jobs if j.status == "FAILED"),
            "active_jobs": sum(1 for j in jobs if j.status in ("PENDING","QUEUED","INITIALIZING","RUNNING")),
            "missing_master_count": len(missing_master_specs),
            "missing_master_specs": missing_master_specs[:50],
            "by_category": by_cat,
            "recent_jobs": [_job_dict(j) for j in jobs[:10]],
        }

@router.get("/api/v1/projects/{project_id}/asset-dependencies")
def list_asset_dependencies(project_id: str):
    _project(project_id)
    with Session() as s:
        rows = list(s.scalars(select(AssetDependency).where(AssetDependency.project_id == project_id).order_by(AssetDependency.created_at.desc()).limit(1000)))
        return [{
            "id": r.id, "spec_id": r.spec_id, "asset_image_id": r.asset_image_id,
            "depends_on_spec_id": r.depends_on_spec_id, "depends_on_image_id": r.depends_on_image_id,
            "scene_id": r.scene_id, "shot_id": r.shot_id, "relation_type": r.relation_type, "notes": r.notes,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        } for r in rows]

@router.get("/api/v1/asset-specs/{spec_id}")
def get_asset_spec(spec_id: str):
    with Session() as s:
        spec = s.get(AssetSpecification, spec_id)
        if not spec:
            raise HTTPException(404, "Asset spec not found")
        images = list(s.scalars(select(AssetImage).where(AssetImage.spec_id == spec_id).order_by(AssetImage.created_at.desc())))
        deps = list(s.scalars(select(AssetDependency).where(AssetDependency.spec_id == spec_id)))
        d = _spec_dict(spec)
        d["images"] = [_image_dict(i) for i in images]
        d["dependencies"] = [{"id":x.id,"scene_id":x.scene_id,"shot_id":x.shot_id,"relation_type":x.relation_type,"notes":x.notes} for x in deps]
        return d

@router.post("/api/v1/asset-specs/{spec_id}/generate")
def generate_from_spec(spec_id: str, body: dict[str, Any] = None):
    body = body or {}
    with Session() as s:
        spec = s.get(AssetSpecification, spec_id)
        if not spec:
            raise HTTPException(404, "Asset spec not found")
        project_id = spec.project_id
    payload = GenerateAssetIn(
        spec_id=spec_id,
        asset_category=body.get("asset_category") or ("character" if spec.canonical_entity_type=="CHARACTER" else "location" if spec.canonical_entity_type=="LOCATION" else "object"),
        asset_type=body.get("asset_type", "master"),
        prompt=body.get("prompt") or spec.reference_prompt,
        negative_prompt=body.get("negative_prompt") or spec.negative_prompt,
        provider=body.get("provider") or spec.preferred_provider or "comfyui",
        model=body.get("model") or spec.preferred_model,
        workflow=body.get("workflow") or spec.preferred_workflow,
        generation_type=body.get("generation_type", "text_to_image"),
        input_reference_images=body.get("input_reference_images") or [],
        generation_settings=body.get("generation_settings") or _j(spec.generation_settings_json, {}),
        seed=body.get("seed"),
        name=body.get("name") or f"{spec.name} - {body.get('asset_type','master')}",
    )
    return create_generation_job(project_id, payload)


