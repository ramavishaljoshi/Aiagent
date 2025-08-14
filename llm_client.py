import os
from openai import OpenAI

def call_llm(prompt, llm_id="gpt-4"):
    api_key = os.getenv("OPENAI_API_KEY", "demo-key")
    
    # If no API key is set, return a mock response
    if api_key == "demo-key" or not api_key:
        return f"Demo response: I'll help you create a professional proposal for this job requirement. (OpenAI API key not configured - using demo mode)\n\nBased on your message: '{prompt[:100]}...'"
    
    try:
        if llm_id in ["gpt-4", "gpt-3.5-turbo", "gpt-4-turbo"]:
            client = OpenAI(api_key=api_key)
            response = client.chat.completions.create(
                model=llm_id,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=600,
                temperature=0.7,
            )
            return response.choices[0].message.content
        else:
            # For other models, return a demo response
            return f"Demo response for {llm_id}: I'll help you create a professional proposal for this job requirement.\n\nBased on your message: '{prompt[:100]}...'"
    except Exception as e:
        print(f"LLM API error: {e}")
        return f"I'll help you create a professional proposal for this job requirement. (API error - using fallback response)\n\nBased on your message: '{prompt[:100]}...'"
