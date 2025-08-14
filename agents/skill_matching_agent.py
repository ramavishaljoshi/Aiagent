import time
from typing import Dict, Any, List, Tuple
from sqlalchemy.orm import Session
from .base_agent import BaseAgent, AgentResponse, AgentMessage
from models import User, Skill

class SkillMatchingAgent(BaseAgent):
    """Agent responsible for matching user skills to job requirements"""
    
    def __init__(self, llm_client=None):
        super().__init__(
            name="skill_matching_agent",
            description="Matches user skills to job requirements and calculates compatibility scores",
            llm_client=llm_client
        )
        self.skill_synonyms = {
            'javascript': ['js', 'ecmascript', 'nodejs', 'node.js', 'typescript'],
            'python': ['django', 'flask', 'fastapi', 'pandas', 'numpy'],
            'wordpress': ['wp', 'woocommerce', 'elementor', 'gutenberg'],
            'shopify': ['liquid', 'shopify plus', 'shopify app'],
            'react': ['reactjs', 'react.js', 'next.js', 'nextjs', 'gatsby'],
            'mobile': ['ios', 'android', 'flutter', 'react native', 'xamarin'],
            'database': ['mysql', 'postgresql', 'mongodb', 'sqlite', 'redis'],
            'cloud': ['aws', 'azure', 'gcp', 'google cloud', 'heroku'],
            'api': ['rest', 'restful', 'graphql', 'soap', 'webhook']
        }
    
    async def process(self, request: Dict[str, Any]) -> AgentResponse:
        """Process skill matching request"""
        start_time = time.time()
        
        try:
            user_id = request.get("user_id")
            required_skills = request.get("required_skills", [])
            nice_to_have_skills = request.get("nice_to_have_skills", [])
            db_session = request.get("db_session")
            
            if not user_id or not db_session:
                return AgentResponse(
                    success=False,
                    data={},
                    confidence=0.0,
                    execution_time=time.time() - start_time,
                    errors=["User ID and database session are required"]
                )
            
            # Get user skills
            user_skills = db_session.query(Skill).filter_by(
                user_id=user_id, 
                is_enabled=True
            ).all()
            
            # Perform skill matching
            matching_result = self._match_skills(
                user_skills, 
                required_skills, 
                nice_to_have_skills
            )
            
            # Calculate overall compatibility score
            compatibility_score = self._calculate_compatibility(matching_result)
            
            result = {
                "skill_matches": matching_result,
                "compatibility_score": compatibility_score,
                "recommendations": self._generate_recommendations(matching_result),
                "missing_skills": matching_result["missing_required"],
                "skill_gaps": self._identify_skill_gaps(matching_result)
            }
            
            success = True
            self.update_metrics(success, time.time() - start_time)
            
            return AgentResponse(
                success=success,
                data=result,
                confidence=0.9,
                execution_time=time.time() - start_time
            )
            
        except Exception as e:
            self.logger.error(f"Skill matching failed: {e}")
            self.update_metrics(False, time.time() - start_time)
            return AgentResponse(
                success=False,
                data={},
                confidence=0.0,
                execution_time=time.time() - start_time,
                errors=[str(e)]
            )
    
    def _match_skills(self, user_skills: List[Skill], required_skills: List[str], 
                     nice_to_have_skills: List[str]) -> Dict[str, Any]:
        """Match user skills against job requirements"""
        
        # Convert user skills to searchable format
        user_skill_data = []
        for skill in user_skills:
            user_skill_data.append({
                "name": skill.name.lower(),
                "proficiency": skill.proficiency_level,
                "projects": skill.projects_completed,
                "original": skill
            })
        
        # Normalize skill names for better matching
        required_normalized = [self._normalize_skill(skill) for skill in required_skills]
        nice_to_have_normalized = [self._normalize_skill(skill) for skill in nice_to_have_skills]
        
        # Find matches
        matched_required = []
        matched_nice_to_have = []
        missing_required = []
        missing_nice_to_have = []
        
        # Check required skills
        for req_skill in required_normalized:
            match = self._find_skill_match(req_skill, user_skill_data)
            if match:
                matched_required.append({
                    "required_skill": req_skill["original"],
                    "user_skill": match["original"],
                    "proficiency": match["proficiency"],
                    "projects": match["projects"],
                    "match_strength": req_skill["match_strength"]
                })
            else:
                missing_required.append(req_skill["original"])
        
        # Check nice-to-have skills
        for nice_skill in nice_to_have_normalized:
            match = self._find_skill_match(nice_skill, user_skill_data)
            if match:
                matched_nice_to_have.append({
                    "required_skill": nice_skill["original"],
                    "user_skill": match["original"],
                    "proficiency": match["proficiency"],
                    "projects": match["projects"],
                    "match_strength": nice_skill["match_strength"]
                })
            else:
                missing_nice_to_have.append(nice_skill["original"])
        
        return {
            "matched_required": matched_required,
            "matched_nice_to_have": matched_nice_to_have,
            "missing_required": missing_required,
            "missing_nice_to_have": missing_nice_to_have,
            "total_required": len(required_skills),
            "total_nice_to_have": len(nice_to_have_skills),
            "required_match_rate": len(matched_required) / max(len(required_skills), 1),
            "nice_to_have_match_rate": len(matched_nice_to_have) / max(len(nice_to_have_skills), 1)
        }
    
    def _normalize_skill(self, skill: str) -> Dict[str, Any]:
        """Normalize skill name and find synonyms"""
        skill_lower = skill.lower().strip()
        
        # Find base skill and synonyms
        base_skill = skill_lower
        synonyms = [skill_lower]
        match_strength = 1.0
        
        for main_skill, skill_synonyms in self.skill_synonyms.items():
            if skill_lower == main_skill:
                synonyms.extend(skill_synonyms)
                break
            elif skill_lower in skill_synonyms:
                base_skill = main_skill
                synonyms = [main_skill] + skill_synonyms
                match_strength = 0.9
                break
        
        return {
            "original": skill,
            "normalized": base_skill,
            "synonyms": synonyms,
            "match_strength": match_strength
        }
    
    def _find_skill_match(self, required_skill: Dict[str, Any], 
                         user_skills: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Find if user has a matching skill"""
        
        # Direct match
        for user_skill in user_skills:
            if user_skill["name"] == required_skill["normalized"]:
                return user_skill
        
        # Synonym match
        for user_skill in user_skills:
            if user_skill["name"] in required_skill["synonyms"]:
                return user_skill
        
        # Partial match (substring)
        for user_skill in user_skills:
            if (required_skill["normalized"] in user_skill["name"] or 
                user_skill["name"] in required_skill["normalized"]):
                return user_skill
        
        return None
    
    def _calculate_compatibility(self, matching_result: Dict[str, Any]) -> float:
        """Calculate overall compatibility score"""
        
        required_weight = 0.7
        nice_to_have_weight = 0.3
        
        # Base score from required skills
        required_score = matching_result["required_match_rate"]
        
        # Bonus from nice-to-have skills
        nice_to_have_score = matching_result["nice_to_have_match_rate"]
        
        # Proficiency bonus
        proficiency_bonus = 0.0
        total_matches = len(matching_result["matched_required"]) + len(matching_result["matched_nice_to_have"])
        
        if total_matches > 0:
            avg_proficiency = sum(
                match["proficiency"] for match in 
                matching_result["matched_required"] + matching_result["matched_nice_to_have"]
            ) / total_matches
            proficiency_bonus = (avg_proficiency - 5) * 0.1  # Normalize around skill level 5
        
        # Calculate final score
        base_score = (required_score * required_weight) + (nice_to_have_score * nice_to_have_weight)
        final_score = min(1.0, base_score + proficiency_bonus)
        
        return round(final_score, 2)
    
    def _generate_recommendations(self, matching_result: Dict[str, Any]) -> List[str]:
        """Generate recommendations based on skill matching"""
        recommendations = []
        
        # High match rate
        if matching_result["required_match_rate"] >= 0.8:
            recommendations.append("Excellent skill match! Highlight your expertise in the proposal.")
        
        # Medium match rate
        elif matching_result["required_match_rate"] >= 0.6:
            recommendations.append("Good skill match. Focus on your strongest matching skills.")
        
        # Low match rate
        else:
            recommendations.append("Limited skill match. Consider learning missing skills or focus on transferable experience.")
        
        # Missing critical skills
        if matching_result["missing_required"]:
            recommendations.append(f"Consider acquiring these skills: {', '.join(matching_result['missing_required'][:3])}")
        
        # High proficiency bonus
        high_proficiency_skills = [
            match for match in matching_result["matched_required"] 
            if match["proficiency"] >= 8
        ]
        if high_proficiency_skills:
            skill_names = [match["user_skill"].name for match in high_proficiency_skills]
            recommendations.append(f"Emphasize your expertise in: {', '.join(skill_names)}")
        
        return recommendations
    
    def _identify_skill_gaps(self, matching_result: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Identify specific skill gaps and learning opportunities"""
        gaps = []
        
        for missing_skill in matching_result["missing_required"]:
            gap = {
                "skill": missing_skill,
                "priority": "high",
                "reason": "Required for job",
                "learning_resources": self._get_learning_resources(missing_skill)
            }
            gaps.append(gap)
        
        for missing_skill in matching_result["missing_nice_to_have"]:
            gap = {
                "skill": missing_skill,
                "priority": "medium",
                "reason": "Nice to have",
                "learning_resources": self._get_learning_resources(missing_skill)
            }
            gaps.append(gap)
        
        return gaps
    
    def _get_learning_resources(self, skill: str) -> List[str]:
        """Get learning resources for a skill"""
        resources = {
            "javascript": ["MDN Web Docs", "JavaScript.info", "FreeCodeCamp"],
            "python": ["Python.org Tutorial", "Automate the Boring Stuff", "Real Python"],
            "react": ["React Documentation", "React Tutorial", "Scrimba React Course"],
            "wordpress": ["WordPress Codex", "WPBeginner", "WordPress.tv"],
            "shopify": ["Shopify Partners", "Shopify Academy", "Liquid Documentation"]
        }
        
        return resources.get(skill.lower(), ["Google Search", "YouTube Tutorials", "Online Courses"])
    
    def get_capabilities(self) -> List[str]:
        """Return list of capabilities"""
        return [
            "skill_matching",
            "compatibility_scoring",
            "skill_gap_analysis",
            "learning_recommendations",
            "proficiency_assessment"
        ]
    
    def handle_message(self, message: AgentMessage) -> AgentResponse:
        """Handle incoming messages"""
        if message.message_type == "match_skills":
            return self.process(message.content)
        else:
            return AgentResponse(
                success=False,
                data={},
                confidence=0.0,
                execution_time=0.0,
                errors=[f"Unknown message type: {message.message_type}"]
            )