from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional
from dataclasses import dataclass
import json
from datetime import datetime
import logging

@dataclass
class AgentMessage:
    """Standard message format for inter-agent communication"""
    sender: str
    recipient: str
    message_type: str
    content: Dict[str, Any]
    timestamp: datetime
    correlation_id: str
    priority: int = 5  # 1-10 scale, 10 being highest

@dataclass
class AgentResponse:
    """Standard response format from agents"""
    success: bool
    data: Dict[str, Any]
    confidence: float  # 0.0-1.0
    execution_time: float
    errors: List[str] = None
    metadata: Dict[str, Any] = None

class BaseAgent(ABC):
    """Base class for all agents in the system"""
    
    def __init__(self, name: str, description: str, llm_client=None):
        self.name = name
        self.description = description
        self.llm_client = llm_client
        self.logger = logging.getLogger(f"agent.{name}")
        self.message_history: List[AgentMessage] = []
        self.performance_metrics = {
            "success_rate": 0.0,
            "avg_execution_time": 0.0,
            "total_requests": 0,
            "successful_requests": 0
        }
    
    @abstractmethod
    async def process(self, request: Dict[str, Any]) -> AgentResponse:
        """Main processing method that each agent must implement"""
        pass
    
    @abstractmethod
    def get_capabilities(self) -> List[str]:
        """Return list of capabilities this agent provides"""
        pass
    
    def send_message(self, recipient: str, message_type: str, content: Dict[str, Any], 
                    correlation_id: str, priority: int = 5) -> AgentMessage:
        """Send a message to another agent"""
        message = AgentMessage(
            sender=self.name,
            recipient=recipient,
            message_type=message_type,
            content=content,
            timestamp=datetime.utcnow(),
            correlation_id=correlation_id,
            priority=priority
        )
        self.message_history.append(message)
        return message
    
    def receive_message(self, message: AgentMessage) -> AgentResponse:
        """Receive and process a message from another agent"""
        self.message_history.append(message)
        return self.handle_message(message)
    
    @abstractmethod
    def handle_message(self, message: AgentMessage) -> AgentResponse:
        """Handle incoming messages from other agents"""
        pass
    
    def update_metrics(self, success: bool, execution_time: float):
        """Update performance metrics"""
        self.performance_metrics["total_requests"] += 1
        if success:
            self.performance_metrics["successful_requests"] += 1
        
        self.performance_metrics["success_rate"] = (
            self.performance_metrics["successful_requests"] / 
            self.performance_metrics["total_requests"]
        )
        
        # Update average execution time
        current_avg = self.performance_metrics["avg_execution_time"]
        total_requests = self.performance_metrics["total_requests"]
        self.performance_metrics["avg_execution_time"] = (
            (current_avg * (total_requests - 1) + execution_time) / total_requests
        )
    
    def get_status(self) -> Dict[str, Any]:
        """Get current status and metrics"""
        return {
            "name": self.name,
            "description": self.description,
            "capabilities": self.get_capabilities(),
            "metrics": self.performance_metrics,
            "message_history_count": len(self.message_history)
        }
    
    async def health_check(self) -> bool:
        """Check if agent is healthy and responsive"""
        try:
            # Simple health check - can be overridden by subclasses
            return True
        except Exception as e:
            self.logger.error(f"Health check failed: {e}")
            return False