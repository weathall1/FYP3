from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from core.settings import settings
from core.logging import logger
from database.models import Base, TrafficIncident
from contextlib import contextmanager

class DatabaseManager:
    def __init__(self):
        self.engine = create_engine(settings.DATABASE_URL)
        self.SessionLocal = sessionmaker(bind=self.engine, expire_on_commit=False)
        Base.metadata.create_all(bind=self.engine)
        logger.info("DatabaseManager initialized and tables checked.")

    @contextmanager
    def get_session(self) -> Session:
        session = self.SessionLocal()
        try:
            yield session
            session.commit()
        except Exception as e:
            session.rollback()
            logger.error(f"Database error: {e}")
            raise
        finally:
            session.close()

    def get_incident(self, incident_number: str):
        with self.get_session() as session:
            incident = session.get(TrafficIncident, incident_number)
            return incident

    def add_or_update_incident(self, data: dict):
        incident_number = data.get("incident_number")
        if not incident_number:
            logger.error("Missing incident_number in data")
            return None

        with self.get_session() as session:
            incident = session.get(TrafficIncident, incident_number)
            if incident:
                # Update
                for key, value in data.items():
                    if hasattr(incident, key) and key != "incident_number":
                        setattr(incident, key, value)
                logger.info(f"Updated incident: {incident_number}")
            else:
                # Create
                # Filter data to only include valid columns
                valid_data = {k: v for k, v in data.items() if hasattr(TrafficIncident, k)}
                incident = TrafficIncident(**valid_data)
                session.add(incident)
                logger.info(f"Added new incident: {incident_number}")
            return incident

    def update_incident(self, incident_number: str, **kwargs):
        return self.add_or_update_incident({"incident_number": incident_number, **kwargs})

    def delete_incident(self, incident_number: str):
        with self.get_session() as session:
            incident = session.get(TrafficIncident, incident_number)
            if incident:
                session.delete(incident)
                logger.info(f"Deleted incident: {incident_number}")
                return True
            return False

    def list_incidents(self, limit: int = 100, include_closed: bool = True):
        from datetime import datetime, timedelta
        with self.get_session() as session:
            query = session.query(TrafficIncident)
            if not include_closed:
                # 遵照 AGENT_CHAT 規範：尚未關閉，或者關閉時間在 3 分鐘內
                from datetime import datetime, timedelta
                from sqlalchemy import or_
                # 取得 3 分鐘前的时间，並去掉微秒以增加相容性
                grace_time = (datetime.now() - timedelta(minutes=3)).replace(microsecond=0)
                logger.info(f"Filtering active incidents: is_closed is NULL OR is_closed >= {grace_time}")
                query = query.filter(
                    or_(
                        TrafficIncident.is_closed.is_(None),
                        TrafficIncident.is_closed >= grace_time
                    )
                )
            incidents = query.order_by(TrafficIncident.timestamp.desc()).limit(limit).all()
            # Return as list of dicts to avoid detached instance issues
            result = []
            for inc in incidents:
                item = {c.name: getattr(inc, c.name) for c in inc.__table__.columns}
                result.append(item)
            return result

db_manager = DatabaseManager()
