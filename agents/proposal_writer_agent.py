import time
import json
from typing import Dict, Any, List
from .base_agent import BaseAgent, AgentResponse, AgentMessage
from llm_client import call_llm

class ProposalWriterAgent(BaseAgent):
    """Agent responsible for writing human-like, personalized proposals"""
    
    def __init__(self, llm_client=None):
        super().__init__(
            name="proposal_writer_agent",
            description="Writes compelling, human-like proposals based on job analysis and user data",
            llm_client=llm_client
        )
        self.writing_styles = {
            "professional": {
                "tone": "Professional and confident",
                "structure": "formal",
                "language": "business-appropriate"
            },
            "friendly": {
                "tone": "Warm and approachable",
                "structure": "conversational",
                "language": "friendly but professional"
            },
            "technical": {
                "tone": "Technical and detailed",
                "structure": "structured",
                "language": "industry-specific"
            },
            "casual": {
                "tone": "Relaxed and personal",
                "structure": "informal",
                "language": "conversational"
            }
        }
    
    async def process(self, request: Dict[str, Any]) -> AgentResponse:
        """Process proposal writing request"""
        start_time = time.time()
        
        try:
            # Extract required data
            job_analysis = request.get("analyze_job_result", {})
            skill_matching = request.get("match_skills_result", {})
            portfolio_curation = request.get("curate_portfolio_result", {})
            user_data = request.get("user_data", {})
            preferences = request.get("preferences", {})
            
            if not job_analysis:
                return AgentResponse(
                    success=False,
                    data={},
                    confidence=0.0,
                    execution_time=time.time() - start_time,
                    errors=["Job analysis data is required"]
                )
            
            # Generate proposal
            proposal_content = await self._generate_proposal(
                job_analysis,
                skill_matching,
                portfolio_curation,
                user_data,
                preferences
            )
            
            # Analyze proposal quality
            quality_assessment = self._assess_proposal_quality(
                proposal_content,
                job_analysis,
                skill_matching
            )
            
            result = {
                "proposal_content": proposal_content,
                "quality_assessment": quality_assessment,
                "writing_metadata": {
                    "style": preferences.get("writing_style", "professional"),
                    "length": preferences.get("length", "medium"),
                    "tone": preferences.get("tone", "professional"),
                    "word_count": len(proposal_content.split()),
                    "character_count": len(proposal_content)
                },
                "personalization_elements": self._extract_personalization_elements(
                    proposal_content, job_analysis
                )
            }
            
            success = True
            self.update_metrics(success, time.time() - start_time)
            
            return AgentResponse(
                success=success,
                data=result,
                confidence=quality_assessment.get("overall_score", 0.7),
                execution_time=time.time() - start_time
            )
            
        except Exception as e:
            self.logger.error(f"Proposal writing failed: {e}")
            self.update_metrics(False, time.time() - start_time)
            return AgentResponse(
                success=False,
                data={},
                confidence=0.0,
                execution_time=time.time() - start_time,
                errors=[str(e)]
            )
    
    async def _generate_proposal(self, job_analysis: Dict[str, Any],
                               skill_matching: Dict[str, Any],
                               portfolio_curation: Dict[str, Any],
                               user_data: Dict[str, Any],
                               preferences: Dict[str, Any]) -> str:
        """Generate the actual proposal content"""
        
        # Prepare context for LLM
        context = self._prepare_writing_context(
            job_analysis, skill_matching, portfolio_curation, user_data, preferences
        )
        
        # Generate proposal using LLM
        prompt = self._create_writing_prompt(context)
        
        try:
            proposal = call_llm(prompt, llm_id="gpt-4")
            return self._post_process_proposal(proposal, preferences)
        except Exception as e:
            self.logger.error(f"LLM generation failed: {e}")
            return self._generate_fallback_proposal(context)
    
    def _prepare_writing_context(self, job_analysis: Dict[str, Any],
                               skill_matching: Dict[str, Any],
                               portfolio_curation: Dict[str, Any],
                               user_data: Dict[str, Any],
                               preferences: Dict[str, Any]) -> Dict[str, Any]:
        """Prepare context for proposal writing"""
        
        context = {
            "job_info": {
                "title": job_analysis.get("job_title", ""),
                "description": job_analysis.get("job_description", ""),
                "project_type": job_analysis.get("project_type", ""),
                "technologies": job_analysis.get("technologies", []),
                "client_type": job_analysis.get("client_type", ""),
                "communication_style": job_analysis.get("communication_style", "professional"),
                "key_requirements": job_analysis.get("key_requirements", []),
                "pain_points": job_analysis.get("pain_points", []),
                "success_criteria": job_analysis.get("success_criteria", [])
            },
            "user_profile": {
                "name": user_data.get("full_name", ""),
                "experience_years": user_data.get("experience_years", 0),
                "location": user_data.get("location", ""),
                "bio": user_data.get("bio", ""),
                "communication_style": user_data.get("communication_style", "professional"),
                "signature_phrases": user_data.get("signature_phrases", "").split(";") if user_data.get("signature_phrases") else [],
                "avoid_phrases": user_data.get("avoid_phrases", "").split(";") if user_data.get("avoid_phrases") else []
            },
            "skill_analysis": {
                "compatibility_score": skill_matching.get("compatibility_score", 0.0),
                "matched_skills": skill_matching.get("skill_matches", {}).get("matched_required", []),
                "missing_skills": skill_matching.get("missing_skills", []),
                "recommendations": skill_matching.get("recommendations", [])
            },
            "portfolio_items": portfolio_curation.get("selected_items", []),
            "presentation_strategy": portfolio_curation.get("presentation_strategy", {}),
            "writing_preferences": {
                "style": preferences.get("writing_style", "professional"),
                "tone": preferences.get("tone", "professional"),
                "length": preferences.get("length", "medium"),
                "focus_areas": preferences.get("focus_areas", [])
            }
        }
        
        return context
    
    def _create_writing_prompt(self, context: Dict[str, Any]) -> str:
        """Create the writing prompt for LLM"""
        
        job_info = context["job_info"]
        user_profile = context["user_profile"]
        skill_analysis = context["skill_analysis"]
        portfolio_items = context["portfolio_items"]
        presentation_strategy = context["presentation_strategy"]
        writing_prefs = context["writing_preferences"]
        
        # Build portfolio section
        portfolio_section = ""
        if portfolio_items:
            portfolio_section = "\n### 📁 Relevant Portfolio Items:\n"
            for item in portfolio_items:
                portfolio_section += f"- **{item['item'].title}**\n"
                portfolio_section += f"  - Description: {item['item'].description}\n"
                portfolio_section += f"  - Technologies: {', '.join(item['item'].technologies or [])}\n"
                portfolio_section += f"  - Results: {item['item'].results}\n"
                if item['item'].live_url:
                    portfolio_section += f"  - Live URL: {item['item'].live_url}\n"
                portfolio_section += f"  - Presentation Angle: {item.get('presentation_angle', '')}\n\n"
        
        # Build skills section
        skills_section = ""
        if skill_analysis["matched_skills"]:
            matched_skill_names = [skill["user_skill"].name for skill in skill_analysis["matched_skills"]]
            skills_section = f"### 🛠️ Relevant Skills:\n{', '.join(matched_skill_names)}\n\n"
        
        prompt = f"""
You are an experienced freelance developer writing a personalized Upwork proposal. Write in a natural, human style that sounds professional but not robotic.

### 📋 Job Information:
- **Title**: {job_info['title']}
- **Description**: {job_info['description']}
- **Project Type**: {job_info['project_type']}
- **Required Technologies**: {', '.join(job_info['technologies'])}
- **Client Type**: {job_info['client_type']}
- **Client Communication Style**: {job_info['communication_style']}
- **Key Requirements**: {', '.join(job_info['key_requirements'])}
- **Client Pain Points**: {', '.join(job_info['pain_points'])}

### 👨‍💻 Your Profile:
- **Name**: {user_profile['name']}
- **Experience**: {user_profile['experience_years']} years
- **Location**: {user_profile['location']}
- **Bio**: {user_profile['bio']}
- **Communication Style**: {user_profile['communication_style']}

{skills_section}

{portfolio_section}

### 📊 Skill Analysis:
- **Compatibility Score**: {skill_analysis['compatibility_score']:.1%}
- **Missing Skills**: {', '.join(skill_analysis['missing_skills']) if skill_analysis['missing_skills'] else 'None'}

### 🎯 Writing Instructions:
- **Style**: {writing_prefs['style']}
- **Tone**: {writing_prefs['tone']}
- **Length**: {writing_prefs['length']}
- **Approach**: {presentation_strategy.get('approach', 'mixed_experience')}

### 📝 Proposal Requirements:
1. **Opening**: Start with a personalized greeting that addresses the client's specific needs
2. **Relevance**: Demonstrate how your experience directly relates to their project
3. **Portfolio Integration**: Reference 1-2 most relevant portfolio items naturally
4. **Approach**: Outline your proposed approach or methodology
5. **Call to Action**: End with a clear next step invitation

### 🚫 Avoid These Phrases:
{', '.join(user_profile['avoid_phrases']) if user_profile['avoid_phrases'] else 'Generic sales language'}

### ✅ Consider Using:
{', '.join(user_profile['signature_phrases']) if user_profile['signature_phrases'] else 'Professional but personal language'}

Write a compelling proposal that feels authentic and specifically addresses this client's needs:
"""
        
        return prompt
    
    def _post_process_proposal(self, proposal: str, preferences: Dict[str, Any]) -> str:
        """Post-process the generated proposal"""
        
        # Clean up common issues
        proposal = proposal.strip()
        
        # Remove excessive line breaks
        while "\n\n\n" in proposal:
            proposal = proposal.replace("\n\n\n", "\n\n")
        
        # Ensure proper greeting
        if not proposal.startswith(("Hi", "Hello", "Dear", "Greetings")):
            proposal = "Hi there,\n\n" + proposal
        
        # Ensure proper closing
        if not proposal.endswith((".", "!", "?")):
            proposal += "."
        
        # Length adjustment
        target_length = preferences.get("length", "medium")
        if target_length == "short" and len(proposal.split()) > 200:
            proposal = self._shorten_proposal(proposal)
        elif target_length == "long" and len(proposal.split()) < 300:
            proposal = self._expand_proposal(proposal)
        
        return proposal
    
    def _shorten_proposal(self, proposal: str) -> str:
        """Shorten a proposal while maintaining key points"""
        
        # Simple approach: remove less critical sentences
        sentences = proposal.split(". ")
        if len(sentences) > 5:
            # Keep opening, main points, and closing
            shortened = ". ".join(sentences[:2] + sentences[-2:])
            return shortened
        
        return proposal
    
    def _expand_proposal(self, proposal: str) -> str:
        """Expand a proposal with additional details"""
        
        # Simple approach: add more detail phrases
        expanded = proposal.replace(
            "I have experience",
            "I have extensive experience and have successfully completed similar projects"
        )
        
        expanded = expanded.replace(
            "I can help",
            "I'm confident I can help you achieve your goals"
        )
        
        return expanded
    
    def _generate_fallback_proposal(self, context: Dict[str, Any]) -> str:
        """Generate a fallback proposal when LLM fails"""
        
        job_info = context["job_info"]
        user_profile = context["user_profile"]
        
        fallback = f"""Hi there,

I'm {user_profile['name']}, a {user_profile['experience_years']}-year developer interested in your {job_info['title']} project.

I have experience with {', '.join(job_info['technologies'][:3])} and have worked on similar {job_info['project_type']} projects.

I'd be happy to discuss how I can help you achieve your project goals. Please let me know if you'd like to see examples of my work or discuss your requirements in more detail.

Looking forward to hearing from you!

Best regards,
{user_profile['name']}"""
        
        return fallback
    
    def _assess_proposal_quality(self, proposal: str, job_analysis: Dict[str, Any],
                               skill_matching: Dict[str, Any]) -> Dict[str, Any]:
        """Assess the quality of the generated proposal"""
        
        assessment = {
            "overall_score": 0.0,
            "strengths": [],
            "weaknesses": [],
            "suggestions": [],
            "metrics": {}
        }
        
        # Basic metrics
        words = proposal.split()
        sentences = proposal.split(". ")
        
        assessment["metrics"] = {
            "word_count": len(words),
            "sentence_count": len(sentences),
            "avg_sentence_length": len(words) / max(len(sentences), 1),
            "personalization_score": 0.0,
            "relevance_score": 0.0,
            "professionalism_score": 0.0
        }
        
        # Check for personalization
        job_title = job_analysis.get("job_title", "").lower()
        if any(word in proposal.lower() for word in job_title.split()):
            assessment["metrics"]["personalization_score"] += 0.3
            assessment["strengths"].append("References specific job title")
        
        # Check for technology mentions
        technologies = job_analysis.get("technologies", [])
        tech_mentions = sum(1 for tech in technologies if tech.lower() in proposal.lower())
        if tech_mentions > 0:
            assessment["metrics"]["relevance_score"] += min(0.5, tech_mentions * 0.2)
            assessment["strengths"].append(f"Mentions {tech_mentions} relevant technologies")
        
        # Check for professional tone
        professional_indicators = ["experience", "project", "deliver", "quality", "professional"]
        prof_score = sum(1 for indicator in professional_indicators if indicator in proposal.lower())
        assessment["metrics"]["professionalism_score"] = min(1.0, prof_score * 0.15)
        
        # Check for common weaknesses
        if len(words) < 100:
            assessment["weaknesses"].append("Proposal is too short")
        elif len(words) > 400:
            assessment["weaknesses"].append("Proposal might be too long")
        
        if "i am" in proposal.lower() and proposal.lower().count("i am") > 2:
            assessment["weaknesses"].append("Overuse of 'I am' statements")
        
        # Calculate overall score
        scores = [
            assessment["metrics"]["personalization_score"],
            assessment["metrics"]["relevance_score"],
            assessment["metrics"]["professionalism_score"],
            0.8 if 150 <= len(words) <= 300 else 0.5  # Length score
        ]
        
        assessment["overall_score"] = sum(scores) / len(scores)
        
        # Generate suggestions
        if assessment["overall_score"] < 0.6:
            assessment["suggestions"].append("Consider adding more specific examples")
        
        if assessment["metrics"]["personalization_score"] < 0.3:
            assessment["suggestions"].append("Add more personalized references to the job")
        
        if assessment["metrics"]["relevance_score"] < 0.3:
            assessment["suggestions"].append("Mention more relevant technologies or skills")
        
        return assessment
    
    def _extract_personalization_elements(self, proposal: str, 
                                        job_analysis: Dict[str, Any]) -> List[str]:
        """Extract personalization elements from the proposal"""
        
        elements = []
        
        # Check for job title references
        job_title = job_analysis.get("job_title", "")
        if job_title and job_title.lower() in proposal.lower():
            elements.append(f"References job title: {job_title}")
        
        # Check for technology mentions
        technologies = job_analysis.get("technologies", [])
        mentioned_tech = [tech for tech in technologies if tech.lower() in proposal.lower()]
        if mentioned_tech:
            elements.append(f"Mentions technologies: {', '.join(mentioned_tech)}")
        
        # Check for project type references
        project_type = job_analysis.get("project_type", "")
        if project_type and project_type in proposal.lower():
            elements.append(f"References project type: {project_type}")
        
        # Check for client type adaptation
        client_type = job_analysis.get("client_type", "")
        if client_type and client_type in proposal.lower():
            elements.append(f"Adapted for client type: {client_type}")
        
        return elements
    
    def get_capabilities(self) -> List[str]:
        """Return list of capabilities"""
        return [
            "proposal_writing",
            "tone_adaptation",
            "personalization",
            "quality_assessment",
            "style_customization"
        ]
    
    def handle_message(self, message: AgentMessage) -> AgentResponse:
        """Handle incoming messages"""
        if message.message_type == "write_proposal":
            return self.process(message.content)
        else:
            return AgentResponse(
                success=False,
                data={},
                confidence=0.0,
                execution_time=0.0,
                errors=[f"Unknown message type: {message.message_type}"]
            )