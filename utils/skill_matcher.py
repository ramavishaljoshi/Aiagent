from typing import List, Dict, Tuple
from models import Skill
from dataclasses import dataclass

@dataclass
class SkillMatch:
    skill: Skill
    confidence: float
    relevance_score: int
    match_type: str  # 'exact', 'partial', 'related'

class SkillMatcher:
    def __init__(self):
        # Skill synonyms and related terms
        self.skill_synonyms = {
            'wordpress': ['wp', 'wordpress', 'woocommerce', 'gutenberg', 'elementor'],
            'shopify': ['shopify', 'liquid', 'shopify plus', 'shopify store'],
            'react': ['react', 'reactjs', 'react.js', 'next.js', 'nextjs', 'gatsby'],
            'vue': ['vue', 'vue.js', 'vuejs', 'nuxt', 'nuxt.js'],
            'angular': ['angular', 'angularjs', 'angular 2', 'typescript'],
            'javascript': ['javascript', 'js', 'typescript', 'ts', 'node.js', 'nodejs', 'es6'],
            'python': ['python', 'django', 'flask', 'fastapi', 'pyramid', 'py'],
            'php': ['php', 'laravel', 'symfony', 'codeigniter', 'zend'],
            'mobile': ['mobile', 'ios', 'android', 'react native', 'flutter', 'swift', 'kotlin'],
            'automation': ['automation', 'n8n', 'zapier', 'workflow', 'make.com', 'integromat'],
            'database': ['mysql', 'postgresql', 'mongodb', 'redis', 'database', 'sql'],
            'cloud': ['aws', 'azure', 'google cloud', 'heroku', 'docker', 'kubernetes'],
            'frontend': ['frontend', 'front-end', 'ui', 'ux', 'css', 'html'],
            'backend': ['backend', 'back-end', 'api', 'rest', 'graphql'],
            'ecommerce': ['ecommerce', 'e-commerce', 'online store', 'shopping', 'woocommerce'],
            'seo': ['seo', 'search engine optimization', 'sem', 'google analytics'],
            'crm': ['crm', 'salesforce', 'hubspot', 'zoho', 'customer management'],
            'data': ['data science', 'machine learning', 'ai', 'analytics', 'visualization']
        }
        
        # Skill relationships (related skills)
        self.skill_relationships = {
            'react': ['javascript', 'frontend', 'node.js'],
            'vue': ['javascript', 'frontend', 'node.js'],
            'angular': ['javascript', 'typescript', 'frontend'],
            'wordpress': ['php', 'mysql', 'javascript', 'css'],
            'shopify': ['liquid', 'javascript', 'css', 'ecommerce'],
            'django': ['python', 'backend', 'database'],
            'flask': ['python', 'backend', 'api'],
            'laravel': ['php', 'backend', 'mysql'],
            'node.js': ['javascript', 'backend', 'api'],
            'mysql': ['database', 'sql', 'backend'],
            'postgresql': ['database', 'sql', 'backend'],
            'mongodb': ['database', 'nosql', 'backend'],
            'aws': ['cloud', 'devops', 'backend'],
            'docker': ['devops', 'cloud', 'backend'],
            'n8n': ['automation', 'workflow', 'integration'],
            'zapier': ['automation', 'workflow', 'integration']
        }
    
    def match_skills(self, user_skills: List[Skill], required_skills: List[str]) -> List[Skill]:
        """Match user skills to job requirements"""
        if not user_skills or not required_skills:
            return []
        
        skill_matches = []
        
        for user_skill in user_skills:
            if not user_skill.is_enabled:
                continue
            
            match_result = self._calculate_skill_match(user_skill, required_skills)
            if match_result:
                skill_matches.append(match_result)
        
        # Sort by relevance score and confidence
        skill_matches.sort(key=lambda x: (x.relevance_score, x.confidence), reverse=True)
        
        # Return the actual skills
        return [match.skill for match in skill_matches]
    
    def _calculate_skill_match(self, user_skill: Skill, required_skills: List[str]) -> SkillMatch:
        """Calculate how well a user skill matches job requirements"""
        user_skill_name = user_skill.name.lower()
        best_match = None
        best_confidence = 0
        best_relevance = 0
        best_match_type = 'none'
        
        for req_skill in required_skills:
            req_skill_lower = req_skill.lower()
            
            # Check for exact match
            if user_skill_name == req_skill_lower:
                confidence = 1.0
                relevance = 10
                match_type = 'exact'
            
            # Check for synonym match
            elif self._is_synonym_match(user_skill_name, req_skill_lower):
                confidence = 0.9
                relevance = 9
                match_type = 'exact'
            
            # Check for partial match
            elif req_skill_lower in user_skill_name or user_skill_name in req_skill_lower:
                confidence = 0.8
                relevance = 8
                match_type = 'partial'
            
            # Check for related skill match
            elif self._is_related_skill(user_skill_name, req_skill_lower):
                confidence = 0.6
                relevance = 6
                match_type = 'related'
            
            # Check for keyword match
            elif self._has_keyword_match(user_skill_name, req_skill_lower):
                confidence = 0.4
                relevance = 4
                match_type = 'partial'
            
            else:
                continue
            
            # Update best match if this is better
            if confidence > best_confidence:
                best_confidence = confidence
                best_relevance = relevance
                best_match_type = match_type
                best_match = req_skill
        
        if best_match:
            # Adjust confidence based on proficiency level
            proficiency_multiplier = user_skill.proficiency_level / 10.0
            adjusted_confidence = best_confidence * proficiency_multiplier
            
            # Adjust relevance based on projects completed
            project_bonus = min(2, user_skill.projects_completed // 5)
            adjusted_relevance = best_relevance + project_bonus
            
            return SkillMatch(
                skill=user_skill,
                confidence=adjusted_confidence,
                relevance_score=adjusted_relevance,
                match_type=best_match_type
            )
        
        return None
    
    def _is_synonym_match(self, user_skill: str, req_skill: str) -> bool:
        """Check if skills are synonyms"""
        for skill_group, synonyms in self.skill_synonyms.items():
            if user_skill in synonyms and req_skill in synonyms:
                return True
        return False
    
    def _is_related_skill(self, user_skill: str, req_skill: str) -> bool:
        """Check if skills are related"""
        # Check if user skill is related to required skill
        if user_skill in self.skill_relationships:
            if req_skill in self.skill_relationships[user_skill]:
                return True
        
        # Check if required skill is related to user skill
        if req_skill in self.skill_relationships:
            if user_skill in self.skill_relationships[req_skill]:
                return True
        
        # Check if both skills are in the same synonym group
        for skill_group, synonyms in self.skill_synonyms.items():
            if user_skill in synonyms and req_skill in synonyms:
                return True
        
        return False
    
    def _has_keyword_match(self, user_skill: str, req_skill: str) -> bool:
        """Check for keyword matches"""
        user_words = set(user_skill.split())
        req_words = set(req_skill.split())
        
        # Check for common words
        common_words = user_words.intersection(req_words)
        if common_words:
            # Filter out common words that don't indicate skill relevance
            ignored_words = {'and', 'or', 'with', 'for', 'in', 'on', 'at', 'to', 'the', 'a', 'an'}
            meaningful_matches = common_words - ignored_words
            return len(meaningful_matches) > 0
        
        return False
    
    def get_skill_gap_analysis(self, user_skills: List[Skill], required_skills: List[str]) -> Dict:
        """Analyze skill gaps between user and job requirements"""
        matched_skills = self.match_skills(user_skills, required_skills)
        matched_skill_names = [skill.name.lower() for skill in matched_skills]
        
        # Find missing skills
        missing_skills = []
        for req_skill in required_skills:
            if not any(self._is_skill_covered(req_skill.lower(), matched_skill_names)):
                missing_skills.append(req_skill)
        
        # Find skill strengths
        skill_strengths = []
        for skill in user_skills:
            if skill.proficiency_level >= 8 and skill.projects_completed >= 5:
                skill_strengths.append(skill.name)
        
        # Calculate match percentage
        total_required = len(required_skills)
        total_matched = len(required_skills) - len(missing_skills)
        match_percentage = (total_matched / total_required * 100) if total_required > 0 else 0
        
        return {
            'match_percentage': round(match_percentage, 1),
            'matched_skills': [skill.name for skill in matched_skills],
            'missing_skills': missing_skills,
            'skill_strengths': skill_strengths,
            'recommendations': self._generate_skill_recommendations(missing_skills, matched_skills)
        }
    
    def _is_skill_covered(self, req_skill: str, user_skill_names: List[str]) -> bool:
        """Check if a required skill is covered by user skills"""
        for user_skill in user_skill_names:
            if (req_skill == user_skill or 
                self._is_synonym_match(user_skill, req_skill) or
                self._is_related_skill(user_skill, req_skill)):
                return True
        return False
    
    def _generate_skill_recommendations(self, missing_skills: List[str], matched_skills: List[Skill]) -> List[str]:
        """Generate recommendations for skill improvement"""
        recommendations = []
        
        if missing_skills:
            # Prioritize most important missing skills
            high_priority_missing = missing_skills[:3]
            recommendations.append(f"Consider highlighting any experience with: {', '.join(high_priority_missing)}")
        
        # Recommend improving proficiency of matched skills
        low_proficiency_matches = [skill for skill in matched_skills if skill.proficiency_level < 7]
        if low_proficiency_matches:
            skill_names = [skill.name for skill in low_proficiency_matches[:2]]
            recommendations.append(f"Consider improving proficiency in: {', '.join(skill_names)}")
        
        # Recommend getting more project experience
        low_experience_matches = [skill for skill in matched_skills if skill.projects_completed < 3]
        if low_experience_matches:
            recommendations.append("Consider completing more projects to build portfolio strength")
        
        return recommendations
    
    def get_skill_recommendations_for_job(self, job_description: str, user_skills: List[Skill]) -> Dict:
        """Get skill-based recommendations for a specific job"""
        # This would typically integrate with JobAnalyzer
        # For now, we'll provide basic recommendations
        
        job_lower = job_description.lower()
        relevant_skills = []
        
        # Find skills mentioned in job description
        for skill in user_skills:
            if skill.name.lower() in job_lower:
                relevant_skills.append(skill)
        
        # Generate recommendations
        recommendations = {
            'highlight_skills': [skill.name for skill in relevant_skills if skill.proficiency_level >= 7],
            'improve_skills': [skill.name for skill in relevant_skills if skill.proficiency_level < 7],
            'missing_opportunities': self._find_missing_opportunities(job_lower, user_skills)
        }
        
        return recommendations
    
    def _find_missing_opportunities(self, job_description: str, user_skills: List[Skill]) -> List[str]:
        """Find skills mentioned in job that user doesn't have"""
        user_skill_names = [skill.name.lower() for skill in user_skills]
        opportunities = []
        
        # Check for skills mentioned in job that user doesn't have
        for skill_group, synonyms in self.skill_synonyms.items():
            for synonym in synonyms:
                if synonym in job_description and skill_group not in user_skill_names:
                    opportunities.append(skill_group)
                    break
        
        return opportunities[:5]  # Return top 5 opportunities