import time
from typing import Dict, Any, List, Tuple
from sqlalchemy.orm import Session
from .base_agent import BaseAgent, AgentResponse, AgentMessage
from models import User, PortfolioItem
from llm_client import call_llm

class PortfolioCuratorAgent(BaseAgent):
    """Agent responsible for selecting and curating relevant portfolio items for proposals"""
    
    def __init__(self, llm_client=None):
        super().__init__(
            name="portfolio_curator_agent",
            description="Selects and curates the most relevant portfolio items for each proposal",
            llm_client=llm_client
        )
        self.selection_cache = {}
    
    async def process(self, request: Dict[str, Any]) -> AgentResponse:
        """Process portfolio curation request"""
        start_time = time.time()
        
        try:
            user_id = request.get("user_id")
            job_analysis = request.get("job_analysis", {})
            skill_matches = request.get("skill_matches", {})
            max_items = request.get("max_items", 3)
            db_session = request.get("db_session")
            
            if not user_id or not db_session:
                return AgentResponse(
                    success=False,
                    data={},
                    confidence=0.0,
                    execution_time=time.time() - start_time,
                    errors=["User ID and database session are required"]
                )
            
            # Get user portfolio items
            portfolio_items = db_session.query(PortfolioItem).filter_by(
                user_id=user_id
            ).all()
            
            if not portfolio_items:
                return AgentResponse(
                    success=True,
                    data={
                        "selected_items": [],
                        "selection_rationale": "No portfolio items available"
                    },
                    confidence=0.5,
                    execution_time=time.time() - start_time
                )
            
            # Select most relevant items
            selected_items = await self._select_relevant_items(
                portfolio_items, 
                job_analysis, 
                skill_matches, 
                max_items
            )
            
            # Generate presentation strategy
            presentation_strategy = self._generate_presentation_strategy(
                selected_items, 
                job_analysis
            )
            
            result = {
                "selected_items": selected_items,
                "presentation_strategy": presentation_strategy,
                "selection_rationale": self._generate_selection_rationale(selected_items),
                "portfolio_strength": self._assess_portfolio_strength(selected_items, job_analysis)
            }
            
            success = True
            self.update_metrics(success, time.time() - start_time)
            
            return AgentResponse(
                success=success,
                data=result,
                confidence=0.85,
                execution_time=time.time() - start_time
            )
            
        except Exception as e:
            self.logger.error(f"Portfolio curation failed: {e}")
            self.update_metrics(False, time.time() - start_time)
            return AgentResponse(
                success=False,
                data={},
                confidence=0.0,
                execution_time=time.time() - start_time,
                errors=[str(e)]
            )
    
    async def _select_relevant_items(self, portfolio_items: List[PortfolioItem], 
                                   job_analysis: Dict[str, Any], 
                                   skill_matches: Dict[str, Any], 
                                   max_items: int) -> List[Dict[str, Any]]:
        """Select most relevant portfolio items"""
        
        # Score each portfolio item
        scored_items = []
        for item in portfolio_items:
            score = self._calculate_relevance_score(item, job_analysis, skill_matches)
            scored_items.append({
                "item": item,
                "score": score,
                "relevance_factors": self._get_relevance_factors(item, job_analysis)
            })
        
        # Sort by score and select top items
        scored_items.sort(key=lambda x: x["score"], reverse=True)
        
        # Apply diversity filter to avoid similar projects
        selected_items = self._apply_diversity_filter(scored_items, max_items)
        
        # Add presentation details
        for selected in selected_items:
            selected["presentation_angle"] = await self._determine_presentation_angle(
                selected["item"], 
                job_analysis
            )
        
        return selected_items
    
    def _calculate_relevance_score(self, item: PortfolioItem, 
                                 job_analysis: Dict[str, Any], 
                                 skill_matches: Dict[str, Any]) -> float:
        """Calculate relevance score for portfolio item"""
        
        score = 0.0
        
        # Technology match score (40%)
        job_technologies = job_analysis.get("technologies", [])
        if item.technologies:
            item_tech = [tech.lower() for tech in item.technologies]
            job_tech = [tech.lower() for tech in job_technologies]
            
            matches = sum(1 for tech in job_tech if tech in item_tech)
            if job_tech:
                tech_score = matches / len(job_tech)
                score += tech_score * 0.4
        
        # Project type match (30%)
        project_type = job_analysis.get("project_type", "")
        if project_type and item.technologies:
            type_keywords = {
                "ecommerce": ["shopify", "woocommerce", "magento", "stripe", "paypal"],
                "website": ["wordpress", "drupal", "html", "css", "javascript"],
                "mobile": ["ios", "android", "flutter", "react native"],
                "api": ["rest", "graphql", "backend", "server"],
                "automation": ["python", "script", "automation", "cron"]
            }
            
            if project_type in type_keywords:
                keywords = type_keywords[project_type]
                item_tech_lower = [tech.lower() for tech in item.technologies]
                matches = sum(1 for keyword in keywords if keyword in item_tech_lower)
                if keywords:
                    score += (matches / len(keywords)) * 0.3
        
        # Results and impact (20%)
        if item.results and len(item.results) > 50:  # Substantial results description
            score += 0.15
            
            # Look for quantifiable results
            if any(char.isdigit() for char in item.results):
                score += 0.05
        
        # Recency and quality indicators (10%)
        if item.is_featured:
            score += 0.05
        
        if item.client_rating and item.client_rating >= 4:
            score += 0.03
        
        if item.testimonial:
            score += 0.02
        
        return min(1.0, score)
    
    def _get_relevance_factors(self, item: PortfolioItem, 
                             job_analysis: Dict[str, Any]) -> List[str]:
        """Get list of relevance factors for an item"""
        factors = []
        
        # Technology matches
        job_technologies = job_analysis.get("technologies", [])
        if item.technologies:
            item_tech = [tech.lower() for tech in item.technologies]
            job_tech = [tech.lower() for tech in job_technologies]
            matches = [tech for tech in job_tech if tech in item_tech]
            if matches:
                factors.append(f"Technology match: {', '.join(matches)}")
        
        # Project type alignment
        project_type = job_analysis.get("project_type", "")
        if project_type and item.technologies:
            factors.append(f"Project type alignment: {project_type}")
        
        # Strong results
        if item.results and any(char.isdigit() for char in item.results):
            factors.append("Quantifiable results")
        
        # High client satisfaction
        if item.client_rating and item.client_rating >= 4:
            factors.append(f"High client rating: {item.client_rating}/5")
        
        # Client testimonial
        if item.testimonial:
            factors.append("Client testimonial available")
        
        # Featured work
        if item.is_featured:
            factors.append("Featured portfolio item")
        
        return factors
    
    def _apply_diversity_filter(self, scored_items: List[Dict[str, Any]], 
                              max_items: int) -> List[Dict[str, Any]]:
        """Apply diversity filter to avoid selecting similar projects"""
        
        if len(scored_items) <= max_items:
            return scored_items
        
        selected = []
        used_technologies = set()
        
        # First, select the highest-scoring item
        if scored_items:
            selected.append(scored_items[0])
            if scored_items[0]["item"].technologies:
                used_technologies.update(
                    tech.lower() for tech in scored_items[0]["item"].technologies
                )
        
        # Select remaining items with diversity consideration
        for item_data in scored_items[1:]:
            if len(selected) >= max_items:
                break
            
            item = item_data["item"]
            
            # Check technology overlap
            if item.technologies:
                item_tech = set(tech.lower() for tech in item.technologies)
                overlap = len(item_tech & used_technologies)
                diversity_score = 1.0 - (overlap / len(item_tech))
                
                # Adjust score based on diversity
                adjusted_score = item_data["score"] * (0.7 + 0.3 * diversity_score)
                item_data["adjusted_score"] = adjusted_score
                
                # Add if it's different enough or score is very high
                if diversity_score > 0.3 or item_data["score"] > 0.8:
                    selected.append(item_data)
                    used_technologies.update(item_tech)
        
        return selected
    
    async def _determine_presentation_angle(self, item: PortfolioItem, 
                                          job_analysis: Dict[str, Any]) -> str:
        """Determine how to present this portfolio item"""
        
        # Use LLM to determine best presentation angle
        prompt = f"""
Given this portfolio item and job context, suggest the best presentation angle:

Portfolio Item:
- Title: {item.title}
- Description: {item.description}
- Technologies: {item.technologies}
- Results: {item.results}
- Client Rating: {item.client_rating}/5

Job Context:
- Project Type: {job_analysis.get('project_type', '')}
- Key Requirements: {job_analysis.get('key_requirements', [])}
- Client Pain Points: {job_analysis.get('pain_points', [])}

Provide a brief presentation angle (1-2 sentences) that highlights why this project is relevant.
Focus on specific outcomes, technical alignment, or problem-solving approach.
"""
        
        try:
            response = call_llm(prompt, llm_id="gpt-4")
            return response.strip()
        except Exception as e:
            self.logger.error(f"Failed to determine presentation angle: {e}")
            return f"Relevant experience with {', '.join(item.technologies or [])}"
    
    def _generate_presentation_strategy(self, selected_items: List[Dict[str, Any]], 
                                      job_analysis: Dict[str, Any]) -> Dict[str, Any]:
        """Generate overall presentation strategy"""
        
        if not selected_items:
            return {
                "approach": "skills_based",
                "message": "Focus on technical skills and learning ability"
            }
        
        # Determine primary presentation approach
        high_relevance_items = [item for item in selected_items if item["score"] > 0.7]
        
        if len(high_relevance_items) >= 2:
            approach = "expertise_demonstration"
            message = "Lead with strong relevant experience"
        elif len(high_relevance_items) == 1:
            approach = "mixed_experience"
            message = "Lead with best match, support with related experience"
        else:
            approach = "transferable_skills"
            message = "Focus on transferable skills and adaptability"
        
        return {
            "approach": approach,
            "message": message,
            "item_order": [item["item"].id for item in selected_items],
            "emphasis_points": self._get_emphasis_points(selected_items, job_analysis)
        }
    
    def _get_emphasis_points(self, selected_items: List[Dict[str, Any]], 
                           job_analysis: Dict[str, Any]) -> List[str]:
        """Get key points to emphasize based on selected items"""
        
        emphasis_points = []
        
        # Technology expertise
        all_technologies = set()
        for item in selected_items:
            if item["item"].technologies:
                all_technologies.update(item["item"].technologies)
        
        job_technologies = job_analysis.get("technologies", [])
        matching_tech = [tech for tech in job_technologies if tech.lower() in 
                        [t.lower() for t in all_technologies]]
        
        if matching_tech:
            emphasis_points.append(f"Proven expertise in {', '.join(matching_tech)}")
        
        # Results and outcomes
        quantifiable_results = [item for item in selected_items 
                              if any(char.isdigit() for char in item["item"].results)]
        if quantifiable_results:
            emphasis_points.append("Track record of measurable results")
        
        # Client satisfaction
        high_rated_items = [item for item in selected_items 
                           if item["item"].client_rating and item["item"].client_rating >= 4]
        if high_rated_items:
            emphasis_points.append("Consistent client satisfaction")
        
        # Project variety
        if len(selected_items) > 1:
            emphasis_points.append("Diverse project experience")
        
        return emphasis_points
    
    def _generate_selection_rationale(self, selected_items: List[Dict[str, Any]]) -> str:
        """Generate rationale for portfolio selection"""
        
        if not selected_items:
            return "No portfolio items selected - focus on skills and potential"
        
        rationale_parts = []
        
        # Best match
        best_item = selected_items[0]
        rationale_parts.append(f"Leading with '{best_item['item'].title}' (relevance: {best_item['score']:.1%})")
        
        # Technology coverage
        all_tech = set()
        for item in selected_items:
            if item["item"].technologies:
                all_tech.update(item["item"].technologies)
        
        if all_tech:
            rationale_parts.append(f"Covering technologies: {', '.join(sorted(all_tech))}")
        
        # Diversity
        if len(selected_items) > 1:
            rationale_parts.append("Selected for diverse experience demonstration")
        
        return " | ".join(rationale_parts)
    
    def _assess_portfolio_strength(self, selected_items: List[Dict[str, Any]], 
                                 job_analysis: Dict[str, Any]) -> Dict[str, Any]:
        """Assess overall portfolio strength for this job"""
        
        if not selected_items:
            return {
                "strength": "weak",
                "confidence": 0.2,
                "gaps": ["No relevant portfolio items"],
                "advantages": []
            }
        
        # Calculate average relevance score
        avg_score = sum(item["score"] for item in selected_items) / len(selected_items)
        
        # Determine strength level
        if avg_score >= 0.7:
            strength = "strong"
            confidence = 0.85
        elif avg_score >= 0.5:
            strength = "moderate"
            confidence = 0.65
        else:
            strength = "weak"
            confidence = 0.4
        
        # Identify gaps and advantages
        gaps = []
        advantages = []
        
        job_technologies = job_analysis.get("technologies", [])
        covered_tech = set()
        for item in selected_items:
            if item["item"].technologies:
                covered_tech.update(tech.lower() for tech in item["item"].technologies)
        
        uncovered_tech = [tech for tech in job_technologies 
                         if tech.lower() not in covered_tech]
        if uncovered_tech:
            gaps.append(f"Missing portfolio examples for: {', '.join(uncovered_tech)}")
        
        # Advantages
        if any(item["item"].client_rating and item["item"].client_rating >= 4 
               for item in selected_items):
            advantages.append("Strong client satisfaction history")
        
        if any(item["item"].testimonial for item in selected_items):
            advantages.append("Client testimonials available")
        
        if any(any(char.isdigit() for char in item["item"].results) 
               for item in selected_items):
            advantages.append("Quantifiable results demonstrated")
        
        return {
            "strength": strength,
            "confidence": confidence,
            "gaps": gaps,
            "advantages": advantages,
            "recommendation": self._get_portfolio_recommendation(strength, gaps, advantages)
        }
    
    def _get_portfolio_recommendation(self, strength: str, gaps: List[str], 
                                    advantages: List[str]) -> str:
        """Get recommendation based on portfolio assessment"""
        
        if strength == "strong":
            return "Lead with portfolio examples prominently in the proposal"
        elif strength == "moderate":
            return "Use portfolio examples to support skills discussion"
        else:
            return "Focus on skills and potential rather than portfolio examples"
    
    def get_capabilities(self) -> List[str]:
        """Return list of capabilities"""
        return [
            "portfolio_selection",
            "relevance_scoring",
            "presentation_strategy",
            "diversity_filtering",
            "portfolio_strength_assessment"
        ]
    
    def handle_message(self, message: AgentMessage) -> AgentResponse:
        """Handle incoming messages"""
        if message.message_type == "curate_portfolio":
            return self.process(message.content)
        else:
            return AgentResponse(
                success=False,
                data={},
                confidence=0.0,
                execution_time=0.0,
                errors=[f"Unknown message type: {message.message_type}"]
            )