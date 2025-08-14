import openai
import json
import re
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
from config import settings
from models import Skill, PortfolioItem, User
from utils.job_analyzer import JobAnalyzer
from utils.skill_matcher import SkillMatcher

@dataclass
class ProposalGenerationContext:
    job_analysis: Dict[str, Any]
    matched_skills: List[Skill]
    selected_portfolio: List[PortfolioItem]
    user_profile: Dict[str, Any]
    tone: str
    length: str

class LLMService:
    def __init__(self):
        self.openai_client = openai.OpenAI(api_key=settings.OPENAI_API_KEY) if settings.OPENAI_API_KEY else None
        self.job_analyzer = JobAnalyzer()
        self.skill_matcher = SkillMatcher()
    
    async def generate_proposal(
        self,
        job_description: str,
        user_skills: List[Skill],
        portfolio_items: List[PortfolioItem],
        user_profile: Dict[str, Any],
        tone: str = "professional",
        length: str = "medium"
    ) -> Dict[str, Any]:
        """Generate a comprehensive proposal with analysis"""
        
        # Analyze job requirements
        job_analysis = await self.job_analyzer.analyze(job_description)
        
        # Match skills to job requirements
        matched_skills = self.skill_matcher.match_skills(user_skills, job_analysis.required_skills)
        
        # Select relevant portfolio items
        selected_portfolio = self._select_relevant_portfolio(
            portfolio_items, 
            job_analysis.technologies, 
            matched_skills
        )
        
        # Create generation context
        context = ProposalGenerationContext(
            job_analysis=job_analysis.__dict__,
            matched_skills=matched_skills,
            selected_portfolio=selected_portfolio,
            user_profile=user_profile,
            tone=tone,
            length=length
        )
        
        # Generate proposal
        proposal_text = await self._generate_human_proposal(context)
        
        # Calculate metrics
        word_count = len(proposal_text.split())
        reading_time = max(1, word_count // 200)
        
        return {
            "proposal_text": proposal_text,
            "word_count": word_count,
            "reading_time": reading_time,
            "job_analysis": job_analysis.__dict__,
            "matched_skills": [{"id": skill.id, "name": skill.name, "proficiency": skill.proficiency_level} for skill in matched_skills],
            "selected_portfolio": [{"id": item.id, "title": item.title, "technologies": item.technologies} for item in selected_portfolio],
            "tone": tone,
            "length": length
        }
    
    async def _generate_human_proposal(self, context: ProposalGenerationContext) -> str:
        """Generate human-like proposal using OpenAI"""
        if not self.openai_client:
            return self._generate_fallback_proposal(context)
        
        try:
            system_prompt = self._build_system_prompt(context.tone, context.length)
            user_prompt = self._build_user_prompt(context)
            
            response = await self.openai_client.chat.completions.create(
                model="gpt-4-turbo-preview",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.7,
                max_tokens=1500 if context.length == "long" else 1000
            )
            
            return response.choices[0].message.content.strip()
            
        except Exception as e:
            print(f"OpenAI API error: {e}")
            return self._generate_fallback_proposal(context)
    
    def _build_system_prompt(self, tone: str, length: str) -> str:
        """Build system prompt for proposal generation"""
        base_prompt = '''You are an expert Upwork proposal writer who creates compelling, human-like proposals that win projects. Your proposals should:

1. Sound natural and conversational, never robotic
2. Show genuine excitement about the project
3. Include specific examples and results from portfolio
4. Address client pain points directly
5. Build trust through social proof
6. End with a clear call to action

CRITICAL RULES:
- Never use AI-like phrases: "I'd be happy to help", "I understand you're looking for", "With my extensive experience", "I'm confident I can deliver"
- Use natural human expressions: "This project really excites me because...", "I just finished a similar project where...", "Your timing is perfect - I specialize in..."
- Include specific numbers and results from portfolio items
- Address the client's specific needs mentioned in job description
- Show personality while maintaining professionalism'''
        
        # Add tone-specific instructions
        if tone == "casual":
            base_prompt += "\\n\\nTone: Friendly, approachable, slightly informal but professional. Use contractions and casual language."
        elif tone == "formal":
            base_prompt += "\\n\\nTone: Professional, polished, business-focused. Avoid contractions and maintain formal language."
        else:
            base_prompt += "\\n\\nTone: Professional yet personable, confident but not arrogant. Strike a balance between formal and friendly."
        
        # Add length-specific instructions
        if length == "short":
            base_prompt += "\\n\\nLength: Keep it concise, 200-300 words maximum. Get straight to the point."
        elif length == "long":
            base_prompt += "\\n\\nLength: Detailed proposal, 500-700 words. Include more examples and detailed explanations."
        else:
            base_prompt += "\\n\\nLength: Medium proposal, 350-450 words. Balanced detail level."
        
        return base_prompt
    
    def _build_user_prompt(self, context: ProposalGenerationContext) -> str:
        """Build user prompt with job and profile details"""
        job_analysis = context.job_analysis
        
        prompt = f'''JOB DESCRIPTION ANALYSIS:
Title: {job_analysis.get('title', 'N/A')}
Key Requirements: {', '.join(job_analysis.get('required_skills', []))}
Technologies: {', '.join(job_analysis.get('technologies', []))}
Budget: {job_analysis.get('budget', 'Not specified')}
Timeline: {job_analysis.get('timeline', 'Not specified')}
Client Experience Level: {job_analysis.get('client_experience', 'Unknown')}
Project Type: {job_analysis.get('project_type', 'General')}

MY MATCHING SKILLS:
{self._format_skills(context.matched_skills)}

RELEVANT PORTFOLIO PROJECTS:
{self._format_portfolio(context.selected_portfolio)}

MY PROFILE:
Name: {context.user_profile.get('full_name', 'Professional Developer')}
Experience: {context.user_profile.get('experience_years', 10)}+ years
Location: {context.user_profile.get('location', '')}
Specialization: {context.user_profile.get('bio', '')}
Hourly Rate: ${context.user_profile.get('hourly_rate_min', 25)}-${context.user_profile.get('hourly_rate_max', 75)}/hour

Generate a winning Upwork proposal that feels human-written and addresses the client's specific needs. Include relevant portfolio examples and demonstrate clear value proposition.'''
        
        return prompt
    
    def _format_skills(self, skills: List[Skill]) -> str:
        """Format skills for prompt"""
        if not skills:
            return "No directly matching skills found"
        
        formatted = []
        for skill in skills[:settings.MAX_SKILLS_SHOWN]:
            formatted.append(f"- {skill.name}: {skill.proficiency_level}/10 proficiency ({skill.projects_completed} projects completed)")
        
        return '\\n'.join(formatted)
    
    def _format_portfolio(self, portfolio: List[PortfolioItem]) -> str:
        """Format portfolio items for prompt"""
        if not portfolio:
            return "No directly relevant portfolio items found"
        
        formatted = []
        for item in portfolio[:settings.MAX_PORTFOLIO_ITEMS]:
            tech_str = ', '.join(item.technologies) if item.technologies else 'Various technologies'
            formatted.append(f"- {item.title}: {item.results} (Tech: {tech_str})")
            if item.testimonial:
                formatted.append(f"  Client feedback: '{item.testimonial[:100]}...'")
        
        return '\\n'.join(formatted)
    
    def _select_relevant_portfolio(
        self, 
        portfolio_items: List[PortfolioItem], 
        job_technologies: List[str], 
        matched_skills: List[Skill]
    ) -> List[PortfolioItem]:
        """Select most relevant portfolio items for this job"""
        if not portfolio_items:
            return []
        
        scored_items = []
        skill_names = [skill.name.lower() for skill in matched_skills]
        job_tech_lower = [tech.lower() for tech in job_technologies]
        
        for item in portfolio_items:
            score = 0
            item_techs = [tech.lower() for tech in (item.technologies or [])]
            
            # Technology match score (highest priority)
            for tech in job_tech_lower:
                if any(tech in item_tech for item_tech in item_techs):
                    score += 5
            
            # Skill match score
            for skill in skill_names:
                if any(skill in tech for tech in item_techs):
                    score += 3
            
            # Featured items get bonus
            if item.is_featured:
                score += 2
            
            # High rating bonus
            if item.client_rating and item.client_rating >= 5:
                score += 1
            
            # Testimonial bonus
            if item.testimonial:
                score += 1
            
            scored_items.append((item, score))
        
        # Sort by score and return top items
        scored_items.sort(key=lambda x: x[1], reverse=True)
        return [item[0] for item in scored_items[:settings.MAX_PORTFOLIO_ITEMS]]
    
    def _generate_fallback_proposal(self, context: ProposalGenerationContext) -> str:
        """Generate fallback proposal when OpenAI is not available"""
        job_analysis = context.job_analysis
        
        proposal_parts = []
        
        # Opening
        proposal_parts.append(f"Hi there!")
        proposal_parts.append(f"")
        proposal_parts.append(f"I came across your {job_analysis.get('project_type', 'project')} posting and I'm genuinely excited about the opportunity to work on this with you.")
        
        # Skills section
        if context.matched_skills:
            proposal_parts.append(f"")
            proposal_parts.append(f"Your project aligns perfectly with my expertise in:")
            for skill in context.matched_skills[:3]:
                proposal_parts.append(f"• {skill.name} ({skill.proficiency_level}/10 proficiency)")
        
        # Portfolio section
        if context.selected_portfolio:
            proposal_parts.append(f"")
            proposal_parts.append(f"Here's some relevant work I've done:")
            for item in context.selected_portfolio[:2]:
                proposal_parts.append(f"• {item.title} - {item.results}")
        
        # Experience section
        experience_years = context.user_profile.get('experience_years', 10)
        proposal_parts.append(f"")
        proposal_parts.append(f"With {experience_years}+ years of experience, I can deliver exactly what you're looking for.")
        
        # Call to action
        proposal_parts.append(f"")
        proposal_parts.append(f"I'd love to discuss your project in more detail. When would be a good time for a quick call?")
        proposal_parts.append(f"")
        proposal_parts.append(f"Looking forward to working together!")
        
        return '\\n'.join(proposal_parts)
    
    def analyze_job_fit(self, job_description: str, user_skills: List[Skill]) -> Dict[str, Any]:
        """Analyze how well user fits the job requirements"""
        job_analysis = self.job_analyzer.analyze(job_description)
        matched_skills = self.skill_matcher.match_skills(user_skills, job_analysis.required_skills)
        
        # Calculate fit score
        required_skills = job_analysis.required_skills
        matched_skill_names = [skill.name.lower() for skill in matched_skills]
        
        fit_score = 0
        if required_skills:
            matches = sum(1 for req_skill in required_skills if any(req_skill.lower() in matched_name for matched_name in matched_skill_names))
            fit_score = int((matches / len(required_skills)) * 100)
        
        return {
            "fit_score": fit_score,
            "job_analysis": job_analysis.__dict__,
            "matched_skills": matched_skills,
            "recommendations": self._generate_recommendations(job_analysis, matched_skills)
        }
    
    def _generate_recommendations(self, job_analysis, matched_skills: List[Skill]) -> List[str]:
        """Generate recommendations for improving job fit"""
        recommendations = []
        
        required_skills = job_analysis.required_skills
        matched_skill_names = [skill.name.lower() for skill in matched_skills]
        
        # Find missing skills
        missing_skills = []
        for req_skill in required_skills:
            if not any(req_skill.lower() in matched_name for matched_name in matched_skill_names):
                missing_skills.append(req_skill)
        
        if missing_skills:
            recommendations.append(f"Consider highlighting experience with: {', '.join(missing_skills[:3])}")
        
        # Budget recommendations
        if job_analysis.budget and '$' in job_analysis.budget:
            recommendations.append("Make sure your rate aligns with the client's budget")
        
        # Timeline recommendations
        if job_analysis.urgency_level == 'urgent':
            recommendations.append("Emphasize your availability and quick turnaround time")
        
        return recommendations