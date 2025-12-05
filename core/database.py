"""
SQLite database for tracking job applications
"""
from datetime import datetime, date
from sqlalchemy import create_engine, Column, Integer, String, DateTime, Date, Boolean
from sqlalchemy.orm import declarative_base, sessionmaker
from config import settings

# Database setup
engine = create_engine(f"sqlite:///{settings.DB_PATH}", echo=False)
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()


class JobApplication(Base):
    """Track every job we apply to"""
    __tablename__ = "job_applications"
    
    id = Column(Integer, primary_key=True)
    platform = Column(String, nullable=False)  # linkedin, indeed
    job_id = Column(String, nullable=False)    # Platform's job ID
    job_title = Column(String)
    company = Column(String)
    location = Column(String)
    job_url = Column(String)
    status = Column(String, default="applied")  # applied, failed, skipped
    applied_at = Column(DateTime, default=datetime.utcnow)
    error_message = Column(String, nullable=True)


class DailyStats(Base):
    """Track daily application counts"""
    __tablename__ = "daily_stats"
    
    id = Column(Integer, primary_key=True)
    date = Column(Date, default=date.today)
    platform = Column(String, nullable=False)
    applied_count = Column(Integer, default=0)
    failed_count = Column(Integer, default=0)


# Create tables
Base.metadata.create_all(engine)


class Database:
    """Database operations for job tracking"""
    
    def __init__(self):
        self.session = SessionLocal()
    
    def job_already_applied(self, platform: str, job_id: str) -> bool:
        """Check if we already applied to this job"""
        existing = self.session.query(JobApplication).filter_by(
            platform=platform,
            job_id=job_id
        ).first()
        return existing is not None
    
    def already_applied_to_company_title(self, company: str, title: str) -> bool:
        """Check if we already applied to EXACT same company + title"""
        if not company or not title:
            return False
        
        # Need BOTH company AND title to match exactly (not just title alone)
        company_lower = company.lower().strip()
        title_lower = title.lower().strip()
        
        # Only match if BOTH company name AND job title are very similar
        existing = self.session.query(JobApplication).filter(
            JobApplication.company.ilike(company_lower),  # Exact company match
            JobApplication.job_title.ilike(title_lower),   # Exact title match
            JobApplication.status.in_(["applied", "saved"])
        ).first()
        
        return existing is not None
    
    def save_application(self, platform: str, job_id: str, job_title: str,
                         company: str, location: str, job_url: str,
                         status: str = "applied", error: str = None):
        """Save a job application record"""
        app = JobApplication(
            platform=platform,
            job_id=job_id,
            job_title=job_title,
            company=company,
            location=location,
            job_url=job_url,
            status=status,
            error_message=error
        )
        self.session.add(app)
        self.session.commit()
        return app
    
    def get_today_count(self, platform: str) -> int:
        """Get number of applications today for a platform"""
        today = date.today()
        count = self.session.query(JobApplication).filter(
            JobApplication.platform == platform,
            JobApplication.status == "applied",
            JobApplication.applied_at >= datetime.combine(today, datetime.min.time())
        ).count()
        return count
    
    def can_apply_today(self, platform: str) -> bool:
        """Check if we're under daily limit"""
        count = self.get_today_count(platform)
        limit = settings.LINKEDIN_DAILY_LIMIT if platform == "linkedin" else settings.INDEED_DAILY_LIMIT
        return count < limit
    
    def get_remaining_today(self, platform: str) -> int:
        """Get remaining applications allowed today"""
        count = self.get_today_count(platform)
        limit = settings.LINKEDIN_DAILY_LIMIT if platform == "linkedin" else settings.INDEED_DAILY_LIMIT
        return max(0, limit - count)
    
    def get_stats(self) -> dict:
        """Get overall statistics"""
        total = self.session.query(JobApplication).count()
        linkedin = self.session.query(JobApplication).filter_by(platform="linkedin").count()
        indeed = self.session.query(JobApplication).filter_by(platform="indeed").count()
        failed = self.session.query(JobApplication).filter_by(status="failed").count()
        
        return {
            "total_applications": total,
            "linkedin": linkedin,
            "indeed": indeed,
            "failed": failed,
            "today_linkedin": self.get_today_count("linkedin"),
            "today_indeed": self.get_today_count("indeed"),
        }
    
    def close(self):
        """Close database session"""
        self.session.close()


# Singleton instance
db = Database()

