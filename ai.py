import requests
import os
from dotenv import load_dotenv

load_dotenv()

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")

def ask_collector_ai(user_question, context_data=""):
    system_prompt = """You are a smart collectibles market assistant. 
You help collectors understand card prices, trading trends, rarity, 
and whether items are worth buying or selling. 
Be concise, friendly, and practical. 
If price data is provided, use it in your answer.
If no data is available, give general expert advice."""

    user_content = user_question
    if context_data:
        user_content = f"Market data: {context_data}\n\nUser question: {user_question}"

    try:
        response = requests.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {OPENROUTER_API_KEY}",
                "Content-Type": "application/json",
                "HTTP-Referer": "https://renaiss-collector-bot.com",
                "X-Title": "Renaiss Collector Bot",
            },
            json={
                "model": "openrouter/free",
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_content},
                ],
                "max_tokens": 400,
            },
            timeout=20,
        )
        
        result = response.json()
        
        if "choices" not in result:
            print(f"OpenRouter error response: {result}")
            error_msg = result.get("error", {}).get("message", "Unknown error")
            return f"⚠️ AI temporarily unavailable: {error_msg}"
        
        return result["choices"][0]["message"]["content"]
    
    except Exception as e:
        print(f"OpenRouter exception: {e}")
        return "⚠️ Sorry, I couldn't reach the AI right now. Please try again in a moment."