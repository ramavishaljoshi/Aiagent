from pydantic import BaseModel, EmailStr, field_validator
from typing import List, Optional, Dict, Any
from datetime import datetime
from enum import Enum

class ToneType(str, Enum):
    casual = "casual"
    professional = "professional"
    formal = "formal"

class LengthType(str, Enum):
    short = "short"
    medium = "medium"
    long = "long"

class ProposalStatus(str, Enum):
    draft = "draft"
    sent = "sent"
    won = "won"
    lost = "lost"

# User Schemas
class UserBase(BaseModel):
    email: EmailStr
    full_name: str
    location: Optional[str] = None
    experience_years: Optional[int] = None
    hourly_rate_min: Optional[int] = None
    hourly_rate_max: Optional[int] = None
    bio: Optional[str] = None
    avatar_url: Optional[str] = None

class UserCreate(UserBase):
    password: str

class UserUpdate(BaseModel):
    full_name: Optional[str] = None
    location: Optional[str] = None
    experience_years: Optional[int] = None
    hourly_rate_min: Optional[int] = None
    hourly_rate_max: Optional[int] = None
    bio: Optional[str] = None
    avatar_url: Optional[str] = None

class UserResponse(UserBase):
    id: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

# Skill Schemas
class SkillBase(BaseModel):
    name: str
    proficiency_level: str  # Changed to string to match frontend
    projects_completed: int = 0
    category: Optional[str] = None
    is_enabled: bool = True

    @field_validator('proficiency_level')
    def validate_proficiency(cls, v):
        allowed_levels = ['Beginner', 'Intermediate', 'Advanced', 'Expert']
        if v not in allowed_levels:
            raise ValueError(f'Proficiency level must be one of: {allowed_levels}')
        return v

class SkillCreate(SkillBase):
    pass

class SkillUpdate(BaseModel):
    name: Optional[str] = None
    proficiency_level: Optional[str] = None  # Changed to string
    projects_completed: Optional[int] = None
    category: Optional[str] = None
    is_enabled: Optional[bool] = None

class SkillResponse(SkillBase):
    id: str
    user_id: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

# Portfolio Schemas
class PortfolioItemBase(BaseModel):
    title: str
    description: str
    technologies: List[str]
    project_url: str  # Changed from live_url to match frontend
    github_url: Optional[str] = None  # Added to match frontend
    image_url: Optional[str] = None   # Added to match frontend
    duration: Optional[str] = None
    client_name: Optional[str] = None
    status: Optional[str] = "Completed"  # Added to match frontend
    is_featured: bool = False
    
    # Optional fields for future use
    results: Optional[str] = None
    budget_range: Optional[str] = None
    client_rating: Optional[int] = None
    testimonial: Optional[str] = None
    media_urls: List[str] = []

    @field_validator('client_rating')
    def validate_rating(cls, v):
        if v is not None and not 1 <= v <= 5:
            raise ValueError('Client rating must be between 1 and 5')
        return v

class PortfolioItemCreate(PortfolioItemBase):
    pass

class PortfolioItemUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    technologies: Optional[List[str]] = None
    project_url: Optional[str] = None  # Changed from live_url
    github_url: Optional[str] = None   # Added
    image_url: Optional[str] = None    # Added
    duration: Optional[str] = None
    client_name: Optional[str] = None
    status: Optional[str] = None       # Added
    is_featured: Optional[bool] = None
    
    # Optional fields for future use
    results: Optional[str] = None
    budget_range: Optional[str] = None
    client_rating: Optional[int] = None
    testimonial: Optional[str] = None
    media_urls: Optional[List[str]] = None

class PortfolioItemResponse(PortfolioItemBase):
    id: str
    user_id: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

# Proposal Schemas
class ProposalGenerateRequest(BaseModel):
    job_description: str
    tone: ToneType = ToneType.professional
    length: LengthType = LengthType.medium
    include_portfolio: bool = True
    include_testimonials: bool = True
    custom_instructions: Optional[str] = None

class ProposalBase(BaseModel):
    job_title: str
    job_description: str
    generated_proposal: str
    tone: ToneType
    proposal_length: LengthType
    client_budget: Optional[str] = None
    project_timeline: Optional[str] = None
    status: ProposalStatus = ProposalStatus.draft
    skills_used: List[str] = []
    portfolio_items_used: List[str] = []

class ProposalCreate(ProposalBase):
    pass

class ProposalUpdate(BaseModel):
    job_title: Optional[str] = None
    job_description: Optional[str] = None
    generated_proposal: Optional[str] = None
    tone: Optional[ToneType] = None
    proposal_length: Optional[LengthType] = None
    client_budget: Optional[str] = None
    project_timeline: Optional[str] = None
    status: Optional[ProposalStatus] = None
    skills_used: Optional[List[str]] = None
    portfolio_items_used: Optional[List[str]] = None

class ProposalResponse(ProposalBase):
    id: str
    user_id: str
    success_rate: Optional[float] = None
    sent_at: Optional[datetime] = None
    response_received_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

# Job Analysis Schemas
class JobAnalysisRequest(BaseModel):
    job_description: str

class JobAnalysisResponse(BaseModel):
    title: str
    required_skills: List[str]
    technologies: List[str]
    budget: Optional[str] = None
    timeline: Optional[str] = None
    client_experience: str
    urgency_level: str
    project_type: str
    complexity_score: int
    skill_matches: List[Dict[str, Any]]

# Authentication Schemas
class Token(BaseModel):
    access_token: str
    token_type: str

class TokenData(BaseModel):
    email: Optional[str] = None

class LoginRequest(BaseModel):
    email: EmailStr
    password: str

# Analytics Schemas
class AnalyticsResponse(BaseModel):
    total_proposals: int
    success_rate: float
    average_response_time: str
    top_performing_skills: List[str]
    monthly_revenue: Optional[float] = None
    proposal_trends: Dict[str, Any]

# LLM Configuration Schema
class LLMConfig(BaseModel):
    provider: str
    model: str
    api_key: Optional[str] = None
    temperature: float = 0.7
    max_tokens: int = 1500

# File Upload Schema
class FileUploadResponse(BaseModel):
    filename: str
    file_url: str
    file_size: int
    content_type: str