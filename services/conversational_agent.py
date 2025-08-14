import uuid
import json
from typing import Dict, Any, List, Optional
from datetime import datetime
from enum import Enum
import logging
from sqlalchemy.orm import Session
from .multi_llm_service import MultiLLMService, LLMModel
from models import User, Proposal, PortfolioItem, Skill
from agents.agent_orchestrator import AgentOrchestrator

class ConversationState(Enum):
    WELCOME = "welcome"
    JOB_ANALYSIS = "job_analysis"
    SKILL_REVIEW = "skill_review"
    PORTFOLIO_SELECTION = "portfolio_selection"
    PROPOSAL_GENERATION = "proposal_generation"
    PROPOSAL_REVIEW = "proposal_review"
    REFINEMENT = "refinement"
    COMPLETED = "completed"

class ConversationAction(Enum):
    CONTINUE = "continue"
    REGENERATE = "regenerate"
    MODIFY = "modify"
    APPROVE = "approve"
    RESTART = "restart"

class ConversationalAgent:
    """Conversational agent for iterative proposal refinement"""
    
    def __init__(self, llm_service: MultiLLMService, orchestrator: AgentOrchestrator):
        self.llm_service = llm_service
        self.orchestrator = orchestrator
        self.logger = logging.getLogger("conversational_agent")
        self.conversations = {}  # Store active conversations
        
        # Conversation templates
        self.conversation_templates = {
            ConversationState.WELCOME: {
                "system_message": """You are an expert Upwork proposal assistant. You help freelancers create winning proposals through a conversational process. Be friendly, professional, and guide users step by step. Start by asking for the job description.""",
                "initial_message": "👋 Hi! I'm your AI proposal assistant. I'll help you create a winning Upwork proposal step by step.\n\nTo get started, please paste the job description you'd like to apply for."
            },
            ConversationState.JOB_ANALYSIS: {
                "system_message": """You are analyzing a job posting. Provide insights about the project, client, requirements, and strategic advice for the proposal. Be specific and actionable.""",
                "template": "Based on this job posting, here's my analysis:\n\n{analysis}\n\nDoes this analysis look correct? Any specific aspects you'd like me to focus on?"
            },
            ConversationState.SKILL_REVIEW: {
                "system_message": """You are reviewing skill compatibility for a job. Explain matches, gaps, and recommendations clearly. Be encouraging but honest about fit.""",
                "template": "Here's how your skills match this job:\n\n{skill_analysis}\n\nShould we highlight any specific skills or address any gaps in your proposal?"
            },
            ConversationState.PROPOSAL_GENERATION: {
                "system_message": """You are generating a proposal. Explain your approach and ask for preferences on tone, length, and focus areas.""",
                "template": "I'm ready to create your proposal! Here are my recommendations:\n\n{recommendations}\n\nWhat tone would you prefer? (Professional, Friendly, Technical, or Custom)"
            },
            ConversationState.PROPOSAL_REVIEW: {
                "system_message": """You are presenting a generated proposal for review. Highlight key strengths and ask for specific feedback.""",
                "template": "Here's your proposal:\n\n---\n{proposal}\n---\n\n✨ **Key Strengths:**\n{strengths}\n\nWhat would you like to change or improve?"
            },
            ConversationState.REFINEMENT: {
                "system_message": """You are refining a proposal based on feedback. Be specific about changes and explain your reasoning.""",
                "template": "I've updated your proposal based on your feedback:\n\n{changes}\n\nHere's the refined version:\n\n---\n{refined_proposal}\n---\n\nIs this better? Any other adjustments needed?"
            }
        }
    
    async def start_conversation(self, user_id: str, preferred_model: LLMModel = LLMModel.GPT_4) -> Dict[str, Any]:
        """Start a new conversation"""
        
        conversation_id = str(uuid.uuid4())
        
        conversation = {
            "id": conversation_id,
            "user_id": user_id,
            "state": ConversationState.WELCOME,
            "model": preferred_model,
            "created_at": datetime.now(),
            "last_updated": datetime.now(),
            "context": {
                "job_description": None,
                "job_analysis": None,
                "skill_analysis": None,
                "portfolio_selection": None,
                "current_proposal": None,
                "refinement_history": []
            },
            "messages": []
        }
        
        self.conversations[conversation_id] = conversation
        
        # Send welcome message
        welcome_template = self.conversation_templates[ConversationState.WELCOME]
        message = {
            "role": "assistant",
            "content": welcome_template["initial_message"],
            "timestamp": datetime.now().isoformat(),
            "state": ConversationState.WELCOME.value
        }
        
        conversation["messages"].append(message)
        
        return {
            "conversation_id": conversation_id,
            "message": message,
            "state": ConversationState.WELCOME.value,
            "next_actions": ["paste_job_description"]
        }
    
    async def process_message(self, conversation_id: str, user_message: str,
                            db: Session, action: ConversationAction = ConversationAction.CONTINUE) -> Dict[str, Any]:
        """Process user message and generate response"""
        
        if conversation_id not in self.conversations:
            return {"error": "Conversation not found"}
        
        conversation = self.conversations[conversation_id]
        
        # Add user message to history
        conversation["messages"].append({
            "role": "user",
            "content": user_message,
            "timestamp": datetime.now().isoformat(),
            "action": action.value
        })
        
        # Process based on current state
        try:
            if conversation["state"] == ConversationState.WELCOME:
                response = await self._handle_job_description(conversation, user_message, db)
            elif conversation["state"] == ConversationState.JOB_ANALYSIS:
                response = await self._handle_job_analysis_feedback(conversation, user_message, db)
            elif conversation["state"] == ConversationState.SKILL_REVIEW:
                response = await self._handle_skill_review_feedback(conversation, user_message, db)
            elif conversation["state"] == ConversationState.PROPOSAL_GENERATION:
                response = await self._handle_proposal_preferences(conversation, user_message, db)
            elif conversation["state"] == ConversationState.PROPOSAL_REVIEW:
                response = await self._handle_proposal_feedback(conversation, user_message, db, action)
            elif conversation["state"] == ConversationState.REFINEMENT:
                response = await self._handle_refinement_feedback(conversation, user_message, db, action)
            else:
                response = {"error": "Unknown conversation state"}
            
            # Add response to history
            if "message" in response:
                conversation["messages"].append({
                    "role": "assistant",
                    "content": response["message"]["content"],
                    "timestamp": datetime.now().isoformat(),
                    "state": conversation["state"].value
                })
            
            conversation["last_updated"] = datetime.now()
            
            return response
            
        except Exception as e:
            self.logger.error(f"Error processing message: {e}")
            return {"error": f"Error processing message: {str(e)}"}
    
    async def _handle_job_description(self, conversation: Dict[str, Any], 
                                    job_description: str, db: Session) -> Dict[str, Any]:
        """Handle job description input"""
        
        # Store job description
        conversation["context"]["job_description"] = job_description
        
        # Analyze job using orchestrator
        analysis_result = await self.orchestrator.execute_workflow(
            "job_analysis_only",
            {
                "job_description": job_description,
                "job_title": "Upwork Job"
            }
        )
        
        if analysis_result.status.value == "completed":
            job_analysis = analysis_result.final_result.get("summary", {})
            conversation["context"]["job_analysis"] = job_analysis
            
            # Format analysis for user
            analysis_text = self._format_job_analysis(job_analysis)
            
            # Move to job analysis state
            conversation["state"] = ConversationState.JOB_ANALYSIS
            
            template = self.conversation_templates[ConversationState.JOB_ANALYSIS]
            message_content = template["template"].format(analysis=analysis_text)
            
            return {
                "message": {
                    "role": "assistant",
                    "content": message_content,
                    "timestamp": datetime.now().isoformat()
                },
                "state": ConversationState.JOB_ANALYSIS.value,
                "next_actions": ["confirm_analysis", "modify_analysis", "continue_to_skills"]
            }
        else:
            return {
                "message": {
                    "role": "assistant",
                    "content": "I had trouble analyzing this job posting. Could you please paste it again or provide more details?",
                    "timestamp": datetime.now().isoformat()
                },
                "state": ConversationState.WELCOME.value,
                "next_actions": ["paste_job_description"]
            }
    
    async def _handle_job_analysis_feedback(self, conversation: Dict[str, Any],
                                          user_message: str, db: Session) -> Dict[str, Any]:
        """Handle feedback on job analysis"""
        
        # Move to skill review
        conversation["state"] = ConversationState.SKILL_REVIEW
        
        # Get user skills and analyze match
        user_id = conversation["user_id"]
        skill_result = await self.orchestrator.execute_workflow(
            "skill_assessment",
            {
                "job_description": conversation["context"]["job_description"],
                "user_id": user_id,
                "db_session": db
            }
        )
        
        if skill_result.status.value == "completed":
            skill_analysis = skill_result.final_result.get("summary", {})
            conversation["context"]["skill_analysis"] = skill_analysis
            
            # Format skill analysis
            skill_text = self._format_skill_analysis(skill_analysis)
            
            template = self.conversation_templates[ConversationState.SKILL_REVIEW]
            message_content = template["template"].format(skill_analysis=skill_text)
            
            return {
                "message": {
                    "role": "assistant",
                    "content": message_content,
                    "timestamp": datetime.now().isoformat()
                },
                "state": ConversationState.SKILL_REVIEW.value,
                "next_actions": ["continue_to_proposal", "modify_skills", "add_skills"]
            }
        else:
            return {
                "message": {
                    "role": "assistant",
                    "content": "Let me continue with the proposal based on your current profile.",
                    "timestamp": datetime.now().isoformat()
                },
                "state": ConversationState.PROPOSAL_GENERATION.value,
                "next_actions": ["specify_tone", "continue_with_defaults"]
            }
    
    async def _handle_skill_review_feedback(self, conversation: Dict[str, Any],
                                          user_message: str, db: Session) -> Dict[str, Any]:
        """Handle feedback on skill review"""
        
        # Move to proposal generation
        conversation["state"] = ConversationState.PROPOSAL_GENERATION
        
        # Generate recommendations
        recommendations = self._generate_proposal_recommendations(conversation["context"])
        
        template = self.conversation_templates[ConversationState.PROPOSAL_GENERATION]
        message_content = template["template"].format(recommendations=recommendations)
        
        return {
            "message": {
                "role": "assistant",
                "content": message_content,
                "timestamp": datetime.now().isoformat()
            },
            "state": ConversationState.PROPOSAL_GENERATION.value,
            "next_actions": ["choose_tone", "set_preferences", "generate_now"]
        }
    
    async def _handle_proposal_preferences(self, conversation: Dict[str, Any],
                                         user_message: str, db: Session) -> Dict[str, Any]:
        """Handle proposal preferences and generate proposal"""
        
        # Parse preferences from user message
        preferences = self._parse_preferences(user_message)
        
        # Generate proposal using full workflow
        user_id = conversation["user_id"]
        proposal_result = await self.orchestrator.execute_workflow(
            "proposal_generation",
            {
                "job_description": conversation["context"]["job_description"],
                "job_title": "Upwork Job",
                "user_id": user_id,
                "db_session": db,
                "preferences": preferences
            }
        )
        
        if proposal_result.status.value == "completed":
            summary = proposal_result.final_result.get("summary", {})
            
            # Extract proposal content
            proposal_content = ""
            if "write_proposal" in proposal_result.final_result.get("task_results", {}):
                proposal_data = proposal_result.final_result["task_results"]["write_proposal"]["data"]
                proposal_content = proposal_data.get("proposal_content", "")
            
            conversation["context"]["current_proposal"] = proposal_content
            conversation["state"] = ConversationState.PROPOSAL_REVIEW
            
            # Format strengths
            strengths = self._extract_proposal_strengths(summary)
            
            template = self.conversation_templates[ConversationState.PROPOSAL_REVIEW]
            message_content = template["template"].format(
                proposal=proposal_content,
                strengths=strengths
            )
            
            return {
                "message": {
                    "role": "assistant",
                    "content": message_content,
                    "timestamp": datetime.now().isoformat()
                },
                "state": ConversationState.PROPOSAL_REVIEW.value,
                "next_actions": ["approve", "modify", "regenerate", "change_tone"]
            }
        else:
            return {
                "message": {
                    "role": "assistant",
                    "content": "I had trouble generating your proposal. Let me try a different approach.",
                    "timestamp": datetime.now().isoformat()
                },
                "state": ConversationState.PROPOSAL_GENERATION.value,
                "next_actions": ["try_again", "change_preferences"]
            }
    
    async def _handle_proposal_feedback(self, conversation: Dict[str, Any],
                                      user_message: str, db: Session,
                                      action: ConversationAction) -> Dict[str, Any]:
        """Handle feedback on generated proposal"""
        
        if action == ConversationAction.APPROVE:
            # Save final proposal
            await self._save_final_proposal(conversation, db)
            conversation["state"] = ConversationState.COMPLETED
            
            return {
                "message": {
                    "role": "assistant",
                    "content": "🎉 Perfect! Your proposal has been saved and is ready to submit. Good luck with your application!",
                    "timestamp": datetime.now().isoformat()
                },
                "state": ConversationState.COMPLETED.value,
                "next_actions": ["start_new_proposal", "export_proposal"]
            }
        
        elif action == ConversationAction.REGENERATE:
            # Regenerate with same parameters
            return await self._regenerate_proposal(conversation, db)
        
        else:
            # Move to refinement state
            conversation["state"] = ConversationState.REFINEMENT
            
            # Apply refinements
            refined_proposal = await self._refine_proposal(conversation, user_message, db)
            
            template = self.conversation_templates[ConversationState.REFINEMENT]
            message_content = template["template"].format(
                changes=f"• {user_message}",
                refined_proposal=refined_proposal
            )
            
            return {
                "message": {
                    "role": "assistant",
                    "content": message_content,
                    "timestamp": datetime.now().isoformat()
                },
                "state": ConversationState.REFINEMENT.value,
                "next_actions": ["approve", "modify_more", "revert"]
            }
    
    async def _handle_refinement_feedback(self, conversation: Dict[str, Any],
                                        user_message: str, db: Session,
                                        action: ConversationAction) -> Dict[str, Any]:
        """Handle feedback on refined proposal"""
        
        if action == ConversationAction.APPROVE:
            await self._save_final_proposal(conversation, db)
            conversation["state"] = ConversationState.COMPLETED
            
            return {
                "message": {
                    "role": "assistant",
                    "content": "🎉 Excellent! Your refined proposal is ready. It's been saved to your proposals.",
                    "timestamp": datetime.now().isoformat()
                },
                "state": ConversationState.COMPLETED.value,
                "next_actions": ["start_new_proposal", "export_proposal"]
            }
        
        else:
            # Continue refinement
            refined_proposal = await self._refine_proposal(conversation, user_message, db)
            
            template = self.conversation_templates[ConversationState.REFINEMENT]
            message_content = template["template"].format(
                changes=f"• {user_message}",
                refined_proposal=refined_proposal
            )
            
            return {
                "message": {
                    "role": "assistant",
                    "content": message_content,
                    "timestamp": datetime.now().isoformat()
                },
                "state": ConversationState.REFINEMENT.value,
                "next_actions": ["approve", "modify_more", "revert"]
            }
    
    def _format_job_analysis(self, analysis: Dict[str, Any]) -> str:
        """Format job analysis for display"""
        
        formatted = []
        
        # Project details
        if analysis.get("project_type"):
            formatted.append(f"📋 **Project Type:** {analysis['project_type'].title()}")
        
        if analysis.get("technologies"):
            formatted.append(f"🛠️ **Technologies:** {', '.join(analysis['technologies'])}")
        
        if analysis.get("budget"):
            budget = analysis["budget"]
            if budget.get("min") and budget.get("max"):
                formatted.append(f"💰 **Budget:** ${budget['min']} - ${budget['max']}")
            elif budget.get("min"):
                formatted.append(f"💰 **Budget:** ${budget['min']}")
        
        if analysis.get("timeline"):
            timeline = analysis["timeline"]
            if timeline.get("duration"):
                formatted.append(f"⏱️ **Timeline:** {timeline['duration']}")
        
        # Client insights
        if analysis.get("client_experience_level"):
            formatted.append(f"👤 **Client Experience:** {analysis['client_experience_level'].title()}")
        
        if analysis.get("project_complexity"):
            formatted.append(f"🎯 **Complexity:** {analysis['project_complexity'].title()}")
        
        # Key requirements
        if analysis.get("required_skills"):
            formatted.append(f"✅ **Required Skills:** {', '.join(analysis['required_skills'])}")
        
        # Pain points
        if analysis.get("pain_points"):
            formatted.append(f"⚠️ **Pain Points:** {', '.join(analysis['pain_points'])}")
        
        return "\n".join(formatted)
    
    def _format_skill_analysis(self, skill_analysis: Dict[str, Any]) -> str:
        """Format skill analysis for display"""
        
        formatted = []
        
        # Skill matching
        skill_matching = skill_analysis.get("skill_matching", {})
        if skill_matching.get("compatibility_score"):
            score = skill_matching["compatibility_score"]
            emoji = "🟢" if score >= 0.8 else "🟡" if score >= 0.6 else "🔴"
            formatted.append(f"{emoji} **Compatibility Score:** {score:.1%}")
        
        # Matched skills
        if skill_matching.get("skill_matches", {}).get("matched_required"):
            matches = skill_matching["skill_matches"]["matched_required"]
            skill_names = [match["user_skill"].name for match in matches]
            formatted.append(f"✅ **Matching Skills:** {', '.join(skill_names)}")
        
        # Missing skills
        if skill_matching.get("missing_skills"):
            formatted.append(f"❌ **Missing Skills:** {', '.join(skill_matching['missing_skills'])}")
        
        # Recommendations
        if skill_matching.get("recommendations"):
            formatted.append(f"💡 **Recommendations:** {', '.join(skill_matching['recommendations'])}")
        
        return "\n".join(formatted)
    
    def _generate_proposal_recommendations(self, context: Dict[str, Any]) -> str:
        """Generate proposal recommendations"""
        
        recommendations = []
        
        # Based on job analysis
        job_analysis = context.get("job_analysis", {})
        if job_analysis.get("client_experience_level") == "beginner":
            recommendations.append("📚 Use simple language and explain technical concepts clearly")
        
        if job_analysis.get("project_complexity") == "complex":
            recommendations.append("🎯 Break down your approach into clear phases")
        
        # Based on skill analysis
        skill_analysis = context.get("skill_analysis", {})
        if skill_analysis:
            skill_matching = skill_analysis.get("skill_matching", {})
            if skill_matching.get("compatibility_score", 0) >= 0.8:
                recommendations.append("💪 Lead with your strong skill matches")
            else:
                recommendations.append("🌟 Focus on transferable skills and enthusiasm")
        
        return "\n".join(recommendations) if recommendations else "I'll create a balanced, professional proposal for you."
    
    def _parse_preferences(self, user_message: str) -> Dict[str, Any]:
        """Parse user preferences from message"""
        
        preferences = {}
        
        # Tone detection
        if "professional" in user_message.lower():
            preferences["tone"] = "professional"
        elif "friendly" in user_message.lower():
            preferences["tone"] = "friendly"
        elif "technical" in user_message.lower():
            preferences["tone"] = "technical"
        elif "casual" in user_message.lower():
            preferences["tone"] = "casual"
        else:
            preferences["tone"] = "professional"
        
        # Length detection
        if "short" in user_message.lower():
            preferences["length"] = "short"
        elif "long" in user_message.lower():
            preferences["length"] = "long"
        else:
            preferences["length"] = "medium"
        
        return preferences
    
    def _extract_proposal_strengths(self, summary: Dict[str, Any]) -> str:
        """Extract proposal strengths from summary"""
        
        strengths = []
        
        # From overall assessment
        overall = summary.get("overall_assessment", {})
        if overall.get("key_advantages"):
            strengths.extend(overall["key_advantages"])
        
        # From skill matching
        skill_matching = summary.get("skill_matching", {})
        if skill_matching.get("compatibility_score", 0) >= 0.7:
            strengths.append("Strong skill alignment with job requirements")
        
        # From portfolio
        portfolio = summary.get("portfolio_curation", {})
        if portfolio.get("presentation_strategy", {}).get("emphasis_points"):
            strengths.extend(portfolio["presentation_strategy"]["emphasis_points"])
        
        return "\n".join(f"• {strength}" for strength in strengths[:5])
    
    async def _regenerate_proposal(self, conversation: Dict[str, Any], db: Session) -> Dict[str, Any]:
        """Regenerate proposal with same parameters"""
        
        # Same logic as initial generation but with different seed
        return await self._handle_proposal_preferences(conversation, "regenerate", db)
    
    async def _refine_proposal(self, conversation: Dict[str, Any], 
                             refinement_request: str, db: Session) -> str:
        """Refine proposal based on user feedback"""
        
        current_proposal = conversation["context"]["current_proposal"]
        
        # Use LLM to refine proposal
        refinement_prompt = f"""
Current proposal:
{current_proposal}

User feedback: {refinement_request}

Please refine the proposal based on this feedback while maintaining professionalism and relevance to the job.
"""
        
        response = await self.llm_service.generate_response(
            prompt=refinement_prompt,
            model=conversation["model"],
            system_message="You are an expert proposal writer. Refine the proposal based on user feedback while maintaining quality and professionalism."
        )
        
        if response["success"]:
            refined_proposal = response["response"]
            conversation["context"]["current_proposal"] = refined_proposal
            conversation["context"]["refinement_history"].append({
                "request": refinement_request,
                "timestamp": datetime.now().isoformat()
            })
            return refined_proposal
        else:
            return current_proposal
    
    async def _save_final_proposal(self, conversation: Dict[str, Any], db: Session):
        """Save final proposal to database"""
        
        user_id = conversation["user_id"]
        proposal_content = conversation["context"]["current_proposal"]
        job_description = conversation["context"]["job_description"]
        
        # Create proposal record
        proposal = Proposal(
            user_id=user_id,
            job_title="Upwork Job",
            job_description=job_description,
            generated_proposal=proposal_content,
            status="draft",
            content=proposal_content  # Legacy field
        )
        
        db.add(proposal)
        db.commit()
        
        conversation["context"]["saved_proposal_id"] = proposal.id
    
    def get_conversation_history(self, conversation_id: str) -> Optional[Dict[str, Any]]:
        """Get conversation history"""
        return self.conversations.get(conversation_id)
    
    def get_active_conversations(self, user_id: str) -> List[Dict[str, Any]]:
        """Get all active conversations for a user"""
        return [
            {
                "id": conv_id,
                "state": conv["state"].value,
                "created_at": conv["created_at"].isoformat(),
                "last_updated": conv["last_updated"].isoformat(),
                "message_count": len(conv["messages"])
            }
            for conv_id, conv in self.conversations.items()
            if conv["user_id"] == user_id and conv["state"] != ConversationState.COMPLETED
        ]