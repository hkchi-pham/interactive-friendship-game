
from sqlalchemy import Column, Integer, String, Boolean, DateTime, JSON, ForeignKey, UniqueConstraint
from sqlalchemy.orm import relationship

from sqlalchemy.sql import func

from server.database import Base


class PlaytestSession(Base):
    __tablename__ = "playtest_sessions"
    id = Column(Integer, primary_key=True, index=True)
    participant_code = Column(String, index=True)   # anonymised, never a real name
    age_band = Column(String, nullable=True)        # e.g. "11-12"
    started_at = Column(DateTime(timezone=True), server_default=func.now())
    notes = Column(String, nullable=True)


class ChoiceLog(Base):
    """One row per choice. This is how you find out what players actually do."""
    __tablename__ = "choice_logs"
    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("playtest_sessions.id"), index=True)
    chapter_id = Column(String, index=True)
    scene_id = Column(String, index=True)
    choice_id = Column(String)
    style = Column(String, index=True)
    seconds_to_decide = Column(Integer, nullable=True)
    logged_at = Column(DateTime(timezone=True), server_default=func.now())


class SessionSnapshot(Base):
    """End-of-chapter state, stored whole as JSON."""
    __tablename__ = "session_snapshots"
    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("playtest_sessions.id"), index=True)
    chapter_id = Column(String)
    goals_met = Column(JSON, default=list)
    game_state = Column(JSON, default=dict)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class CloudSave(Base):
    __tablename__ = "cloud_saves"
    __table_args__ = (UniqueConstraint("user_id", "slot", name="uq_user_slot"),)
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    slot = Column(String, default="auto")
    game_state = Column(JSON, default=dict)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    user = relationship("User", back_populates="saves")

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True, nullable=False)
    password_hash = Column(String, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    saves = relationship("CloudSave", back_populates="user")

class Admin(Base):
    __tablename__ = "admins"
    user_id = Column(Integer, ForeignKey("users.id"), primary_key=True)