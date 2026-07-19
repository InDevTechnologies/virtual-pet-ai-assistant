import pyttsx3
import edge_tts
import asyncio
import pygame
import os
import socket
import time

class Voice:
    def __init__(self):
        print("[System] Initializing Dual-Engine Voice module...")
        
        # --- 1. Offline Engine Setup (pyttsx3) ---
        self.offline_engine = pyttsx3.init()
        self.offline_engine.setProperty('rate', 175)
        self.offline_engine.setProperty('volume', 1.0)
        voices = self.offline_engine.getProperty('voices')
        if len(voices) > 1:
            self.offline_engine.setProperty('voice', voices[1].id)
            
        # --- 2. Online Engine Setup (edge-tts via pygame) ---
        pygame.mixer.init()
        self.online_voice_model = "en-US-AnaNeural"
        
        # Pre-rendered filler audio for network delays
        self.thinking_file = "thinking_filler.mp3"
        asyncio.run(self._ensure_fallbacks())
        
        print("[System] Voice module ready. (Online + Offline Fallback)")

    async def _ensure_fallbacks(self):
        # Generates the filler phrase once so it's always ready on the hard drive
        if not os.path.exists(self.thinking_file):
            try:
                c1 = edge_tts.Communicate("Hmm, give me just a second to think about that...", self.online_voice_model, rate="+15%", pitch="+15Hz")
                await c1.save(self.thinking_file)
            except Exception:
                pass

    def _is_connected(self):
        try:
            socket.create_connection(("8.8.8.8", 53), timeout=1.0)
            return True
        except OSError:
            pass
        return False

    def speak(self, text, interrupt_check=None):
        if not text or text.strip() == "":
            return
            
        if self._is_connected():
            print(f"[Voice - Online Mode] Speaking: '{text}'")
            try:
                asyncio.run(self._speak_online(text, interrupt_check))
            except Exception as e:
                # Network failed mid-generation! Instantly rescue it with the offline voice.
                print(f"[Voice Warning] Cloud TTS failed ({e}). Seamlessly switching to offline voice.")
                self._speak_offline(text)
        else:
            print(f"[Voice - Offline Mode] Speaking: '{text}'")
            self._speak_offline(text)

    async def _play_file_async(self, filepath, interrupt_check=None):
        if not os.path.exists(filepath):
            return
        try:
            pygame.mixer.music.load(filepath)
            pygame.mixer.music.play()
            
            while pygame.mixer.music.get_busy():
                if interrupt_check and interrupt_check():
                    print("\n[Voice] 🛑 Interrupted by user gesture or verbal command! Stopping audio.\n")
                    pygame.mixer.music.stop()
                    break
                # Yields control back to the event loop so background downloads continue!
                await asyncio.sleep(0.1) 
                
            pygame.mixer.music.unload()
        except Exception as e:
            print(f"[Voice Error] Playback failed: {e}")

    async def _speak_online(self, text, interrupt_check=None):
        temp_file = f"pet_voice_{int(time.time())}.mp3"
        communicate = edge_tts.Communicate(text, self.online_voice_model, rate="+15%", pitch="+15Hz")
        
        # Start downloading the TTS audio in the background
        save_task = asyncio.create_task(communicate.save(temp_file))
        
        try:
            # Wait up to 10 seconds for the TTS to finish downloading
            # asyncio.shield prevents the background download from being cancelled if it hits the 10s mark!
            await asyncio.wait_for(asyncio.shield(save_task), timeout=10.0)
        except asyncio.TimeoutError:
            # If it takes more than 10 seconds, play the pre-recorded thinking audio!
            print("[Voice Warning] Network is slow. Playing filler audio...")
            await self._play_file_async(self.thinking_file, interrupt_check)
            
            # Now wait for the actual TTS to finish (give it up to 20 additional seconds)
            try:
                await asyncio.wait_for(save_task, timeout=20.0)
            except asyncio.TimeoutError:
                raise Exception("TTS Generation timed out completely.")
        
        # Play the main audio right after. 
        # (It won't abruptly cut off the filler since we properly awaited it to finish above!)
        await self._play_file_async(temp_file, interrupt_check)
        
        # Cleanup
        await asyncio.sleep(0.1) 
        try:
            if os.path.exists(temp_file):
                os.remove(temp_file)
        except OSError:
            pass

    def _speak_offline(self, text):
        self.offline_engine.say(text)
        self.offline_engine.runAndWait()