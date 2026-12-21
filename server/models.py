"""
Playtest telemetry + optional cloud saves.

NOTE: these tables intentionally do NOT mirror the game state field-for-field.
The game's source of truth is the state dict inside the Ren'Py save. Duplicating
every meter as a column would mean a migration every time Member 1 adds one.
So state is stored as JSON, and only the fields we want to QUERY get columns.
"""
from sqlalchemy import Column, Integer, String, Boolean, DateTime, JSON, ForeignKey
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
    """Only needed if you ship a web build. Ignore otherwise."""
    __tablename__ = "cloud_saves"
    id = Column(Integer, primary_key=True, index=True)
    player_key = Column(String, index=True)
    slot = Column(String, default="auto")
    game_state = Column(JSON, default=dict)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
