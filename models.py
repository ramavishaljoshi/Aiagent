from sqlalchemy import Column, Integer, String, Text, Boolean, ForeignKey, DateTime, JSON, Float
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from datetime import datetime
import uuid

Base = declarative_base()

class User(Base):
    __tablename__ = "users"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()), index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    full_name = Column(String(255), nullable=False)
    location = Column(String(255))
    experience_years = Column(Integer)
    hourly_rate_min = Column(Integer)
    hourly_rate_max = Column(Integer)
    bio = Column(Text)
    avatar_url = Column(String(500))
    
    # Legacy fields for backward compatibility
    name = Column(String, default="Demo User")
    communication_style = Column(String, default="Friendly and professional")
    signature_phrases = Column(Text, default="Let's build something amazing!;Your success is my priority.")
    avoid_phrases = Column(Text, default="I am a bot;Guaranteed results")
    
    # Relationships
    skills = relationship("Skill", back_populates="user", cascade="all, delete-orphan")
    portfolio_items = relationship("PortfolioItem", back_populates="user", cascade="all, delete-orphan")
    proposals = relationship("Proposal", back_populates="user", cascade="all, delete-orphan")
    analytics = relationship("ProposalAnalytics", back_populates="user", cascade="all, delete-orphan")
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class Skill(Base):
    __tablename__ = "skills"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()), index=True)
    user_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    name = Column(String(100), nullable=False)
    proficiency_level = Column(String(50), nullable=False)  # Beginner, Intermediate, Advanced, Expert
    projects_completed = Column(Integer, default=0)
    is_enabled = Column(Boolean, default=True)
    category = Column(String(50))
    
    # Legacy field for backward compatibility
    enabled = Column(Boolean, default=True)
    
    # Relationships
    user = relationship("User", back_populates="skills")
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class PortfolioItem(Base):
    __tablename__ = "portfolio_items"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()), index=True)
    user_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=False)
    technologies = Column(JSON)  # Array of technologies
    project_url = Column(String(500), nullable=False)  # Changed from live_url
    github_url = Column(String(500))  # Added
    image_url = Column(String(500))   # Added
    duration = Column(String(50))
    client_name = Column(String(255))
    status = Column(String(50), default="Completed")  # Added
    is_featured = Column(Boolean, default=False)
    
    # Optional fields for future use
    results = Column(Text)  # Made optional
    budget_range = Column(String(50))
    client_rating = Column(Integer)  # 1-5 stars
    testimonial = Column(Text)
    media_urls = Column(JSON)  # Array of image/video URLs
    
    # Legacy fields for backward compatibility
    live_url = Column(String(500))  # Keep for backward compatibility
    link = Column(String)
    
    # Relationships
    user = relationship("User", back_populates="portfolio_items")
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class Proposal(Base):
    __tablename__ = "proposals"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()), index=True)
    user_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    job_title = Column(String(255), nullable=False)
    job_description = Column(Text, nullable=False)
    generated_proposal = Column(Text, nullable=False)
    skills_used = Column(JSON)  # Array of skill IDs used
    portfolio_items_used = Column(JSON)  # Array of portfolio IDs used
    tone = Column(String(50), default="professional")
    proposal_length = Column(String(20), default="medium")
    success_rate = Column(Float)
    client_budget = Column(String(100))
    project_timeline = Column(String(100))
    status = Column(String(20), default="draft")  # draft, sent, won, lost
    sent_at = Column(DateTime)
    response_received_at = Column(DateTime)
    
    # Legacy field for backward compatibility
    content = Column(Text)
    
    # Relationships
    user = relationship("User", back_populates="proposals")
    analytics = relationship("ProposalAnalytics", back_populates="proposal", cascade="all, delete-orphan")
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class ProposalAnalytics(Base):
    __tablename__ = "proposal_analytics"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()), index=True)
    user_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    proposal_id = Column(String, ForeignKey("proposals.id", ondelete="CASCADE"), nullable=False)
    views_count = Column(Integer, default=0)
    response_time_hours = Column(Integer)
    won = Column(Boolean)
    final_budget = Column(Float)
    feedback_rating = Column(Integer)  # 1-5 stars
    client_feedback = Column(Text)
    
    # Relationships
    user = relationship("User", back_populates="analytics")
    proposal = relationship("Proposal", back_populates="analytics")
    
    created_at = Column(DateTime, default=datetime.utcnow)

class CaseStudy(Base):
    __tablename__ = "case_studies"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()), index=True)
    title = Column(String(200), nullable=False)
    problem = Column(Text, nullable=False)
    solution = Column(Text, nullable=False)
    results = Column(Text, nullable=False)
    technologies = Column(JSON)  # List of technologies
    duration = Column(String(50))
    client_name = Column(String(100))
    testimonial = Column(Text)
    media_urls = Column(JSON)  # List of media URLs
    
    # Legacy fields for backward compatibility
    outcome = Column(Text)
    link = Column(String)
    user_id = Column(String, ForeignKey("users.id"))
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class FAQ(Base):
    __tablename__ = "faqs"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()), index=True)
    question = Column(String(500), nullable=False)
    answer = Column(Text, nullable=False)
    category = Column(String(100), default="general")
    order = Column(Integer, default=0)
    
    # Legacy field for backward compatibility
    user_id = Column(String, ForeignKey("users.id"))
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)