import asyncio
import time
import uuid
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime
import logging
from .base_agent import BaseAgent, AgentMessage, AgentResponse
from .job_analysis_agent import JobAnalysisAgent
from .skill_matching_agent import SkillMatchingAgent
from .portfolio_curator_agent import PortfolioCuratorAgent
from .proposal_writer_agent import ProposalWriterAgent

class TaskStatus(Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"

@dataclass
class AgentTask:
    """Represents a task assigned to an agent"""
    id: str
    agent_name: str
    task_type: str
    input_data: Dict[str, Any]
    dependencies: List[str] = field(default_factory=list)
    status: TaskStatus = TaskStatus.PENDING
    result: Optional[AgentResponse] = None
    created_at: datetime = field(default_factory=datetime.utcnow)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    retries: int = 0
    max_retries: int = 3

@dataclass
class WorkflowExecution:
    """Represents a complete workflow execution"""
    id: str
    workflow_type: str
    status: TaskStatus
    tasks: List[AgentTask] = field(default_factory=list)
    final_result: Optional[Dict[str, Any]] = None
    created_at: datetime = field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None
    execution_time: float = 0.0

class AgentOrchestrator:
    """Orchestrates multiple agents to complete complex workflows"""
    
    def __init__(self, llm_client=None):
        self.agents: Dict[str, BaseAgent] = {}
        self.llm_client = llm_client
        self.logger = logging.getLogger("orchestrator")
        self.active_workflows: Dict[str, WorkflowExecution] = {}
        self.task_queue: asyncio.Queue = asyncio.Queue()
        self.workflow_templates = self._initialize_workflow_templates()
        
        # Initialize agents
        self._initialize_agents()
    
    def _initialize_agents(self):
        """Initialize all available agents"""
        self.agents = {
            "job_analysis": JobAnalysisAgent(self.llm_client),
            "skill_matching": SkillMatchingAgent(self.llm_client),
            "portfolio_curator": PortfolioCuratorAgent(self.llm_client),
            "proposal_writer": ProposalWriterAgent(self.llm_client)
        }
    
    def _initialize_workflow_templates(self) -> Dict[str, Dict[str, Any]]:
        """Initialize workflow templates for different use cases"""
        return {
            "proposal_generation": {
                "description": "Complete proposal generation workflow",
                "tasks": [
                    {
                        "id": "analyze_job",
                        "agent": "job_analysis",
                        "type": "analyze_job",
                        "dependencies": []
                    },
                    {
                        "id": "match_skills",
                        "agent": "skill_matching",
                        "type": "match_skills",
                        "dependencies": ["analyze_job"]
                    },
                    {
                        "id": "curate_portfolio",
                        "agent": "portfolio_curator",
                        "type": "curate_portfolio",
                        "dependencies": ["analyze_job", "match_skills"]
                    },
                    {
                        "id": "write_proposal",
                        "agent": "proposal_writer",
                        "type": "write_proposal",
                        "dependencies": ["analyze_job", "match_skills", "curate_portfolio"]
                    }
                ]
            },
            "job_analysis_only": {
                "description": "Job analysis only workflow",
                "tasks": [
                    {
                        "id": "analyze_job",
                        "agent": "job_analysis",
                        "type": "analyze_job",
                        "dependencies": []
                    }
                ]
            },
            "skill_assessment": {
                "description": "Skill matching and assessment workflow",
                "tasks": [
                    {
                        "id": "analyze_job",
                        "agent": "job_analysis",
                        "type": "analyze_job",
                        "dependencies": []
                    },
                    {
                        "id": "match_skills",
                        "agent": "skill_matching",
                        "type": "match_skills",
                        "dependencies": ["analyze_job"]
                    }
                ]
            }
        }
    
    async def execute_workflow(self, workflow_type: str, 
                             input_data: Dict[str, Any]) -> WorkflowExecution:
        """Execute a complete workflow"""
        
        if workflow_type not in self.workflow_templates:
            raise ValueError(f"Unknown workflow type: {workflow_type}")
        
        # Create workflow execution
        workflow_id = str(uuid.uuid4())
        workflow = WorkflowExecution(
            id=workflow_id,
            workflow_type=workflow_type,
            status=TaskStatus.PENDING
        )
        
        self.active_workflows[workflow_id] = workflow
        
        try:
            # Create tasks from template
            template = self.workflow_templates[workflow_type]
            tasks = self._create_tasks_from_template(template, input_data)
            workflow.tasks = tasks
            workflow.status = TaskStatus.IN_PROGRESS
            
            # Execute tasks in dependency order
            await self._execute_tasks_in_order(workflow)
            
            # Compile final result
            final_result = self._compile_workflow_result(workflow)
            workflow.final_result = final_result
            workflow.status = TaskStatus.COMPLETED
            workflow.completed_at = datetime.utcnow()
            
        except Exception as e:
            self.logger.error(f"Workflow {workflow_id} failed: {e}")
            workflow.status = TaskStatus.FAILED
            workflow.final_result = {"error": str(e)}
            workflow.completed_at = datetime.utcnow()
        
        finally:
            workflow.execution_time = (
                workflow.completed_at - workflow.created_at
            ).total_seconds() if workflow.completed_at else 0.0
        
        return workflow
    
    def _create_tasks_from_template(self, template: Dict[str, Any], 
                                  input_data: Dict[str, Any]) -> List[AgentTask]:
        """Create tasks from workflow template"""
        tasks = []
        
        for task_def in template["tasks"]:
            task = AgentTask(
                id=task_def["id"],
                agent_name=task_def["agent"],
                task_type=task_def["type"],
                input_data=input_data.copy(),
                dependencies=task_def["dependencies"]
            )
            tasks.append(task)
        
        return tasks
    
    async def _execute_tasks_in_order(self, workflow: WorkflowExecution):
        """Execute tasks respecting dependencies"""
        
        # Create dependency graph
        task_map = {task.id: task for task in workflow.tasks}
        completed_tasks = set()
        
        while len(completed_tasks) < len(workflow.tasks):
            # Find tasks ready to execute
            ready_tasks = []
            for task in workflow.tasks:
                if (task.status == TaskStatus.PENDING and 
                    all(dep in completed_tasks for dep in task.dependencies)):
                    ready_tasks.append(task)
            
            if not ready_tasks:
                # Check for failed tasks that block others
                failed_tasks = [t for t in workflow.tasks if t.status == TaskStatus.FAILED]
                if failed_tasks:
                    raise Exception(f"Tasks failed: {[t.id for t in failed_tasks]}")
                else:
                    raise Exception("Circular dependency detected")
            
            # Execute ready tasks in parallel
            tasks_to_execute = []
            for task in ready_tasks:
                task.status = TaskStatus.IN_PROGRESS
                task.started_at = datetime.utcnow()
                tasks_to_execute.append(self._execute_single_task(task, workflow))
            
            # Wait for all tasks to complete
            results = await asyncio.gather(*tasks_to_execute, return_exceptions=True)
            
            # Process results
            for i, result in enumerate(results):
                task = ready_tasks[i]
                if isinstance(result, Exception):
                    task.status = TaskStatus.FAILED
                    task.result = AgentResponse(
                        success=False,
                        data={},
                        confidence=0.0,
                        execution_time=0.0,
                        errors=[str(result)]
                    )
                else:
                    task.status = TaskStatus.COMPLETED
                    task.result = result
                
                task.completed_at = datetime.utcnow()
                completed_tasks.add(task.id)
    
    async def _execute_single_task(self, task: AgentTask, 
                                 workflow: WorkflowExecution) -> AgentResponse:
        """Execute a single task"""
        
        # Get agent
        agent = self.agents.get(task.agent_name)
        if not agent:
            raise Exception(f"Agent {task.agent_name} not found")
        
        # Prepare input data with dependencies
        input_data = task.input_data.copy()
        
        # Add results from dependency tasks
        for dep_id in task.dependencies:
            dep_task = next((t for t in workflow.tasks if t.id == dep_id), None)
            if dep_task and dep_task.result:
                input_data[f"{dep_id}_result"] = dep_task.result.data
        
        # Execute with retries
        for attempt in range(task.max_retries + 1):
            try:
                result = await agent.process(input_data)
                
                if result.success:
                    return result
                else:
                    if attempt < task.max_retries:
                        task.retries += 1
                        await asyncio.sleep(2 ** attempt)  # Exponential backoff
                        continue
                    else:
                        return result
                        
            except Exception as e:
                if attempt < task.max_retries:
                    task.retries += 1
                    await asyncio.sleep(2 ** attempt)
                    continue
                else:
                    raise e
        
        # This should never be reached
        raise Exception("Maximum retries exceeded")
    
    def _compile_workflow_result(self, workflow: WorkflowExecution) -> Dict[str, Any]:
        """Compile final result from all tasks"""
        
        result = {
            "workflow_id": workflow.id,
            "workflow_type": workflow.workflow_type,
            "status": workflow.status.value,
            "execution_time": workflow.execution_time,
            "task_results": {}
        }
        
        # Collect results from all tasks
        for task in workflow.tasks:
            if task.result:
                result["task_results"][task.id] = {
                    "success": task.result.success,
                    "data": task.result.data,
                    "confidence": task.result.confidence,
                    "execution_time": task.result.execution_time,
                    "errors": task.result.errors
                }
        
        # Create summary based on workflow type
        if workflow.workflow_type == "proposal_generation":
            result["summary"] = self._create_proposal_summary(workflow)
        elif workflow.workflow_type == "job_analysis_only":
            result["summary"] = self._create_job_analysis_summary(workflow)
        elif workflow.workflow_type == "skill_assessment":
            result["summary"] = self._create_skill_assessment_summary(workflow)
        
        return result
    
    def _create_proposal_summary(self, workflow: WorkflowExecution) -> Dict[str, Any]:
        """Create summary for proposal generation workflow"""
        
        summary = {
            "job_analysis": {},
            "skill_matching": {},
            "portfolio_curation": {},
            "overall_assessment": {}
        }
        
        # Extract job analysis
        analyze_task = next((t for t in workflow.tasks if t.id == "analyze_job"), None)
        if analyze_task and analyze_task.result:
            summary["job_analysis"] = analyze_task.result.data
        
        # Extract skill matching
        skill_task = next((t for t in workflow.tasks if t.id == "match_skills"), None)
        if skill_task and skill_task.result:
            summary["skill_matching"] = skill_task.result.data
        
        # Extract portfolio curation
        portfolio_task = next((t for t in workflow.tasks if t.id == "curate_portfolio"), None)
        if portfolio_task and portfolio_task.result:
            summary["portfolio_curation"] = portfolio_task.result.data
        
        # Create overall assessment
        summary["overall_assessment"] = self._create_overall_assessment(summary)
        
        return summary
    
    def _create_job_analysis_summary(self, workflow: WorkflowExecution) -> Dict[str, Any]:
        """Create summary for job analysis workflow"""
        
        analyze_task = next((t for t in workflow.tasks if t.id == "analyze_job"), None)
        if analyze_task and analyze_task.result:
            return analyze_task.result.data
        
        return {}
    
    def _create_skill_assessment_summary(self, workflow: WorkflowExecution) -> Dict[str, Any]:
        """Create summary for skill assessment workflow"""
        
        summary = {}
        
        # Job analysis
        analyze_task = next((t for t in workflow.tasks if t.id == "analyze_job"), None)
        if analyze_task and analyze_task.result:
            summary["job_analysis"] = analyze_task.result.data
        
        # Skill matching
        skill_task = next((t for t in workflow.tasks if t.id == "match_skills"), None)
        if skill_task and skill_task.result:
            summary["skill_matching"] = skill_task.result.data
        
        return summary
    
    def _create_overall_assessment(self, summary: Dict[str, Any]) -> Dict[str, Any]:
        """Create overall assessment for proposal generation"""
        
        assessment = {
            "proposal_strength": "unknown",
            "success_probability": 0.0,
            "key_advantages": [],
            "potential_challenges": [],
            "recommendations": []
        }
        
        # Analyze skill matching
        skill_data = summary.get("skill_matching", {})
        compatibility_score = skill_data.get("compatibility_score", 0.0)
        
        # Analyze portfolio strength
        portfolio_data = summary.get("portfolio_curation", {})
        portfolio_strength = portfolio_data.get("portfolio_strength", {})
        portfolio_confidence = portfolio_strength.get("confidence", 0.0)
        
        # Calculate overall strength
        overall_score = (compatibility_score * 0.6) + (portfolio_confidence * 0.4)
        
        if overall_score >= 0.7:
            assessment["proposal_strength"] = "strong"
            assessment["success_probability"] = min(0.8, overall_score)
        elif overall_score >= 0.5:
            assessment["proposal_strength"] = "moderate"
            assessment["success_probability"] = min(0.6, overall_score)
        else:
            assessment["proposal_strength"] = "weak"
            assessment["success_probability"] = min(0.3, overall_score)
        
        # Extract advantages and challenges
        if skill_data.get("recommendations"):
            assessment["key_advantages"].extend(skill_data["recommendations"])
        
        if portfolio_data.get("presentation_strategy", {}).get("emphasis_points"):
            assessment["key_advantages"].extend(
                portfolio_data["presentation_strategy"]["emphasis_points"]
            )
        
        # Add challenges
        missing_skills = skill_data.get("missing_skills", [])
        if missing_skills:
            assessment["potential_challenges"].append(
                f"Missing skills: {', '.join(missing_skills[:3])}"
            )
        
        portfolio_gaps = portfolio_strength.get("gaps", [])
        if portfolio_gaps:
            assessment["potential_challenges"].extend(portfolio_gaps)
        
        # Generate recommendations
        if assessment["proposal_strength"] == "strong":
            assessment["recommendations"].append("Lead with confidence and relevant experience")
        elif assessment["proposal_strength"] == "moderate":
            assessment["recommendations"].append("Focus on transferable skills and learning ability")
        else:
            assessment["recommendations"].append("Consider acquiring missing skills before applying")
        
        return assessment
    
    async def get_workflow_status(self, workflow_id: str) -> Optional[WorkflowExecution]:
        """Get status of a workflow"""
        return self.active_workflows.get(workflow_id)
    
    async def cancel_workflow(self, workflow_id: str) -> bool:
        """Cancel a workflow"""
        workflow = self.active_workflows.get(workflow_id)
        if workflow and workflow.status == TaskStatus.IN_PROGRESS:
            workflow.status = TaskStatus.CANCELLED
            workflow.completed_at = datetime.utcnow()
            return True
        return False
    
    def get_agent_status(self) -> Dict[str, Any]:
        """Get status of all agents"""
        return {
            agent_name: agent.get_status()
            for agent_name, agent in self.agents.items()
        }
    
    def get_workflow_templates(self) -> Dict[str, Dict[str, Any]]:
        """Get available workflow templates"""
        return {
            name: {
                "description": template["description"],
                "tasks": [
                    {
                        "id": task["id"],
                        "agent": task["agent"],
                        "type": task["type"],
                        "dependencies": task["dependencies"]
                    }
                    for task in template["tasks"]
                ]
            }
            for name, template in self.workflow_templates.items()
        }
    
    async def health_check(self) -> Dict[str, Any]:
        """Perform health check on all agents"""
        
        health_status = {
            "orchestrator": "healthy",
            "agents": {},
            "active_workflows": len(self.active_workflows),
            "timestamp": datetime.utcnow().isoformat()
        }
        
        # Check each agent
        for agent_name, agent in self.agents.items():
            try:
                is_healthy = await agent.health_check()
                health_status["agents"][agent_name] = "healthy" if is_healthy else "unhealthy"
            except Exception as e:
                health_status["agents"][agent_name] = f"error: {str(e)}"
        
        # Check if any agents are unhealthy
        unhealthy_agents = [
            name for name, status in health_status["agents"].items()
            if status != "healthy"
        ]
        
        if unhealthy_agents:
            health_status["orchestrator"] = "degraded"
        
        return health_status