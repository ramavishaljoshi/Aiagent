import re
import json
from typing import Dict, Any, List
from datetime import datetime
import time
from .base_agent import BaseAgent, AgentResponse, AgentMessage
from llm_client import call_llm

class JobAnalysisAgent(BaseAgent):
    """Agent responsible for analyzing Upwork job descriptions and extracting key insights"""
    
    def __init__(self, llm_client=None):
        super().__init__(
            name="job_analysis_agent",
            description="Analyzes job descriptions to extract requirements, client context, and project details",
            llm_client=llm_client
        )
        self.analysis_cache = {}
    
    async def process(self, request: Dict[str, Any]) -> AgentResponse:
        """Process job analysis request"""
        start_time = time.time()
        
        try:
            job_description = request.get("job_description", "")
            job_title = request.get("job_title", "")
            
            if not job_description:
                return AgentResponse(
                    success=False,
                    data={},
                    confidence=0.0,
                    execution_time=time.time() - start_time,
                    errors=["Job description is required"]
                )
            
            # Check cache first
            cache_key = hash(job_description)
            if cache_key in self.analysis_cache:
                cached_result = self.analysis_cache[cache_key]
                return AgentResponse(
                    success=True,
                    data=cached_result,
                    confidence=0.9,
                    execution_time=time.time() - start_time,
                    metadata={"cached": True}
                )
            
            # Perform analysis
            analysis_result = await self._analyze_job(job_description, job_title)
            
            # Cache the result
            self.analysis_cache[cache_key] = analysis_result
            
            success = analysis_result is not None
            self.update_metrics(success, time.time() - start_time)
            
            return AgentResponse(
                success=success,
                data=analysis_result or {},
                confidence=0.85 if success else 0.0,
                execution_time=time.time() - start_time
            )
            
        except Exception as e:
            self.logger.error(f"Job analysis failed: {e}")
            self.update_metrics(False, time.time() - start_time)
            return AgentResponse(
                success=False,
                data={},
                confidence=0.0,
                execution_time=time.time() - start_time,
                errors=[str(e)]
            )
    
    async def _analyze_job(self, job_description: str, job_title: str) -> Dict[str, Any]:
        """Analyze job description using LLM and pattern matching"""
        
        # Basic pattern matching for quick insights
        basic_analysis = self._extract_basic_patterns(job_description)
        
        # LLM-based deep analysis
        deep_analysis = await self._llm_analysis(job_description, job_title)
        
        # Combine results
        return {
            **basic_analysis,
            **deep_analysis,
            "analysis_timestamp": datetime.utcnow().isoformat()
        }
    
    def _extract_basic_patterns(self, job_description: str) -> Dict[str, Any]:
        """Extract basic information using regex patterns"""
        
        # Budget patterns
        budget_patterns = [
            r'\$(\d+(?:,\d{3})*(?:\.\d{2})?)\s*-\s*\$(\d+(?:,\d{3})*(?:\.\d{2})?)',
            r'\$(\d+(?:,\d{3})*(?:\.\d{2})?)',
            r'budget.*?(\d+)',
            r'(\d+)\s*dollars?',
        ]
        
        budget_info = {"min": None, "max": None, "type": "unknown"}
        for pattern in budget_patterns:
            matches = re.findall(pattern, job_description.lower())
            if matches:
                if len(matches[0]) == 2:  # Range found
                    budget_info["min"] = matches[0][0].replace(',', '')
                    budget_info["max"] = matches[0][1].replace(',', '')
                    budget_info["type"] = "range"
                else:  # Single amount
                    budget_info["min"] = matches[0].replace(',', '')
                    budget_info["type"] = "fixed"
                break
        
        # Timeline patterns
        timeline_patterns = [
            r'(\d+)\s*weeks?',
            r'(\d+)\s*months?',
            r'(\d+)\s*days?',
            r'deadline.*?(\d+)',
            r'asap|urgent|immediately',
            r'ongoing|long.?term'
        ]
        
        timeline_info = {"duration": None, "urgency": "normal"}
        for pattern in timeline_patterns:
            matches = re.findall(pattern, job_description.lower())
            if matches:
                if pattern.endswith('asap|urgent|immediately'):
                    timeline_info["urgency"] = "high"
                elif pattern.endswith('ongoing|long.?term'):
                    timeline_info["duration"] = "ongoing"
                else:
                    timeline_info["duration"] = matches[0]
                break
        
        # Technology keywords
        tech_keywords = [
            'wordpress', 'shopify', 'react', 'angular', 'vue', 'javascript', 'python',
            'php', 'nodejs', 'django', 'laravel', 'mysql', 'mongodb', 'aws', 'docker',
            'kubernetes', 'api', 'rest', 'graphql', 'mobile', 'ios', 'android',
            'flutter', 'react native', 'woocommerce', 'magento', 'drupal'
        ]
        
        mentioned_technologies = []
        for tech in tech_keywords:
            if tech.lower() in job_description.lower():
                mentioned_technologies.append(tech)
        
        # Project type classification
        project_types = {
            'ecommerce': ['shop', 'store', 'ecommerce', 'e-commerce', 'woocommerce', 'shopify', 'magento'],
            'website': ['website', 'web', 'site', 'landing', 'homepage'],
            'mobile': ['mobile', 'app', 'ios', 'android', 'flutter', 'react native'],
            'api': ['api', 'backend', 'server', 'database', 'rest', 'graphql'],
            'automation': ['automation', 'script', 'bot', 'cron', 'scheduled']
        }
        
        detected_project_type = "general"
        for ptype, keywords in project_types.items():
            if any(keyword in job_description.lower() for keyword in keywords):
                detected_project_type = ptype
                break
        
        return {
            "budget": budget_info,
            "timeline": timeline_info,
            "technologies": mentioned_technologies,
            "project_type": detected_project_type,
            "text_length": len(job_description),
            "word_count": len(job_description.split())
        }
    
    async def _llm_analysis(self, job_description: str, job_title: str) -> Dict[str, Any]:
        """Use LLM for deeper analysis"""
        
        prompt = f"""
Analyze this Upwork job posting and extract key insights in JSON format:

Job Title: {job_title}
Job Description: {job_description}

Please analyze and return a JSON object with the following structure:
{{
    "client_experience_level": "beginner|intermediate|experienced",
    "project_complexity": "simple|moderate|complex",
    "communication_style": "formal|casual|technical",
    "key_requirements": ["requirement1", "requirement2", "..."],
    "pain_points": ["pain1", "pain2", "..."],
    "success_criteria": ["criteria1", "criteria2", "..."],
    "red_flags": ["flag1", "flag2", "..."],
    "opportunity_score": 0.0-1.0,
    "competition_level": "low|medium|high",
    "client_type": "individual|startup|small_business|enterprise",
    "project_scope": "one_time|ongoing|milestone_based",
    "required_skills": ["skill1", "skill2", "..."],
    "nice_to_have_skills": ["skill1", "skill2", "..."],
    "deliverables": ["deliverable1", "deliverable2", "..."]
}}

Focus on being accurate and helpful for crafting a winning proposal.
"""
        
        try:
            response = call_llm(prompt, llm_id="gpt-4")
            # Try to parse JSON from response
            json_start = response.find('{')
            json_end = response.rfind('}') + 1
            if json_start != -1 and json_end != -1:
                json_str = response[json_start:json_end]
                return json.loads(json_str)
            else:
                # Fallback to basic analysis
                return self._fallback_analysis(job_description)
        except Exception as e:
            self.logger.error(f"LLM analysis failed: {e}")
            return self._fallback_analysis(job_description)
    
    def _fallback_analysis(self, job_description: str) -> Dict[str, Any]:
        """Fallback analysis when LLM fails"""
        return {
            "client_experience_level": "intermediate",
            "project_complexity": "moderate",
            "communication_style": "professional",
            "key_requirements": [],
            "pain_points": [],
            "success_criteria": [],
            "red_flags": [],
            "opportunity_score": 0.5,
            "competition_level": "medium",
            "client_type": "small_business",
            "project_scope": "one_time",
            "required_skills": [],
            "nice_to_have_skills": [],
            "deliverables": []
        }
    
    def get_capabilities(self) -> List[str]:
        """Return list of capabilities"""
        return [
            "job_description_analysis",
            "budget_extraction",
            "timeline_analysis", 
            "technology_detection",
            "project_type_classification",
            "client_profiling",
            "risk_assessment"
        ]
    
    def handle_message(self, message: AgentMessage) -> AgentResponse:
        """Handle incoming messages"""
        if message.message_type == "analyze_job":
            return self.process(message.content)
        else:
            return AgentResponse(
                success=False,
                data={},
                confidence=0.0,
                execution_time=0.0,
                errors=[f"Unknown message type: {message.message_type}"]
            )