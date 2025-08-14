from typing import Dict, Any, Optional, List
from sqlalchemy.orm import Session
from agents.agent_orchestrator import AgentOrchestrator
from models import User, Skill, PortfolioItem, Proposal, ProposalAnalytics
from llm_client import call_llm
import asyncio
import logging

class AgenticProposalService:
    """Service class that provides an easy interface to the agentic proposal system"""
    
    def __init__(self, llm_client=None):
        self.orchestrator = AgentOrchestrator(llm_client)
        self.logger = logging.getLogger("agentic_proposal_service")
    
    async def generate_proposal(self, job_title: str, job_description: str, 
                              user_id: str, db: Session, 
                              preferences: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Generate a complete proposal using the agentic system
        
        Args:
            job_title: Title of the job
            job_description: Full job description
            user_id: User ID
            db: Database session
            preferences: Optional preferences for proposal generation
            
        Returns:
            Dict containing the generated proposal and analysis
        """
        
        try:
            # Get user data
            user = db.query(User).filter(User.id == user_id).first()
            if not user:
                raise ValueError(f"User {user_id} not found")
            
            # Prepare input data
            input_data = {
                "job_title": job_title,
                "job_description": job_description,
                "user_id": user_id,
                "db_session": db,
                "user_data": {
                    "full_name": user.full_name,
                    "experience_years": user.experience_years,
                    "location": user.location,
                    "bio": user.bio,
                    "communication_style": user.communication_style,
                    "signature_phrases": user.signature_phrases,
                    "avoid_phrases": user.avoid_phrases
                },
                "preferences": preferences or {}
            }
            
            # Execute the complete proposal generation workflow
            workflow = await self.orchestrator.execute_workflow(
                "proposal_generation", 
                input_data
            )
            
            # Extract results
            if workflow.status.value == "completed":
                result = self._process_successful_workflow(workflow, user, db)
                return result
            else:
                return self._process_failed_workflow(workflow)
                
        except Exception as e:
            self.logger.error(f"Proposal generation failed: {e}")
            return {
                "success": False,
                "error": str(e),
                "fallback_proposal": await self._generate_fallback_proposal(
                    job_title, job_description, user_id, db
                )
            }
    
    def _process_successful_workflow(self, workflow, user: User, db: Session) -> Dict[str, Any]:
        """Process a successful workflow execution"""
        
        summary = workflow.final_result.get("summary", {})
        
        # Extract proposal content
        proposal_content = ""
        if "write_proposal" in workflow.final_result.get("task_results", {}):
            proposal_data = workflow.final_result["task_results"]["write_proposal"]["data"]
            proposal_content = proposal_data.get("proposal_content", "")
        
        # Save proposal to database
        proposal_record = self._save_proposal_to_db(
            workflow, user, proposal_content, db
        )
        
        return {
            "success": True,
            "proposal_id": proposal_record.id,
            "proposal_content": proposal_content,
            "workflow_id": workflow.id,
            "execution_time": workflow.execution_time,
            "job_analysis": summary.get("job_analysis", {}),
            "skill_matching": summary.get("skill_matching", {}),
            "portfolio_curation": summary.get("portfolio_curation", {}),
            "overall_assessment": summary.get("overall_assessment", {}),
            "quality_assessment": self._extract_quality_assessment(workflow),
            "recommendations": self._extract_recommendations(summary)
        }
    
    def _process_failed_workflow(self, workflow) -> Dict[str, Any]:
        """Process a failed workflow execution"""
        
        return {
            "success": False,
            "workflow_id": workflow.id,
            "error": workflow.final_result.get("error", "Unknown error"),
            "execution_time": workflow.execution_time,
            "partial_results": workflow.final_result.get("task_results", {})
        }
    
    def _save_proposal_to_db(self, workflow, user: User, 
                           proposal_content: str, db: Session) -> Proposal:
        """Save proposal to database"""
        
        # Extract data from workflow
        job_analysis = workflow.final_result.get("summary", {}).get("job_analysis", {})
        skill_matching = workflow.final_result.get("summary", {}).get("skill_matching", {})
        
        # Create proposal record
        proposal = Proposal(
            user_id=user.id,
            job_title=job_analysis.get("job_title", ""),
            job_description=job_analysis.get("job_description", ""),
            generated_proposal=proposal_content,
            skills_used=[],  # Extract from skill matching
            portfolio_items_used=[],  # Extract from portfolio curation
            tone="professional",  # Extract from preferences
            proposal_length="medium",  # Extract from preferences
            success_rate=None,  # To be updated later
            status="draft"
        )
        
        db.add(proposal)
        db.flush()  # Get the ID
        
        # Create analytics record
        analytics = ProposalAnalytics(
            user_id=user.id,
            proposal_id=proposal.id,
            views_count=0,
            won=None  # To be updated later
        )
        
        db.add(analytics)
        db.commit()
        
        return proposal
    
    def _extract_quality_assessment(self, workflow) -> Dict[str, Any]:
        """Extract quality assessment from workflow"""
        
        task_results = workflow.final_result.get("task_results", {})
        
        if "write_proposal" in task_results:
            proposal_data = task_results["write_proposal"]["data"]
            return proposal_data.get("quality_assessment", {})
        
        return {}
    
    def _extract_recommendations(self, summary: Dict[str, Any]) -> List[str]:
        """Extract recommendations from workflow summary"""
        
        recommendations = []
        
        # From overall assessment
        overall_assessment = summary.get("overall_assessment", {})
        if overall_assessment.get("recommendations"):
            recommendations.extend(overall_assessment["recommendations"])
        
        # From skill matching
        skill_matching = summary.get("skill_matching", {})
        if skill_matching.get("recommendations"):
            recommendations.extend(skill_matching["recommendations"])
        
        # From portfolio curation
        portfolio_curation = summary.get("portfolio_curation", {})
        portfolio_strength = portfolio_curation.get("portfolio_strength", {})
        if portfolio_strength.get("recommendation"):
            recommendations.append(portfolio_strength["recommendation"])
        
        return recommendations
    
    async def _generate_fallback_proposal(self, job_title: str, job_description: str,
                                        user_id: str, db: Session) -> str:
        """Generate a fallback proposal when the agentic system fails"""
        
        try:
            # Get user data
            user = db.query(User).filter(User.id == user_id).first()
            if not user:
                return "Unable to generate proposal - user not found"
            
            # Get user skills
            skills = db.query(Skill).filter_by(user_id=user_id, is_enabled=True).all()
            skill_names = [skill.name for skill in skills]
            
            # Get portfolio items
            portfolio = db.query(PortfolioItem).filter_by(user_id=user_id).limit(3).all()
            
            # Create simple fallback proposal
            fallback = f"""Hi there,

I'm {user.full_name}, a {user.experience_years or 'experienced'}-year developer interested in your {job_title} project.

I have experience with {', '.join(skill_names[:5])} and have worked on similar projects.

"""
            
            # Add portfolio items if available
            if portfolio:
                fallback += "Here are some examples of my recent work:\n\n"
                for item in portfolio:
                    fallback += f"• {item.title}: {item.description}\n"
                    if item.live_url:
                        fallback += f"  Live URL: {item.live_url}\n"
                    fallback += "\n"
            
            fallback += """I'd be happy to discuss how I can help you achieve your project goals. Please let me know if you'd like to see more examples of my work or discuss your requirements in detail.

Looking forward to hearing from you!

Best regards,
""" + user.full_name
            
            return fallback
            
        except Exception as e:
            self.logger.error(f"Fallback proposal generation failed: {e}")
            return "I'm interested in your project and would love to discuss how I can help. Please let me know if you'd like to learn more about my experience."
    
    async def analyze_job_only(self, job_title: str, job_description: str) -> Dict[str, Any]:
        """Analyze a job without generating a proposal"""
        
        try:
            input_data = {
                "job_title": job_title,
                "job_description": job_description
            }
            
            workflow = await self.orchestrator.execute_workflow(
                "job_analysis_only",
                input_data
            )
            
            if workflow.status.value == "completed":
                return {
                    "success": True,
                    "analysis": workflow.final_result.get("summary", {}),
                    "execution_time": workflow.execution_time
                }
            else:
                return {
                    "success": False,
                    "error": workflow.final_result.get("error", "Analysis failed")
                }
                
        except Exception as e:
            self.logger.error(f"Job analysis failed: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    async def assess_skill_match(self, job_title: str, job_description: str,
                               user_id: str, db: Session) -> Dict[str, Any]:
        """Assess skill match for a job"""
        
        try:
            input_data = {
                "job_title": job_title,
                "job_description": job_description,
                "user_id": user_id,
                "db_session": db
            }
            
            workflow = await self.orchestrator.execute_workflow(
                "skill_assessment",
                input_data
            )
            
            if workflow.status.value == "completed":
                return {
                    "success": True,
                    "assessment": workflow.final_result.get("summary", {}),
                    "execution_time": workflow.execution_time
                }
            else:
                return {
                    "success": False,
                    "error": workflow.final_result.get("error", "Assessment failed")
                }
                
        except Exception as e:
            self.logger.error(f"Skill assessment failed: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    async def get_workflow_status(self, workflow_id: str) -> Optional[Dict[str, Any]]:
        """Get status of a workflow"""
        
        workflow = await self.orchestrator.get_workflow_status(workflow_id)
        if workflow:
            return {
                "id": workflow.id,
                "type": workflow.workflow_type,
                "status": workflow.status.value,
                "execution_time": workflow.execution_time,
                "created_at": workflow.created_at.isoformat(),
                "completed_at": workflow.completed_at.isoformat() if workflow.completed_at else None,
                "task_count": len(workflow.tasks),
                "completed_tasks": len([t for t in workflow.tasks if t.status.value == "completed"])
            }
        
        return None
    
    async def get_system_health(self) -> Dict[str, Any]:
        """Get health status of the agentic system"""
        
        return await self.orchestrator.health_check()
    
    def get_available_workflows(self) -> Dict[str, Any]:
        """Get available workflow templates"""
        
        return self.orchestrator.get_workflow_templates()
    
    def get_agent_capabilities(self) -> Dict[str, List[str]]:
        """Get capabilities of all agents"""
        
        return {
            agent_name: agent.get_capabilities()
            for agent_name, agent in self.orchestrator.agents.items()
        }