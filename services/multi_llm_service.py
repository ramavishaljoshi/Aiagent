import os
import json
import asyncio
from typing import Dict, Any, List, Optional
from enum import Enum
import logging
from datetime import datetime

# Multi-LLM imports
import openai
from anthropic import Anthropic
from langchain.llms import OpenAI as LangChainOpenAI
from langchain.chat_models import ChatOpenAI
from langchain.schema import HumanMessage, SystemMessage
from langchain.memory import ConversationBufferMemory
from langchain.chains import ConversationChain

class LLMProvider(Enum):
    OPENAI = "openai"
    CLAUDE = "claude"
    LLAMA = "llama"
    LANGCHAIN = "langchain"

class LLMModel(Enum):
    GPT_4 = "gpt-4"
    GPT_4_TURBO = "gpt-4-turbo"
    GPT_3_5_TURBO = "gpt-3.5-turbo"
    CLAUDE_3_OPUS = "claude-3-opus"
    CLAUDE_3_SONNET = "claude-3-sonnet"
    CLAUDE_3_HAIKU = "claude-3-haiku"
    LLAMA_2_70B = "llama-2-70b"
    LLAMA_2_13B = "llama-2-13b"

class MultiLLMService:
    """Service for managing multiple LLM providers and models"""
    
    def __init__(self):
        self.logger = logging.getLogger("multi_llm_service")
        self.providers = {}
        self.conversation_memories = {}
        self._initialize_providers()
    
    def _initialize_providers(self):
        """Initialize all available LLM providers"""
        
        # OpenAI
        if os.getenv("OPENAI_API_KEY"):
            self.providers[LLMProvider.OPENAI] = {
                "client": openai.OpenAI(api_key=os.getenv("OPENAI_API_KEY")),
                "models": [LLMModel.GPT_4, LLMModel.GPT_4_TURBO, LLMModel.GPT_3_5_TURBO],
                "available": True
            }
        
        # Claude (Anthropic)
        if os.getenv("ANTHROPIC_API_KEY"):
            self.providers[LLMProvider.CLAUDE] = {
                "client": Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY")),
                "models": [LLMModel.CLAUDE_3_OPUS, LLMModel.CLAUDE_3_SONNET, LLMModel.CLAUDE_3_HAIKU],
                "available": True
            }
        
        # LangChain (can use multiple providers)
        if os.getenv("OPENAI_API_KEY"):
            self.providers[LLMProvider.LANGCHAIN] = {
                "client": ChatOpenAI(
                    openai_api_key=os.getenv("OPENAI_API_KEY"),
                    model_name="gpt-4"
                ),
                "models": [LLMModel.GPT_4, LLMModel.GPT_3_5_TURBO],
                "available": True
            }
        
        # Llama (would need local setup or API)
        # self.providers[LLMProvider.LLAMA] = {...}
    
    async def generate_response(self, prompt: str, model: LLMModel, 
                              conversation_id: Optional[str] = None,
                              system_message: Optional[str] = None,
                              temperature: float = 0.7,
                              max_tokens: int = 2000) -> Dict[str, Any]:
        """Generate response using specified model"""
        
        try:
            provider = self._get_provider_for_model(model)
            if not provider:
                raise ValueError(f"Model {model.value} not available")
            
            start_time = datetime.now()
            
            if provider == LLMProvider.OPENAI:
                response = await self._generate_openai_response(
                    prompt, model, system_message, temperature, max_tokens
                )
            elif provider == LLMProvider.CLAUDE:
                response = await self._generate_claude_response(
                    prompt, model, system_message, temperature, max_tokens
                )
            elif provider == LLMProvider.LANGCHAIN:
                response = await self._generate_langchain_response(
                    prompt, model, conversation_id, system_message, temperature, max_tokens
                )
            else:
                raise ValueError(f"Provider {provider.value} not implemented")
            
            end_time = datetime.now()
            
            return {
                "success": True,
                "response": response,
                "model": model.value,
                "provider": provider.value,
                "execution_time": (end_time - start_time).total_seconds(),
                "timestamp": end_time.isoformat()
            }
            
        except Exception as e:
            self.logger.error(f"Error generating response with {model.value}: {e}")
            return {
                "success": False,
                "error": str(e),
                "model": model.value,
                "timestamp": datetime.now().isoformat()
            }
    
    async def _generate_openai_response(self, prompt: str, model: LLMModel,
                                      system_message: Optional[str],
                                      temperature: float, max_tokens: int) -> str:
        """Generate response using OpenAI"""
        
        client = self.providers[LLMProvider.OPENAI]["client"]
        
        messages = []
        if system_message:
            messages.append({"role": "system", "content": system_message})
        messages.append({"role": "user", "content": prompt})
        
        response = await client.chat.completions.create(
            model=model.value,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens
        )
        
        return response.choices[0].message.content
    
    async def _generate_claude_response(self, prompt: str, model: LLMModel,
                                      system_message: Optional[str],
                                      temperature: float, max_tokens: int) -> str:
        """Generate response using Claude"""
        
        client = self.providers[LLMProvider.CLAUDE]["client"]
        
        full_prompt = ""
        if system_message:
            full_prompt = f"System: {system_message}\n\nHuman: {prompt}"
        else:
            full_prompt = f"Human: {prompt}"
        
        response = await client.messages.create(
            model=model.value,
            max_tokens=max_tokens,
            temperature=temperature,
            messages=[{"role": "user", "content": full_prompt}]
        )
        
        return response.content[0].text
    
    async def _generate_langchain_response(self, prompt: str, model: LLMModel,
                                         conversation_id: Optional[str],
                                         system_message: Optional[str],
                                         temperature: float, max_tokens: int) -> str:
        """Generate response using LangChain"""
        
        # Get or create conversation memory
        if conversation_id:
            if conversation_id not in self.conversation_memories:
                self.conversation_memories[conversation_id] = ConversationBufferMemory()
            memory = self.conversation_memories[conversation_id]
        else:
            memory = ConversationBufferMemory()
        
        # Create conversation chain
        llm = ChatOpenAI(
            model_name=model.value,
            temperature=temperature,
            max_tokens=max_tokens
        )
        
        conversation = ConversationChain(
            llm=llm,
            memory=memory,
            verbose=True
        )
        
        # Add system message if provided
        if system_message:
            conversation.memory.chat_memory.add_message(
                SystemMessage(content=system_message)
            )
        
        response = await conversation.apredict(input=prompt)
        return response
    
    def _get_provider_for_model(self, model: LLMModel) -> Optional[LLMProvider]:
        """Get the provider for a specific model"""
        
        for provider, info in self.providers.items():
            if info["available"] and model in info["models"]:
                return provider
        return None
    
    def get_available_models(self) -> Dict[str, List[str]]:
        """Get all available models by provider"""
        
        available = {}
        for provider, info in self.providers.items():
            if info["available"]:
                available[provider.value] = [model.value for model in info["models"]]
        
        return available
    
    def get_model_capabilities(self, model: LLMModel) -> Dict[str, Any]:
        """Get capabilities and limits for a specific model"""
        
        capabilities = {
            LLMModel.GPT_4: {
                "max_tokens": 8192,
                "supports_system_message": True,
                "supports_conversation": True,
                "cost_per_1k_tokens": 0.03,
                "strengths": ["Reasoning", "Code generation", "Analysis"]
            },
            LLMModel.GPT_4_TURBO: {
                "max_tokens": 128000,
                "supports_system_message": True,
                "supports_conversation": True,
                "cost_per_1k_tokens": 0.01,
                "strengths": ["Long context", "Fast response", "Multimodal"]
            },
            LLMModel.CLAUDE_3_OPUS: {
                "max_tokens": 200000,
                "supports_system_message": True,
                "supports_conversation": True,
                "cost_per_1k_tokens": 0.015,
                "strengths": ["Creative writing", "Analysis", "Safety"]
            },
            LLMModel.CLAUDE_3_SONNET: {
                "max_tokens": 200000,
                "supports_system_message": True,
                "supports_conversation": True,
                "cost_per_1k_tokens": 0.003,
                "strengths": ["Balanced performance", "Cost-effective"]
            }
        }
        
        return capabilities.get(model, {})
    
    async def compare_models(self, prompt: str, models: List[LLMModel],
                           system_message: Optional[str] = None) -> Dict[str, Any]:
        """Compare responses from multiple models"""
        
        tasks = []
        for model in models:
            task = self.generate_response(
                prompt=prompt,
                model=model,
                system_message=system_message
            )
            tasks.append(task)
        
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        comparison = {
            "prompt": prompt,
            "models_compared": [model.value for model in models],
            "results": {},
            "timestamp": datetime.now().isoformat()
        }
        
        for i, result in enumerate(results):
            model_name = models[i].value
            if isinstance(result, Exception):
                comparison["results"][model_name] = {
                    "success": False,
                    "error": str(result)
                }
            else:
                comparison["results"][model_name] = result
        
        return comparison
    
    def clear_conversation_memory(self, conversation_id: str):
        """Clear conversation memory for a specific conversation"""
        if conversation_id in self.conversation_memories:
            del self.conversation_memories[conversation_id]
    
    def get_conversation_history(self, conversation_id: str) -> List[Dict[str, str]]:
        """Get conversation history"""
        if conversation_id in self.conversation_memories:
            memory = self.conversation_memories[conversation_id]
            messages = memory.chat_memory.messages
            return [
                {
                    "role": "user" if msg.type == "human" else "assistant",
                    "content": msg.content,
                    "timestamp": getattr(msg, 'timestamp', datetime.now().isoformat())
                }
                for msg in messages
            ]
        return []