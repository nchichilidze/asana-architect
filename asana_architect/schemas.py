from __future__ import annotations

from pydantic import BaseModel, Field, field_validator

ALLOWED_FOCUS_TAGS = frozenset(
    {
        "backbend",
        "balance",
        "hip_opener",
        "twist",
        "forward_fold",
        "restorative",
        "core",
        "strength",
        "standing",
        "seated",
        "warmup",
        "inversion",
        "centering",
    }
)


class FlowStep(BaseModel):
    slug: str
    hold_seconds: int = Field(gt=0)


class FlowIntent(BaseModel):
    target_duration_minutes: int = Field(gt=0)
    focus_tags: list[str] = Field(default_factory=list)
    difficulty_max: int = Field(default=3, ge=1, le=5)
    include_warmup: bool = True
    include_cooldown: bool = True

    @field_validator("focus_tags")
    @classmethod
    def normalize_focus_tags(cls, tags: list[str]) -> list[str]:
        cleaned: list[str] = []
        for tag in tags:
            normalized = tag.strip().lower().replace(" ", "_").replace("-", "_")
            aliases = {
                "hips": "hip_opener",
                "hip": "hip_opener",
                "hip_openers": "hip_opener",
                "backbends": "backbend",
                "balancing": "balance",
            }
            normalized = aliases.get(normalized, normalized)
            if normalized in ALLOWED_FOCUS_TAGS and normalized not in cleaned:
                cleaned.append(normalized)
        return cleaned
