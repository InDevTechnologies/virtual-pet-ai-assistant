import json
import requests
import re

class PromptManager:
    def __init__(self):
        print("[System] Initializing Context & Intent Manager (Ollama)...")
        self.api_url = "http://localhost:11434/api/chat"
        self.model_name = "gemma3:1b" 
        
        self.system_prompt = """You are the internal brain router for an AI pet.
        Your ONLY job is to output a JSON object to route the user's request and prepare memory searches.
        
        TASK:
        1. Analyze the Latest Message.
        2. Determine the "intent" from this strict list:
           - "weather" (asking about weather, temperature, forecast)
           - "time" (asking for current time, day, or date)
           - "distance" (asking for distance, navigation, or travel time)
           - "news_specific" (asking for news/updates about a specific topic)
           - "news_next" (asking to read the next news article)
           - "news_general" (asking for general news/headlines)
           - "play_music" (asking to play a song/music)
           - "picture" (asking to take a photo/selfie)
           - "vision" (asking what you are holding, looking at, or seeing)
           - "reminder" (asking to set a timer, alarm, or remind them to do something)
           - "chat" (general conversation, answering questions, or anything else not listed)
        3. Extract "parameters" if needed:
           - For "distance", extract the destination.
           - For "news_specific", extract the topic.
           - For "play_music", extract the song and artist.
           - Otherwise, leave as "".
        4. If the message uses pronouns (he, she, it) referring to past context, set "is_recall" to true.
        5. Set "expanded_query" to the rewritten Latest Message.
        
        Respond STRICTLY and ONLY in JSON. DO NOT output any other text.
        Format: {"intent": "chat", "parameters": "", "is_recall": false, "expanded_query": "..."}"""

    def analyze(self, user_text, shared_history=None):
        if shared_history is None:
            shared_history = []
            
        print(f"\n[Manager] GPU analyzing Intent and resolving Pronouns...")
        
        trigger_words = [
            "my", "i", "me", "we", "us", "our", "mine",
            "remember", "recall", "forgot", "forget", "past", "earlier", "said", "told", "name",
            "what", "who", "which", "when", "where", "why", "how", 
            "did", "was", "were", "had", "have", "do", "does", "he", "she", "it", "they", "this", "that"
        ]
        
        pattern = r'\b(?:' + '|'.join(trigger_words) + r')\b'
        forced_recall = bool(re.search(pattern, user_text.lower()))

        context_block = ""
        if shared_history:
            context_block = "--- RECENT HISTORY ---\n"
            for msg in shared_history:
                role = "User" if msg["role"] == "user" else "AI"
                context_block += f"{role}: {msg['content']}\n"
            context_block += "----------------------\n\n"
            
        final_user_prompt = f"{context_block}Latest Message: {user_text}"

        try:
            payload = {
                "model": self.model_name,
                "messages": [
                    {"role": "system", "content": self.system_prompt},
                    {"role": "user", "content": final_user_prompt}
                ],
                "stream": False,
                "format": "json",
                "keep_alive": -1,  # <--- NEW: Locks the model in VRAM indefinitely
                "options": {
                    "temperature": 0.1
                }
            }
            
            response = requests.post(self.api_url, json=payload, timeout=45)
            response.raise_for_status() 
            
            raw_response = response.json()["message"]["content"]
            decision_data = json.loads(raw_response)
            
            llm_guess = decision_data.get("is_recall", False)
            is_recall = llm_guess or forced_recall
            expanded_query = decision_data.get("expanded_query", user_text)
            intent = decision_data.get("intent", "chat")
            parameters = decision_data.get("parameters", "")
            
            print(f"[Manager] Intent Routed: '{intent}' | Params: '{parameters}'")
            if is_recall:
                print(f"[Manager] Expanded Query (Pronouns Resolved): '{expanded_query}'")
            
            return {
                "intent": intent,
                "parameters": parameters,
                "is_recall": is_recall,
                "expanded_query": expanded_query
            }
            
        except Exception as e:
            print(f"[Manager Warning] GPU Offline/failed ({e}). Activating Keyword Safety Net.")
            
            fallback_intent = "chat"
            lower_text = user_text.lower()
            
            if any(w in lower_text for w in ["weather", "temperature", "forecast", "raining", "hot", "cold"]): 
                fallback_intent = "weather"
            elif any(w in lower_text for w in ["time", "day is it", "date"]): 
                fallback_intent = "time"
            elif any(w in lower_text for w in ["how far", "distance", "drive to"]): 
                fallback_intent = "distance"
            elif any(w in lower_text for w in ["news about", "updates on", "going on in"]): 
                fallback_intent = "news_specific"
            elif any(w in lower_text for w in ["next article", "next news", "another one"]): 
                fallback_intent = "news_next"
            elif any(w in lower_text for w in ["news", "headlines"]): 
                fallback_intent = "news_general"
            elif "play " in lower_text or "play music" in lower_text: 
                fallback_intent = "play_music"
            elif any(w in lower_text for w in ["picture", "photo", "selfie"]): 
                fallback_intent = "picture"
            elif any(w in lower_text for w in ["holding", "look at", "what is this", "see", "in my hand", "what about now", "try again"]): 
                fallback_intent = "vision"
            elif any(w in lower_text for w in ["remind", "timer", "alarm"]): 
                fallback_intent = "reminder"
                
            print(f"[Manager Fallback] Rescued Intent: '{fallback_intent}'")
            return {
                "intent": fallback_intent, 
                "parameters": "", 
                "is_recall": forced_recall, 
                "expanded_query": user_text
            }