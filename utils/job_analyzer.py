import re
from typing import List, Dict, Optional
from dataclasses import dataclass

@dataclass
class JobAnalysis:
    title: str
    required_skills: List[str]
    technologies: List[str]
    budget: Optional[str]
    timeline: Optional[str]
    client_experience: str
    urgency_level: str
    project_type: str
    complexity_score: int

class JobAnalyzer:
    def __init__(self):
        self.skill_keywords = {
            'wordpress': ['wordpress', 'wp', 'woocommerce', 'gutenberg', 'elementor'],
            'shopify': ['shopify', 'liquid', 'shopify plus', 'shopify store'],
            'react': ['react', 'reactjs', 'react.js', 'next.js', 'nextjs', 'gatsby'],
            'vue': ['vue', 'vue.js', 'vuejs', 'nuxt', 'nuxt.js'],
            'angular': ['angular', 'angularjs', 'angular 2', 'typescript'],
            'javascript': ['javascript', 'js', 'typescript', 'ts', 'node.js', 'nodejs'],
            'python': ['python', 'django', 'flask', 'fastapi', 'pyramid'],
            'php': ['php', 'laravel', 'symfony', 'codeigniter', 'zend'],
            'mobile': ['mobile', 'ios', 'android', 'react native', 'flutter', 'swift', 'kotlin'],
            'ecommerce': ['ecommerce', 'e-commerce', 'online store', 'shopping cart', 'payment'],
            'automation': ['automation', 'n8n', 'zapier', 'workflow', 'make.com', 'integromat'],
            'database': ['mysql', 'postgresql', 'mongodb', 'redis', 'database', 'sql'],
            'cloud': ['aws', 'azure', 'google cloud', 'heroku', 'docker', 'kubernetes'],
            'frontend': ['frontend', 'front-end', 'ui', 'ux', 'css', 'html', 'bootstrap'],
            'backend': ['backend', 'back-end', 'api', 'rest', 'graphql', 'microservices'],
            'devops': ['devops', 'ci/cd', 'jenkins', 'github actions', 'deployment'],
            'data': ['data science', 'machine learning', 'ai', 'analytics', 'visualization'],
            'seo': ['seo', 'search engine optimization', 'sem', 'google analytics'],
            'crm': ['crm', 'salesforce', 'hubspot', 'zoho', 'customer management'],
            'marketing': ['digital marketing', 'email marketing', 'social media', 'content marketing']
        }
        
        self.urgency_keywords = {
            'urgent': ['urgent', 'asap', 'immediately', 'rush', 'quick', 'fast', 'emergency'],
            'high': ['soon', 'quickly', 'priority', 'important', 'deadline'],
            'normal': ['within', 'by', 'timeline', 'schedule'],
            'flexible': ['flexible', 'no rush', 'when possible', 'eventually']
        }
        
        self.complexity_indicators = {
            'high': ['complex', 'advanced', 'enterprise', 'scalable', 'multiple systems', 'integration', 'custom'],
            'medium': ['moderate', 'standard', 'typical', 'regular', 'normal'],
            'low': ['simple', 'basic', 'straightforward', 'small', 'minimal', 'quick']
        }
        
        self.project_types = {
            'ecommerce': ['ecommerce', 'e-commerce', 'online store', 'shop', 'cart', 'payment', 'product', 'inventory'],
            'mobile': ['mobile', 'app', 'ios', 'android', 'react native', 'flutter', 'phone', 'tablet'],
            'website': ['website', 'web', 'site', 'landing page', 'homepage', 'portal'],
            'automation': ['automation', 'workflow', 'integration', 'n8n', 'zapier', 'api', 'connect'],
            'data': ['data', 'database', 'analytics', 'reporting', 'dashboard', 'visualization'],
            'marketing': ['marketing', 'seo', 'sem', 'social media', 'content', 'email'],
            'maintenance': ['maintenance', 'bug fix', 'update', 'optimize', 'improve', 'fix'],
            'design': ['design', 'ui', 'ux', 'graphics', 'logo', 'branding', 'visual']
        }
    
    async def analyze(self, job_description: str) -> JobAnalysis:
        """Analyze job description and extract key information"""
        text = job_description.lower()
        
        return JobAnalysis(
            title=self._extract_title(job_description),
            required_skills=self._extract_skills(text),
            technologies=self._extract_technologies(text),
            budget=self._extract_budget(job_description),
            timeline=self._extract_timeline(job_description),
            client_experience=self._assess_client_experience(text),
            urgency_level=self._assess_urgency(text),
            project_type=self._classify_project_type(text),
            complexity_score=self._calculate_complexity_score(text)
        )
    
    def _extract_title(self, job_description: str) -> str:
        """Extract job title from description"""
        lines = job_description.split('\n')
        if lines:
            # First line is usually the title
            title = lines[0].strip()
            if len(title) > 5 and len(title) < 200:
                return title
        return "Upwork Project"
    
    def _extract_skills(self, text: str) -> List[str]:
        """Extract required skills from job description"""
        found_skills = []
        
        for skill_category, keywords in self.skill_keywords.items():
            for keyword in keywords:
                if keyword in text:
                    found_skills.append(skill_category)
                    break  # Only add each skill category once
        
        return found_skills
    
    def _extract_technologies(self, text: str) -> List[str]:
        """Extract specific technology mentions"""
        tech_patterns = [
            r'\\b(wordpress|shopify|react|vue|angular|python|javascript|php|java|ruby|go|rust)\\b',
            r'\\b(mysql|postgresql|mongodb|redis|elasticsearch|sqlite)\\b',
            r'\\b(aws|azure|google cloud|heroku|digitalocean|firebase)\\b',
            r'\\b(docker|kubernetes|jenkins|github|gitlab|bitbucket)\\b',
            r'\\b(bootstrap|tailwind|scss|sass|less|css3|html5)\\b'
        ]
        
        technologies = []
        for pattern in tech_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            technologies.extend(matches)
        
        return list(set(technologies))
    
    def _extract_budget(self, text: str) -> Optional[str]:
        """Extract budget information"""
        budget_patterns = [
            r'\\$([0-9,]+(?:\\.[0-9]{2})?)\\s*-\\s*\\$([0-9,]+(?:\\.[0-9]{2})?)',
            r'\\$([0-9,]+(?:\\.[0-9]{2})?)',
            r'budget.*?\\$([0-9,]+(?:\\.[0-9]{2})?)',
            r'([0-9,]+)\\s*-\\s*([0-9,]+)\\s*(?:usd|dollars?)',
            r'([0-9,]+)\\s*(?:usd|dollars?)'
        ]
        
        for pattern in budget_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(0)
        
        return None
    
    def _extract_timeline(self, text: str) -> Optional[str]:
        """Extract timeline information"""
        timeline_patterns = [
            r'(\\d+)\\s*(day|week|month)s?',
            r'(asap|urgent|immediately)',
            r'by\\s+(\\w+\\s+\\d+)',
            r'within\\s+(\\d+\\s+\\w+)',
            r'deadline.*?(\\w+\\s+\\d+)',
            r'complete.*?(\\d+\\s+\\w+)'
        ]
        
        for pattern in timeline_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(0)
        
        return None
    
    def _assess_client_experience(self, text: str) -> str:
        """Assess client's experience level"""
        experienced_indicators = [
            'experienced', 'expert', 'senior', 'advanced', 'professional',
            'complex project', 'enterprise', 'scalable', 'previous projects',
            'working with developers', 'technical requirements'
        ]
        
        beginner_indicators = [
            'new to', 'first time', 'beginner', 'simple', 'basic', 'starter',
            'help me understand', 'guidance needed', 'learning', 'not technical',
            'explain', 'walk me through'
        ]
        
        exp_score = sum(1 for indicator in experienced_indicators if indicator in text)
        beg_score = sum(1 for indicator in beginner_indicators if indicator in text)
        
        if exp_score > beg_score + 1:
            return 'experienced'
        elif beg_score > exp_score + 1:
            return 'beginner'
        else:
            return 'intermediate'
    
    def _assess_urgency(self, text: str) -> str:
        """Assess project urgency level"""
        for level, keywords in self.urgency_keywords.items():
            if any(keyword in text for keyword in keywords):
                return level
        return 'normal'
    
    def _classify_project_type(self, text: str) -> str:
        """Classify the type of project"""
        type_scores = {}
        
        for project_type, keywords in self.project_types.items():
            score = sum(1 for keyword in keywords if keyword in text)
            if score > 0:
                type_scores[project_type] = score
        
        if type_scores:
            return max(type_scores, key=type_scores.get)
        else:
            return 'general'
    
    def _calculate_complexity_score(self, text: str) -> int:
        """Calculate complexity score from 1-10"""
        complexity_score = 5  # Start with medium complexity
        
        # Check for complexity indicators
        for complexity_level, indicators in self.complexity_indicators.items():
            for indicator in indicators:
                if indicator in text:
                    if complexity_level == 'high':
                        complexity_score += 2
                    elif complexity_level == 'low':
                        complexity_score -= 2
                    break
        
        # Adjust based on technology stack complexity
        complex_technologies = ['kubernetes', 'microservices', 'aws', 'azure', 'machine learning', 'ai']
        simple_technologies = ['wordpress', 'basic html', 'simple css']
        
        for tech in complex_technologies:
            if tech in text:
                complexity_score += 1
        
        for tech in simple_technologies:
            if tech in text:
                complexity_score -= 1
        
        # Adjust based on project scope
        if any(word in text for word in ['multiple', 'several', 'various', 'different']):
            complexity_score += 1
        
        if any(word in text for word in ['single', 'one', 'simple', 'quick']):
            complexity_score -= 1
        
        # Ensure score is within bounds
        return max(1, min(10, complexity_score))
    
    def get_job_insights(self, job_description: str) -> Dict[str, any]:
        """Get comprehensive job insights"""
        analysis = self.analyze(job_description)
        
        insights = {
            'analysis': analysis,
            'recommendations': self._generate_application_recommendations(analysis),
            'red_flags': self._detect_red_flags(job_description),
            'opportunities': self._identify_opportunities(analysis)
        }
        
        return insights
    
    def _generate_application_recommendations(self, analysis: JobAnalysis) -> List[str]:
        """Generate recommendations for applying to this job"""
        recommendations = []
        
        if analysis.urgency_level == 'urgent':
            recommendations.append("Emphasize your availability and quick turnaround time")
        
        if analysis.client_experience == 'beginner':
            recommendations.append("Include detailed explanations and offer guidance")
        elif analysis.client_experience == 'experienced':
            recommendations.append("Focus on technical details and advanced features")
        
        if analysis.complexity_score >= 7:
            recommendations.append("Highlight your experience with complex projects")
        
        if analysis.project_type == 'ecommerce':
            recommendations.append("Mention your e-commerce experience and conversion optimization")
        
        return recommendations
    
    def _detect_red_flags(self, job_description: str) -> List[str]:
        """Detect potential red flags in job posting"""
        red_flags = []
        text = job_description.lower()
        
        red_flag_indicators = [
            ('unpaid', 'Mentions unpaid work'),
            ('free', 'Mentions free work'),
            ('test project', 'Requires extensive test project'),
            ('work for exposure', 'Offers exposure instead of payment'),
            ('guaranteed results', 'Demands guaranteed results'),
            ('cheap', 'Emphasizes cheap rates'),
            ('lowest bid', 'Focuses on lowest bid'),
            ('rush', 'Unrealistic timeline expectations')
        ]
        
        for indicator, description in red_flag_indicators:
            if indicator in text:
                red_flags.append(description)
        
        return red_flags
    
    def _identify_opportunities(self, analysis: JobAnalysis) -> List[str]:
        """Identify opportunities in this job"""
        opportunities = []
        
        if analysis.budget and '$' in analysis.budget:
            opportunities.append("Clear budget specified")
        
        if analysis.client_experience == 'experienced':
            opportunities.append("Experienced client - likely smooth communication")
        
        if analysis.complexity_score >= 7:
            opportunities.append("Complex project - higher rates justified")
        
        if len(analysis.required_skills) <= 3:
            opportunities.append("Focused skill requirements - good match potential")
        
        return opportunities