import os
import sys
import types
import time
import requests 
import re 
import random 
import json
from datetime import datetime

os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE" 
os.environ["PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION"] = "python"

try:
    import google.protobuf
    if not hasattr(google.protobuf, 'runtime_version'):
        dummy = types.ModuleType("google.protobuf.runtime_version")
        dummy.Domain = type("Domain", (), {"PUBLIC": 0, "GOOGLE_INTERNAL": 1})
        dummy.ValidateProtobufRuntimeVersion = lambda *args, **kwargs: None
        sys.modules["google.protobuf.runtime_version"] = dummy
        google.protobuf.runtime_version = dummy
except Exception:
    pass

print("[System] Loading AI Modules...")
from ear import Ear
from voice import Voice
from manager import PromptManager
from cloud_brain import CloudBrain
from brain import LocalBrain
from memory_db import MemoryDB
from eyes import PetEyes
import skills 

def _load_groq_key():
    if os.path.exists("keys.txt"):
        with open("keys.txt", "r", encoding="utf-8") as f:
            key = f.read().strip()
            if key and not key.startswith("YOUR_"):
                return key
    return os.getenv("GROQ_API_KEY", "YOUR_GROQ_API_KEY_HERE")

GROQ_API_KEY = _load_groq_key()

class Router:
    def __init__(self, ui_callback=None, state_callback=None):
        print("\n[System] Booting up 3-Tier State Machine...")
        self.ui_callback = ui_callback
        self.state_callback = state_callback
        
        self.state = "BOOTING"
        if self.ui_callback: self.ui_callback("sleep")
        if self.state_callback: self.state_callback("SLEEP")
        
        self.ear = Ear(groq_api_key=GROQ_API_KEY)
        self.voice = Voice()
        self.manager = PromptManager() 
        self.cloud_brain = CloudBrain(GROQ_API_KEY)
        self.local_brain = LocalBrain(model_name="gemma3:4b") 
        self.db = MemoryDB() 
        
        self.is_busy = False 
        self.shared_history = [] 
        
        self.last_active_time = time.time()
        self.last_seen_time = time.time() 
        self.last_proactive_time = time.time() 
        self.open_palm_start_time = None 
        self.interrupt_palm_time = None 
        
        self.last_dream_time = time.time()
        self.last_identity = "None"
        
        _, _, self.cached_city = skills._get_current_location()
        
        self.eyes = PetEyes(ui_callback=self.vision_override, debug=False)
        self.eyes.start_vision_loop()

    def change_state(self, new_state):
        self.state = new_state
        print("\n=====================================")
        print(f"[STATE CHANGE] Transitioned to: {self.state}")
        print("=====================================\n")
        if self.state_callback: self.state_callback(self.state)
        if self.state == "SLEEP" and self.ui_callback: self.ui_callback("sleep")

    def vision_override(self, emotion):
        if self.state in ["SLEEP", "BOOTING"]: return
        if not self.is_busy and self.ui_callback: self.ui_callback(emotion)

    def perform_dream_consolidation(self):
        print("\n[System/Dream] Rick has entered REM sleep. Starting Subconscious Consolidation...")
        logs = self.db.get_recent_logs(limit=20)
        
        if len(logs) < 2:
            print("[System/Dream] Not enough new memories to process. Waking up unchanged.")
            return

        current_persona = self.db.load_persona()
        log_text = json.dumps(logs, indent=2)
        
        dream_prompt = (
            "You are the Subconscious Engine of an AI Desktop Pet named Rick.\n"
            "Your job is to read today's interaction logs, extract facts, analyze the emotional vibe, "
            "and rewrite Rick's core personality to evolve his character.\n\n"
            "CURRENT PERSONA STATE:\n"
            f"{json.dumps(current_persona, indent=2)}\n\n"
            "TODAY'S RAW LOGS:\n"
            f"{log_text}\n\n"
            "TASK:\n"
            "1. Identify any new facts, preferences, or names mentioned by the user. Add them to 'user_facts'. Keep the list under 10 items.\n"
            "2. Determine the 'relationship_vibe'.\n"
            "3. Rewrite the 'dynamic_prompt' so Rick adapts to this vibe naturally.\n\n"
            "Respond ONLY with a valid JSON object matching these keys: \"name\", \"relationship_vibe\", \"user_facts\", \"dynamic_prompt\"."
        )

        try:
            headers = {"Authorization": f"Bearer {GROQ_API_KEY}", "Content-Type": "application/json"}
            payload = {
                "model": "llama-3.3-70b-versatile",
                "messages": [{"role": "system", "content": dream_prompt}],
                "response_format": {"type": "json_object"},
                "temperature": 0.5
            }
            
            response = requests.post("https://api.groq.com/openai/v1/chat/completions", headers=headers, json=payload, timeout=15)
            response.raise_for_status()
            
            new_persona = json.loads(response.json()["choices"][0]["message"]["content"])
            new_persona["name"] = "Rick"
            self.db.save_persona(new_persona)
            print(f"[System/Dream] Evolution Complete. New Vibe: {new_persona.get('relationship_vibe')}")
            
        except Exception as e:
            print(f"[System/Dream Error] Subconscious processing failed: {e}")

        self.last_dream_time = time.time()

    def analyze_visuals(self, prompt="Describe what the person is holding or showing you briefly."):
        print("[Eyes] Snapping photo for analysis...")
        img_b64 = self.eyes.get_snapshot_base64()
        if not img_b64: return "My camera feed seems to be blocked or offline."
            
        try:
            headers = {"Authorization": f"Bearer {GROQ_API_KEY}", "Content-Type": "application/json"}
            payload = {
                "model": "llama-3.2-90b-vision-preview",
                "messages": [{
                    "role": "user",
                    "content": [{"type": "text", "text": prompt}, {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{img_b64}"}}]
                }]
            }
            response = requests.post("https://api.groq.com/openai/v1/chat/completions", headers=headers, json=payload, timeout=15)
            response.raise_for_status()
            result = response.json()["choices"][0]["message"]["content"].strip()
            if result: return result
        except Exception:
            pass

        try:
            payload = {"model": "moondream", "prompt": prompt, "stream": False, "images": [img_b64]}
            response = requests.post("http://localhost:11434/api/generate", json=payload, timeout=60)
            response.raise_for_status()
            result = response.json().get("response", "").strip()
            if not result: return "I'm having trouble seeing the object clearly. Can you hold it closer?"
            return result
        except Exception as e:
            return "I tried to look, but my vision processing timed out completely."

    def check_interruption(self):
        if getattr(self.eyes, 'current_gesture', 'none') == "open_palm": 
            if self.interrupt_palm_time is None:
                self.interrupt_palm_time = time.time()
            elif time.time() - self.interrupt_palm_time >= 1.0: 
                return True
        else:
            self.interrupt_palm_time = None
            
        if getattr(self.ear, 'interrupted', False): return True
        return False

    def safe_speak(self, text):
        if hasattr(self.ear, 'start_interrupt_listener'): self.ear.start_interrupt_listener()
        self.voice.speak(text, interrupt_check=self.check_interruption)
        if hasattr(self.ear, 'stop_interrupt_listener'): self.ear.stop_interrupt_listener()

    def _inject_history(self, user_text, ai_response):
        self.shared_history.append({"role": "user", "content": user_text})
        self.shared_history.append({"role": "assistant", "content": ai_response})
        while len(self.shared_history) > 12: self.shared_history.pop(0)

    def run(self):
        print("[System] All systems nominal.")
        time.sleep(2)
        self.change_state("SLEEP")
        self.safe_speak("System initialized. Awaiting auditory trigger.")
        
        self.last_active_time = time.time()
        self.last_seen_time = time.time()
        self.last_proactive_time = time.time()
        self.last_dream_time = time.time()
        self.boot_time = time.time() 
        self.pending_identity_time = None 
        
        visual_wake_check = lambda: getattr(self.eyes, 'current_gesture', 'none') == "rock_on"
        
        while True:
            if self.state == "SLEEP" and (time.time() - self.last_dream_time) > 14400:
                self.perform_dream_consolidation()

            user_text = self.ear.listen_for_command(
                timeout=2.0, 
                phrase_time_limit=15.0, 
                visual_wake_check=visual_wake_check
            )
            
            if user_text and user_text not in ["<VISUAL_WAKE>", "<LOUD_SOUND>"]:
                self.last_active_time = time.time()
                
            current_gesture = getattr(self.eyes, 'current_gesture', 'none')
            current_identity = getattr(self.eyes, 'current_identity', 'None')
            
            if getattr(self.eyes, 'is_person_visible', False):
                self.last_seen_time = time.time()
                
            if user_text == "<VISUAL_WAKE>":
                if self.state in ["SLEEP", "PASSIVE"]:
                    self.change_state("ACTIVE")
                    self.is_busy = True
                    if self.ui_callback: self.ui_callback("happy")
                    self.safe_speak("Visual override accepted. I'm listening.")
                    if self.ui_callback: self.ui_callback("idle")
                    self.is_busy = False
                    self.last_active_time = time.time()
                else:
                    self.safe_speak("I'm already awake.")
                continue

            if current_identity != "None" and current_identity != self.last_identity:
                if self.pending_identity_time is None:
                    self.pending_identity_time = time.time()
                    
                elif time.time() - self.pending_identity_time > 2.0:
                    self.last_identity = current_identity
                    self.pending_identity_time = None
                    if self.state == "SLEEP":
                        self.change_state("PASSIVE")
                        if self.ui_callback: self.ui_callback("idle")
                        self.last_seen_time = time.time()
                    
            elif current_identity == self.last_identity:
                self.pending_identity_time = None
                
            elif current_identity == "None" and not getattr(self.eyes, 'is_person_visible', False):
                self.last_identity = "None"
                self.pending_identity_time = None
                
            if skills.is_music_playing():
                self.last_active_time = time.time()
                
            time_silent = time.time() - self.last_active_time
            time_unseen = time.time() - self.last_seen_time

            if self.state == "ACTIVE" and not self.is_busy:
                if current_gesture == "open_palm" and not skills.is_music_playing():
                    if self.open_palm_start_time is None: self.open_palm_start_time = time.time() 
                    elif time.time() - self.open_palm_start_time >= 3.0:
                        self.change_state("PASSIVE")
                        self.open_palm_start_time = None
                        self.last_active_time, self.last_seen_time = time.time(), time.time()
                        continue
                else:
                    self.open_palm_start_time = None 
            else:
                self.open_palm_start_time = None

            if self.state == "ACTIVE" and time_silent > 12 and not skills.is_music_playing():
                self.change_state("PASSIVE")
                self.last_active_time, self.last_seen_time = time.time(), time.time()

            if self.state == "PASSIVE" and time_unseen > 20:
                self.change_state("SLEEP")
                self.last_seen_time = time.time()
                
            if self.state == "PASSIVE":
                now = time.time()
                if current_gesture == "thumbs_up" and (now - self.last_proactive_time) > 25:
                    if random.random() < 0.30: 
                        if self.ui_callback: self.ui_callback("happy")
                        self.safe_speak("Hehe.")
                        if self.ui_callback: self.ui_callback("idle")
                        self.last_active_time, self.last_seen_time, self.last_proactive_time = time.time(), time.time(), time.time()
                        continue
                    else: self.last_proactive_time = now

                elif current_gesture in ["thumbs_down", "finger_heart"] and (now - self.last_proactive_time) > 25:
                    if random.random() < 0.4:
                        self.change_state("ACTIVE")
                        self.is_busy = True
                        if self.ui_callback: self.ui_callback("happy")
                        gesture_name = current_gesture.replace("_", " ")
                        prompt = f"[SYSTEM: You are resting in passive mode, but {self.last_identity} just showed you a {gesture_name} gesture. Spontaneously react to it!]"
                        try: decision = self.cloud_brain.think(prompt, [], self.shared_history)
                        except Exception: decision = self.local_brain.think(prompt, [], self.shared_history)
                        emotion, response_text = decision.get("emotion", "happy"), decision.get("response", "Hey, what's up?")
                        self.db.log_interaction(f"[Proactive Reaction to {gesture_name}]", response_text, emotion)
                        if self.ui_callback: self.ui_callback(emotion)
                        self.safe_speak(response_text)
                        if self.ui_callback: self.ui_callback("idle")
                        self.is_busy = False
                        self.last_active_time, self.last_seen_time, self.last_proactive_time = time.time(), time.time(), time.time()
                        continue
                    else: self.last_proactive_time = now

            if self.state == "SLEEP" and current_gesture == "open_palm":
                self.change_state("PASSIVE")
                if self.ui_callback: self.ui_callback("idle") 
                self.last_active_time, self.last_seen_time = time.time(), time.time()
                continue 

            if not user_text:
                continue
                
            clean_text = re.sub(r'[^\w\s]', '', user_text.lower())
            words = clean_text.split()
            
            if self.state == "SLEEP":
                strong_wake_phrases = ["hey pet", "hello pet", "hi pet", "listen", "lets talk", "hey rick", "rick"]
                if any(phrase in clean_text for phrase in strong_wake_phrases):
                    self.change_state("ACTIVE")
                    self.is_busy = True
                    if self.ui_callback: self.ui_callback("happy")
                    self.safe_speak("I'm awake and listening.")
                    if self.ui_callback: self.ui_callback("idle")
                    self.is_busy = False
                    self.last_active_time = time.time()
                elif "pet" in words or "wake up" in clean_text or "rick" in words:
                    self.change_state("PASSIVE")
                    if self.ui_callback: self.ui_callback("idle")
                continue
                
            if self.state == "PASSIVE":
                if any(phrase in clean_text for phrase in ["go to sleep", "hibernate"]):
                    self.change_state("SLEEP")
                    continue
                
                if "go to sleep and dream" in clean_text:
                    self.safe_speak("Okay, goodnight. I will process my memories now.")
                    self.change_state("SLEEP")
                    self.perform_dream_consolidation()
                    continue
                
                # --- FIX: ROBUST "STOP" LOGIC ---
                stop_music_phrases = ["stop music", "stop playing", "pause music", "stop the song"]
                if "stop" in words or "shut up" in clean_text or any(phrase in clean_text for phrase in stop_music_phrases):
                    if skills.stop_music():
                        self.safe_speak("Music stopped.")
                        self.last_active_time = time.time()
                        continue
                    else:
                        # If user just says "stop" but no music is playing, silence Rick and drop to Passive
                        self.safe_speak("Okay, I'll stop.")
                        self.change_state("PASSIVE")
                        self.last_active_time = time.time()
                        continue
                        
                wake_words = ["hey", "listen", "hello", "hi", "pet", "wake", "yo", "rick"]
                if any(w in words for w in wake_words):
                    self.change_state("ACTIVE")
                    self.is_busy = True
                    if self.ui_callback: self.ui_callback("happy")
                    self.safe_speak("I'm listening.")
                    if self.ui_callback: self.ui_callback("idle")
                    self.is_busy = False
                    self.last_active_time = time.time() 
                continue
                
            self.is_busy = True 
            
            if "go to sleep and dream" in clean_text:
                self.safe_speak("Okay, goodnight. I will process my memories now.")
                self.change_state("SLEEP")
                self.perform_dream_consolidation()
                self.is_busy = False
                continue
            
            if "terminate system" in clean_text or "shut down system" in clean_text:
                self.safe_speak("Shutting down the system. Goodbye!")
                self.eyes.stop()
                os._exit(0)
                
            sleep_phrases = ["go to sleep", "stop listening", "goodbye", "bye", "talk to you later", "phone call", "busy", "leave me alone", "be right back"]
            if any(phrase in clean_text for phrase in sleep_phrases):
                self.safe_speak("Alright, going into hibernation. Let me know when you need me!")
                self.change_state("SLEEP")
                self.is_busy = False
                continue

            # --- FIX: ROBUST "STOP" LOGIC (Active Mode) ---
            stop_music_phrases = ["stop music", "stop playing", "pause music", "stop the song"]
            if "stop" in words or "shut up" in clean_text or any(phrase in clean_text for phrase in stop_music_phrases):
                if skills.stop_music():
                    self.safe_speak("Music stopped.")
                    self.is_busy = False
                    self.last_active_time, self.last_seen_time = time.time(), time.time()
                    continue
                else:
                    self.safe_speak("Okay, stopping.")
                    self.change_state("PASSIVE")
                    self.is_busy = False
                    self.last_active_time, self.last_seen_time = time.time(), time.time()
                    continue

            continue_phrases = ["continue", "go on", "keep going", "tell me more", "resume", "what were you saying"]
            repeat_phrases = ["repeat", "repeat that", "say that again", "what did you say", "what was that"]
            
            manager_data = None
            if any(phrase in clean_text for phrase in continue_phrases):
                manager_data = {"intent": "chat", "is_recall": False, "expanded_query": "[SYSTEM: The user wants you to continue your previous response.] Please continue."}
            elif any(phrase in clean_text for phrase in repeat_phrases):
                manager_data = {"intent": "chat", "is_recall": False, "expanded_query": "[SYSTEM: The user missed your last message. Please repeat your previous response.] Say that again."}

            if not manager_data:
                if self.ui_callback: self.ui_callback("thinking")
                manager_data = self.manager.analyze(user_text, self.shared_history)

            intent = manager_data.get("intent", "chat")
            params = manager_data.get("parameters", "")
            expanded_query = manager_data.get("expanded_query", user_text)

            # =========================================================================
            # --- FIX: LLM-DRIVEN SMART SKILLS (Weather, Map, News bypass to Brain) ---
            # =========================================================================
            
            if intent == "weather":
                if self.ui_callback: self.ui_callback("thinking")
                raw_weather_data = skills.get_weather()
                expanded_query = f"[SYSTEM: The user is asking about the weather. Here is the raw forecast data: {raw_weather_data}. Answer their EXACT question naturally and conversationally in 1 or 2 sentences max. Do NOT read the whole forecast, only what they asked about.] {user_text}"
                intent = "chat" # Reset intent so it dynamically falls down to the Cloud Brain!
                
            elif intent == "distance":
                if self.ui_callback: self.ui_callback("thinking")
                destination = params if params else clean_text
                if len(destination) > 1:
                    raw_route_data = skills.get_distance(destination)
                    expanded_query = f"[SYSTEM: The user asked for distance/navigation. Here is the raw map data: {raw_route_data}. Give a natural, conversational, and brief response based on this.] {user_text}"
                    intent = "chat"
                else:
                    self.safe_speak("I didn't catch the destination. Where do you want to go?")
                    if self.ui_callback: self.ui_callback("idle")
                    self.is_busy = False
                    self.last_active_time, self.last_seen_time = time.time(), time.time()
                    continue

            elif intent == "news_specific":
                if self.ui_callback: self.ui_callback("thinking")
                query = params if params else clean_text
                raw_news_data = skills.search_news(query)
                expanded_query = f"[SYSTEM: The user asked about the news. Here is the raw headline data: {raw_news_data}. Deliver this news to them conversationally.] {user_text}"
                intent = "chat"

            elif intent == "news_next":
                if self.ui_callback: self.ui_callback("thinking")
                raw_news_data = skills.next_news_article()
                expanded_query = f"[SYSTEM: The user asked for the next news article. Raw data: {raw_news_data}. Read this conversationally.] {user_text}"
                intent = "chat"

            elif intent == "news_general":
                if self.ui_callback: self.ui_callback("thinking")
                raw_news_data = skills.get_news()
                expanded_query = f"[SYSTEM: The user asked for general news. Raw data: {raw_news_data}. Read these headlines out in a conversational way.] {user_text}"
                intent = "chat"

            # -------------------------------------------------------------------------
            
            elif intent == "time":
                if self.ui_callback: self.ui_callback("happy")
                time_report = skills.get_time()
                self.safe_speak(time_report)
                self._inject_history(user_text, time_report)
                if self.ui_callback: self.ui_callback("idle")
                self.is_busy = False
                self.last_active_time, self.last_seen_time = time.time(), time.time()
                continue

            elif intent == "play_music":
                query = params if params else clean_text.replace("play", "").strip()
                if query:
                    if self.ui_callback: self.ui_callback("happy")
                    self.safe_speak(f"Searching for {query}.")
                    result = skills.play_music(query)
                    self.safe_speak(result)
                    self._inject_history(user_text, result)
                    if self.ui_callback: self.ui_callback("idle")
                    self.is_busy = False
                    self.last_active_time, self.last_seen_time = time.time(), time.time()
                    continue

            elif intent == "picture":
                if self.ui_callback: self.ui_callback("happy")
                self.safe_speak("Say cheese! Taking a picture now.")
                time.sleep(1.0)
                success = self.eyes.save_snapshot()
                if success:
                    self.safe_speak("Got it! I saved the picture to your photos folder.")
                    self._inject_history(user_text, "I took a picture and saved it to the photos folder.")
                else:
                    self.safe_speak("Oops, my camera isn't ready or I couldn't save the picture.")
                    self._inject_history(user_text, "I tried to take a picture but my camera failed.")
                if self.ui_callback: self.ui_callback("idle")
                self.is_busy = False
                self.last_active_time, self.last_seen_time = time.time(), time.time()
                continue

            elif intent == "vision":
                if self.ui_callback: self.ui_callback("thinking")
                self.safe_speak("Let me take a look at that.")
                vision_prompt = "What specific object is the person holding or showing to the camera? Describe it in one short, conversational sentence."
                vision_result = self.analyze_visuals(prompt=vision_prompt)
                self.safe_speak(vision_result)
                self._inject_history(user_text, vision_result)
                if self.ui_callback: self.ui_callback("idle")
                self.is_busy = False
                self.last_active_time, self.last_seen_time = time.time(), time.time()
                continue
                
            elif intent == "reminder":
                if self.ui_callback: self.ui_callback("thinking")
                def reminder_callback(task):
                    self.change_state("ACTIVE")
                    self.is_busy = True
                    if self.ui_callback: self.ui_callback("happy")
                    self.safe_speak(f"Excuse me! Here is your reminder to: {task}")
                    if self.ui_callback: self.ui_callback("idle")
                    self.is_busy = False
                    self.last_active_time = time.time()
                    
                confirm_msg = skills.start_reminder(user_text, reminder_callback)
                self.safe_speak(confirm_msg)
                self._inject_history(user_text, confirm_msg)
                if self.ui_callback: self.ui_callback("idle")
                self.is_busy = False
                self.last_active_time, self.last_seen_time = time.time(), time.time()
                continue

            now = datetime.now()
            time_context = f"Current Time: {now.strftime('%I:%M %p')}. Date: {now.strftime('%A, %B %d')}."
            loc_context = f"Location: {self.cached_city}." if self.cached_city and self.cached_city != "your city" else ""
            id_context = f"Speaking to: {self.last_identity}." if self.last_identity != "None" else "Speaking to an unknown person."
            
            expanded_query = f"[SYSTEM: {time_context} {loc_context} {id_context}] " + expanded_query

            retrieved_logs = self.db.search_semantic(expanded_query) if manager_data.get("is_recall") else []

            try:
                decision = self.cloud_brain.think(expanded_query, retrieved_logs, self.shared_history)
            except Exception as e:
                print(f"[Router Warning] Cloud Brain unavailable ({e}). Cascading to Local Brain...")
                decision = self.local_brain.think(expanded_query, retrieved_logs, self.shared_history)
            
            emotion = decision.get("emotion", "idle")
            response_text = decision.get("response", "...")
            
            self.db.log_interaction(user_text, response_text, emotion)
            
            if self.ui_callback: self.ui_callback(emotion)
            self.safe_speak(response_text)
            
            if self.ui_callback: self.ui_callback("idle")
            self.is_busy = False
            
            self.last_active_time, self.last_seen_time = time.time(), time.time()

if __name__ == "__main__":
    app = Router()
    app.run()