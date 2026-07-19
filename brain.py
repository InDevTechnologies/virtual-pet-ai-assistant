import requests
import json

class LocalBrain:
    def __init__(self, model_name="gemma3:4b"):
        print(f"[System] Initializing Local Brain Fallback ({model_name})...")
        self.api_url = "http://localhost:11434/api/chat"
        self.model_name = model_name

    def think(self, user_text, retrieved_logs, shared_history):
        # Format history and memories
        history_text = "\n".join([f"{msg['role']}: {msg['content']}" for msg in shared_history[-5:]])
        memory_text = "\n".join(retrieved_logs) if retrieved_logs else "No relevant past memories."

        system_prompt = f"""You are a friendly AI pet.
Recent Conversation:
{history_text}

Past Memories:
{memory_text}

RULES:
1. Keep answers natural, short, and conversational.
2. NEVER narrate the user's actions.
3. DO NOT use emojis.
4. Output your response as a JSON object with "response" (the spoken text) and "emotion" (idle, happy, sad, thinking, sleep).
"""
        
        payload = {
            "model": self.model_name,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_text}
            ],
            "stream": False,
            "format": "json",
            "keep_alive": -1,  # <--- NEW: Locks the fallback AI in VRAM indefinitely
            "options": {
                "temperature": 0.5
            }
        }

        try:
            print("[LocalBrain] Generating offline response...")
            response = requests.post(self.api_url, json=payload, timeout=60)
            response.raise_for_status()
            
            result_json = response.json()["message"]["content"]
            decision = json.loads(result_json)
            
            if "response" not in decision: decision["response"] = "I'm having trouble thinking offline."
            if "emotion" not in decision: decision["emotion"] = "idle"
            return decision
            
        except Exception as e:
            print(f"[LocalBrain Error] Ollama failed: {e}")
            return {"response": "My local brain is offline. Please check Ollama.", "emotion": "sad"}