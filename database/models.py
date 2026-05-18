from sqlalchemy import Column, String, Float, DateTime, Text, TypeDecorator
from sqlalchemy.orm import DeclarativeBase, validates
from datetime import datetime
from typing import Any

class Base(DeclarativeBase):
    pass

class SmartDateTime(TypeDecorator):
    """
    Handles automatic string to datetime conversion.
    """
    impl = DateTime
    cache_ok = True

    def process_bind_param(self, value: Any, dialect: Any) -> Any:
        if isinstance(value, str):
            val = value.strip()
            if val in ("", "None", "null", "NULL"):
                return None
            try:
                # Common formats
                for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
                    try:
                        return datetime.strptime(val, fmt)
                    except ValueError:
                        continue
            except Exception:
                return None
        return value

class TrafficIncident(Base):
    __tablename__ = "traffic_incidents"

    incident_number = Column(String, primary_key=True, index=True)
    timestamp = Column(DateTime, index=True)
    location_latitude = Column(Float)
    location_longitude = Column(Float)
    location_cn = Column(String, nullable=True)
    location_en = Column(String, nullable=True)
    direction_cn = Column(String, nullable=True)
    direction_en = Column(String, nullable=True)
    near_landmark_cn = Column(String, nullable=True)
    near_landmark_en = Column(String, nullable=True)
    content_cn = Column(Text, nullable=True)
    content_en = Column(Text, nullable=True)
    severity = Column(String, nullable=True)
    cctv_link = Column(String, nullable=True)
    analyze_sentence_cn = Column(Text, nullable=True)
    analyze_sentence_en = Column(Text, nullable=True)
    prediction_time = Column(String, nullable=True)
    is_closed = Column(SmartDateTime, nullable=True)

    @validates('timestamp', 'is_closed')
    def validate_datetime(self, key, value):
        if isinstance(value, str):
            val = value.strip()
            if val in ("", "None", "null", "NULL"):
                return None
            # Support ISO format and common formats
            for fmt in ("%Y-%m-%dT%H:%M:%S.%fZ", "%Y-%m-%dT%H:%M:%S.%f", "%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
                try:
                    return datetime.strptime(val, fmt)
                except ValueError:
                    continue
            return None
        return value

    def __repr__(self):
        return f"<Traffic {self.incident_number} - {self.location_cn}>"
