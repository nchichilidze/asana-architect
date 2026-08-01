from __future__ import annotations

from sqlalchemy import ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy.types import JSON


class Base(DeclarativeBase):
    pass


class Pose(Base):
    __tablename__ = "poses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    slug: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    tags: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    difficulty: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    default_hold_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=60)

    outgoing_transitions: Mapped[list[Transition]] = relationship(
        "Transition",
        foreign_keys="Transition.from_pose_id",
        back_populates="from_pose",
    )
    incoming_transitions: Mapped[list[Transition]] = relationship(
        "Transition",
        foreign_keys="Transition.to_pose_id",
        back_populates="to_pose",
    )

    def __repr__(self) -> str:
        return f"Pose(slug={self.slug!r}, name={self.name!r})"


class Transition(Base):
    __tablename__ = "transitions"
    __table_args__ = (UniqueConstraint("from_pose_id", "to_pose_id", name="uq_transition_edge"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    from_pose_id: Mapped[int] = mapped_column(ForeignKey("poses.id"), nullable=False)
    to_pose_id: Mapped[int] = mapped_column(ForeignKey("poses.id"), nullable=False)

    from_pose: Mapped[Pose] = relationship(
        "Pose",
        foreign_keys=[from_pose_id],
        back_populates="outgoing_transitions",
    )
    to_pose: Mapped[Pose] = relationship(
        "Pose",
        foreign_keys=[to_pose_id],
        back_populates="incoming_transitions",
    )

    def __repr__(self) -> str:
        return f"Transition(from_pose_id={self.from_pose_id}, to_pose_id={self.to_pose_id})"
