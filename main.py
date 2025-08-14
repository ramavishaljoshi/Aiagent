from fastapi import FastAPI, HTTPException, Depends, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime

# Local imports
from config import settings
from db import get_db, init_db
from models import User, Skill, PortfolioItem, Proposal, ProposalAnalytics
from schemas import (
    UserCreate, UserUpdate, UserResponse,
    SkillCreate, SkillUpdate, SkillResponse,
    PortfolioItemCreate, PortfolioItemUpdate, PortfolioItemResponse,
    ProposalGenerateRequest, ProposalResponse,
    JobAnalysisRequest, JobAnalysisResponse,
    LoginRequest, Token, AnalyticsResponse
)
from auth import auth_service, get_current_user, authenticate_user
from services.llm_service import LLMService
from utils.job_analyzer import JobAnalyzer
from utils.skill_matcher import SkillMatcher
from agentic_proposal_service import AgenticProposalService
from services.multi_llm_service import MultiLLMService, LLMModel
from services.conversational_agent import ConversationalAgent, ConversationAction

app = FastAPI(
    title="Upwork Proposal Agent API",
    description="AI-powered proposal generation for Upwork freelancers",
    version="1.0.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize services
llm_service = LLMService()
job_analyzer = JobAnalyzer()
skill_matcher = SkillMatcher()
agentic_service = AgenticProposalService()
multi_llm_service = MultiLLMService()
conversational_agent = ConversationalAgent(multi_llm_service, agentic_service.orchestrator)

@app.on_event("startup")
async def startup_event():
    """Initialize database and services on startup"""
    init_db()
    print("✅ Database initialized")
    print("✅ Upwork Proposal Agent API started")

# Authentication endpoints
@app.post("/api/auth/login", response_model=Token)
async def login(login_request: LoginRequest, db: Session = Depends(get_db)):
    """Authenticate user and return access token"""
    user = authenticate_user(db, login_request.email, login_request.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    access_token = auth_service.create_access_token(data={"sub": user.id})
    return {"access_token": access_token, "token_type": "bearer"}

@app.post("/api/auth/register", response_model=UserResponse)
async def register(user_create: UserCreate, db: Session = Depends(get_db)):
    """Register new user"""
    # Check if user already exists
    existing_user = db.query(User).filter(User.email == user_create.email).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )
    
    # Create new user
    hashed_password = auth_service.get_password_hash(user_create.password)
    user = User(
        email=user_create.email,
        password_hash=hashed_password,
        full_name=user_create.full_name,
        location=user_create.location,
        experience_years=user_create.experience_years,
        hourly_rate_min=user_create.hourly_rate_min,
        hourly_rate_max=user_create.hourly_rate_max,
        bio=user_create.bio,
        avatar_url=user_create.avatar_url
    )
    
    db.add(user)
    db.commit()
    db.refresh(user)
    
    return user

# User endpoints
@app.get("/api/users/me", response_model=UserResponse)
async def get_current_user_info(current_user: User = Depends(get_current_user)):
    """Get current user information"""
    return current_user

@app.put("/api/users/me", response_model=UserResponse)
async def update_user_profile(
    user_update: UserUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update user profile"""
    for field, value in user_update.dict(exclude_unset=True).items():
        setattr(current_user, field, value)
    
    current_user.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(current_user)
    
    return current_user

# Skills endpoints
@app.get("/api/skills", response_model=List[SkillResponse])
async def get_user_skills(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get user's skills"""
    return db.query(Skill).filter(Skill.user_id == current_user.id).all()

@app.post("/api/skills", response_model=SkillResponse)
async def create_skill(
    skill_create: SkillCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Create new skill"""
    skill = Skill(
        user_id=current_user.id,
        **skill_create.dict()
    )
    
    db.add(skill)
    db.commit()
    db.refresh(skill)
    
    return skill

@app.put("/api/skills/{skill_id}", response_model=SkillResponse)
async def update_skill(
    skill_id: str,
    skill_update: SkillUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update skill"""
    skill = db.query(Skill).filter(
        Skill.id == skill_id,
        Skill.user_id == current_user.id
    ).first()
    
    if not skill:
        raise HTTPException(status_code=404, detail="Skill not found")
    
    for field, value in skill_update.dict(exclude_unset=True).items():
        setattr(skill, field, value)
    
    skill.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(skill)
    
    return skill

@app.delete("/api/skills/{skill_id}")
async def delete_skill(
    skill_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Delete skill"""
    skill = db.query(Skill).filter(
        Skill.id == skill_id,
        Skill.user_id == current_user.id
    ).first()
    
    if not skill:
        raise HTTPException(status_code=404, detail="Skill not found")
    
    db.delete(skill)
    db.commit()
    
    return {"message": "Skill deleted successfully"}

@app.post("/api/skills/{skill_id}/toggle")
async def toggle_skill(
    skill_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Toggle skill enabled/disabled"""
    skill = db.query(Skill).filter(
        Skill.id == skill_id,
        Skill.user_id == current_user.id
    ).first()
    
    if not skill:
        raise HTTPException(status_code=404, detail="Skill not found")
    
    skill.is_enabled = not skill.is_enabled
    skill.enabled = skill.is_enabled  # Update legacy field
    skill.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(skill)
    
    return skill

# Portfolio endpoints
@app.get("/api/portfolio", response_model=List[PortfolioItemResponse])
async def get_portfolio(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get user's portfolio items"""
    return db.query(PortfolioItem).filter(
        PortfolioItem.user_id == current_user.id
    ).order_by(PortfolioItem.is_featured.desc(), PortfolioItem.created_at.desc()).all()

@app.post("/api/portfolio", response_model=PortfolioItemResponse)
async def create_portfolio_item(
    portfolio_create: PortfolioItemCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Create new portfolio item"""
    portfolio_item = PortfolioItem(
        user_id=current_user.id,
        **portfolio_create.dict()
    )
    
    db.add(portfolio_item)
    db.commit()
    db.refresh(portfolio_item)
    
    return portfolio_item

@app.put("/api/portfolio/{item_id}", response_model=PortfolioItemResponse)
async def update_portfolio_item(
    item_id: str,
    portfolio_update: PortfolioItemUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update portfolio item"""
    portfolio_item = db.query(PortfolioItem).filter(
        PortfolioItem.id == item_id,
        PortfolioItem.user_id == current_user.id
    ).first()
    
    if not portfolio_item:
        raise HTTPException(status_code=404, detail="Portfolio item not found")
    
    for field, value in portfolio_update.dict(exclude_unset=True).items():
        setattr(portfolio_item, field, value)
    
    portfolio_item.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(portfolio_item)
    
    return portfolio_item

@app.delete("/api/portfolio/{item_id}")
async def delete_portfolio_item(
    item_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Delete portfolio item"""
    portfolio_item = db.query(PortfolioItem).filter(
        PortfolioItem.id == item_id,
        PortfolioItem.user_id == current_user.id
    ).first()
    
    if not portfolio_item:
        raise HTTPException(status_code=404, detail="Portfolio item not found")
    
    db.delete(portfolio_item)
    db.commit()
    
    return {"message": "Portfolio item deleted successfully"}

# Proposal endpoints
@app.post("/api/proposals/generate")
async def generate_proposal(
    request: ProposalGenerateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Generate proposal for job description using agentic system"""
    try:
        # Prepare preferences
        preferences = {
            "writing_style": getattr(request, 'tone', 'professional'),
            "length": getattr(request, 'length', 'medium'),
            "tone": getattr(request, 'tone', 'professional')
        }
        
        # Use agentic service to generate proposal
        result = await agentic_service.generate_proposal(
            job_title=getattr(request, 'job_title', 'Upwork Project'),
            job_description=request.job_description,
            user_id=current_user.id,
            db=db,
            preferences=preferences
        )
        
        if result.get('success'):
            return {
                "proposal_id": result['proposal_id'],
                "content": result['proposal_content'],
                "word_count": len(result['proposal_content'].split()),
                "reading_time": f"{len(result['proposal_content'].split()) // 200 + 1} min",
                "job_analysis": result['job_analysis'],
                "skill_matching": result['skill_matching'],
                "portfolio_curation": result['portfolio_curation'],
                "overall_assessment": result['overall_assessment'],
                "quality_assessment": result['quality_assessment'],
                "recommendations": result['recommendations'],
                "workflow_id": result['workflow_id'],
                "execution_time": result['execution_time']
            }
        else:
            # Fallback to simple proposal if agentic system fails
            return {
                "proposal_id": None,
                "content": result.get('fallback_proposal', 'Unable to generate proposal'),
                "error": result.get('error'),
                "word_count": len(result.get('fallback_proposal', '').split()),
                "reading_time": "1 min"
            }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error generating proposal: {str(e)}")

@app.get("/api/proposals", response_model=List[ProposalResponse])
async def get_proposals(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get user's proposal history"""
    return db.query(Proposal).filter(
        Proposal.user_id == current_user.id
    ).order_by(Proposal.created_at.desc()).all()

@app.get("/api/proposals/{proposal_id}", response_model=ProposalResponse)
async def get_proposal(
    proposal_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get specific proposal"""
    proposal = db.query(Proposal).filter(
        Proposal.id == proposal_id,
        Proposal.user_id == current_user.id
    ).first()
    
    if not proposal:
        raise HTTPException(status_code=404, detail="Proposal not found")
    
    return proposal

@app.put("/api/proposals/{proposal_id}/status")
async def update_proposal_status(
    proposal_id: str,
    status: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update proposal status"""
    proposal = db.query(Proposal).filter(
        Proposal.id == proposal_id,
        Proposal.user_id == current_user.id
    ).first()
    
    if not proposal:
        raise HTTPException(status_code=404, detail="Proposal not found")
    
    proposal.status = status
    if status == "sent":
        proposal.sent_at = datetime.utcnow()
    
    proposal.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(proposal)
    
    return proposal

@app.put("/api/proposals/{proposal_id}", response_model=ProposalResponse)
async def update_proposal(
    proposal_id: str,
    proposal_update: dict,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update proposal"""
    proposal = db.query(Proposal).filter(
        Proposal.id == proposal_id,
        Proposal.user_id == current_user.id
    ).first()
    
    if not proposal:
        raise HTTPException(status_code=404, detail="Proposal not found")
    
    # Update allowed fields
    if 'status' in proposal_update:
        proposal.status = proposal_update['status']
        if proposal_update['status'] == "sent":
            proposal.sent_at = datetime.utcnow()
    
    proposal.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(proposal)
    
    return proposal

@app.delete("/api/proposals/{proposal_id}")
async def delete_proposal(
    proposal_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Delete proposal"""
    proposal = db.query(Proposal).filter(
        Proposal.id == proposal_id,
        Proposal.user_id == current_user.id
    ).first()
    
    if not proposal:
        raise HTTPException(status_code=404, detail="Proposal not found")
    
    db.delete(proposal)
    db.commit()
    
    return {"message": "Proposal deleted successfully"}

# Job Analysis endpoints
@app.post("/api/analyze-job", response_model=JobAnalysisResponse)
async def analyze_job(
    request: JobAnalysisRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Analyze job description and provide insights using agentic system"""
    try:
        # Use agentic service for job analysis
        result = await agentic_service.analyze_job_only(
            job_title=getattr(request, 'job_title', 'Upwork Job'),
            job_description=request.job_description
        )
        
        if result.get('success'):
            analysis = result['analysis']
            
            # Get user skills for matching
            user_skills = db.query(Skill).filter(
                Skill.user_id == current_user.id,
                Skill.is_enabled == True
            ).all()
            
            # Simple skill matching for compatibility
            skill_matches = []
            required_skills = analysis.get('required_skills', [])
            for skill in user_skills:
                if any(req_skill.lower() in skill.name.lower() for req_skill in required_skills):
                    skill_matches.append({
                        "skill_name": skill.name,
                        "proficiency": skill.proficiency_level,
                        "projects_completed": skill.projects_completed,
                        "relevance": "high"
                    })
            
            return JobAnalysisResponse(
                title=analysis.get('job_title', 'Upwork Job'),
                required_skills=analysis.get('required_skills', []),
                technologies=analysis.get('technologies', []),
                budget=analysis.get('budget', {}).get('min', 'Not specified'),
                timeline=analysis.get('timeline', {}).get('duration', 'Not specified'),
                client_experience=analysis.get('client_experience_level', 'intermediate'),
                urgency_level=analysis.get('timeline', {}).get('urgency', 'normal'),
                project_type=analysis.get('project_type', 'general'),
                complexity_score=analysis.get('project_complexity', 'moderate'),
                skill_matches=skill_matches
            )
        else:
            # Fallback to original analyzer
            job_analysis = await job_analyzer.analyze(request.job_description)
            
            # Get user skills for matching
            user_skills = db.query(Skill).filter(
                Skill.user_id == current_user.id,
                Skill.is_enabled == True
            ).all()
            
            # Get skill matches
            matched_skills = skill_matcher.match_skills(user_skills, job_analysis.required_skills)
            
            # Calculate skill matches with details
            skill_matches = []
            for skill in matched_skills:
                skill_matches.append({
                    "skill_name": skill.name,
                    "proficiency": skill.proficiency_level,
                    "projects_completed": skill.projects_completed,
                    "relevance": "high"
                })
            
            return JobAnalysisResponse(
                title=job_analysis.title,
                required_skills=job_analysis.required_skills,
                technologies=job_analysis.technologies,
                budget=job_analysis.budget,
                timeline=job_analysis.timeline,
                client_experience=job_analysis.client_experience,
                urgency_level=job_analysis.urgency_level,
                project_type=job_analysis.project_type,
                complexity_score=job_analysis.complexity_score,
                skill_matches=skill_matches
            )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error analyzing job: {str(e)}")

# Analytics endpoints
@app.get("/api/analytics", response_model=AnalyticsResponse)
async def get_analytics(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get user analytics"""
    # Get proposal statistics
    total_proposals = db.query(Proposal).filter(Proposal.user_id == current_user.id).count()
    won_proposals = db.query(Proposal).filter(
        Proposal.user_id == current_user.id,
        Proposal.status == "won"
    ).count()
    
    success_rate = (won_proposals / total_proposals * 100) if total_proposals > 0 else 0
    
    # Get top skills (most used in proposals)
    # This would require more complex query in production
    top_skills = db.query(Skill).filter(
        Skill.user_id == current_user.id,
        Skill.is_enabled == True
    ).order_by(Skill.proficiency_level.desc()).limit(5).all()
    
    top_skill_names = [skill.name for skill in top_skills]
    
    return AnalyticsResponse(
        total_proposals=total_proposals,
        success_rate=success_rate,
        average_response_time="4.2 hours",  # Mock data
        top_performing_skills=top_skill_names,
        monthly_revenue=12500.0,  # Mock data
        proposal_trends={"monthly_growth": 15.3}  # Mock data
    )

# Legacy endpoints for backward compatibility
@app.get("/skills")
async def get_skills_legacy(db: Session = Depends(get_db)):
    """Legacy endpoint for getting skills"""
    return db.query(Skill).all()

@app.post("/skills/toggle/{skill_id}")
async def toggle_skill_legacy(skill_id: int, db: Session = Depends(get_db)):
    """Legacy endpoint for toggling skills"""
    skill = db.query(Skill).filter(Skill.id == skill_id).first()
    if not skill:
        raise HTTPException(status_code=404, detail="Skill not found")
    skill.enabled = not skill.enabled
    skill.is_enabled = skill.enabled
    db.commit()
    db.refresh(skill)
    return skill

@app.get("/portfolio")
async def get_portfolio_legacy(db: Session = Depends(get_db)):
    """Legacy endpoint for getting portfolio"""
    return db.query(PortfolioItem).all()

@app.post("/generate_proposal")
async def generate_proposal_legacy(
    job_description: str,
    db: Session = Depends(get_db)
):
    """Legacy endpoint for generating proposals"""
    # Get first user for demo
    user = db.query(User).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Simple proposal generation for backward compatibility
    proposal_text = f"Dear Client,\\n\\nI am excited about your project: {job_description[:100]}...\\n\\nBest regards,\\n{user.full_name or user.name}"
    
    return {"proposal": proposal_text}

@app.get("/llms")
async def get_llms():
    """Get available LLM options"""
    return [
        {"name": "GPT-4", "id": "gpt-4"},
        {"name": "Claude", "id": "claude"},
        {"name": "Gemini", "id": "gemini"},
        {"name": "Llama 3", "id": "llama3"},
        {"name": "Custom", "id": "custom"},
    ]

# Agentic system endpoints
@app.post("/api/agentic/skill-assessment")
async def assess_skill_match(
    request: dict,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Assess skill match using agentic system"""
    try:
        result = await agentic_service.assess_skill_match(
            job_title=request.get('job_title', ''),
            job_description=request.get('job_description', ''),
            user_id=current_user.id,
            db=db
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error assessing skills: {str(e)}")

@app.get("/api/agentic/workflows")
async def get_available_workflows():
    """Get available workflow templates"""
    return agentic_service.get_available_workflows()

@app.get("/api/agentic/workflow/{workflow_id}")
async def get_workflow_status(workflow_id: str):
    """Get workflow status"""
    result = await agentic_service.get_workflow_status(workflow_id)
    if result:
        return result
    else:
        raise HTTPException(status_code=404, detail="Workflow not found")

@app.get("/api/agentic/health")
async def get_system_health():
    """Get agentic system health"""
    return await agentic_service.get_system_health()

@app.get("/api/agentic/capabilities")
async def get_agent_capabilities():
    """Get agent capabilities"""
    return agentic_service.get_agent_capabilities()

# Conversational AI endpoints
@app.post("/api/conversation/start")
async def start_conversation(
    request: dict,
    current_user: User = Depends(get_current_user)
):
    """Start a new conversation"""
    preferred_model = LLMModel(request.get("model", "gpt-4"))
    result = await conversational_agent.start_conversation(
        user_id=current_user.id,
        preferred_model=preferred_model
    )
    return result

@app.post("/api/conversation/{conversation_id}/message")
async def send_message(
    conversation_id: str,
    request: dict,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Send message to conversation"""
    message = request.get("message", "")
    action = ConversationAction(request.get("action", "continue"))
    
    result = await conversational_agent.process_message(
        conversation_id=conversation_id,
        user_message=message,
        db=db,
        action=action
    )
    return result

@app.get("/api/conversation/{conversation_id}")
async def get_conversation(
    conversation_id: str,
    current_user: User = Depends(get_current_user)
):
    """Get conversation history"""
    conversation = conversational_agent.get_conversation_history(conversation_id)
    if not conversation or conversation["user_id"] != current_user.id:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return conversation

@app.get("/api/conversations")
async def get_conversations(
    current_user: User = Depends(get_current_user)
):
    """Get all conversations for user"""
    return conversational_agent.get_active_conversations(current_user.id)

@app.get("/api/llm/models")
async def get_available_models():
    """Get available LLM models"""
    return multi_llm_service.get_available_models()

@app.post("/api/llm/compare")
async def compare_models(
    request: dict,
    current_user: User = Depends(get_current_user)
):
    """Compare responses from multiple models"""
    prompt = request.get("prompt", "")
    models = [LLMModel(m) for m in request.get("models", ["gpt-4", "claude-3-sonnet"])]
    
    result = await multi_llm_service.compare_models(
        prompt=prompt,
        models=models,
        system_message=request.get("system_message")
    )
    return result

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)