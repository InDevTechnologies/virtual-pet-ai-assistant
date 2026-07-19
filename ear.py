import pyaudio
import numpy as np
import wave
import io
import json
import time
import collections
import requests
import re
import socket
import threading
from faster_whisper import WhisperModel
import vosk

# --- HARDWARE OVERRIDE ---
# Change from None if you need to force a specific virtual mic
MIC_INDEX = None 

class Ear:
    def __init__(self, model_size="base.en", groq_api_key=None):
        self.groq_api_key = groq_api_key
        print("[System] Initializing Ear Module (Neural VAD + Whisper)...")
        
        self.model_size = model_size
        self.model = WhisperModel(self.model_size, device="cpu", compute_type="int8")
        
        try:
            vosk.SetLogLevel(-1)
            self.vosk_model = vosk.Model(lang="en-us")
            self.vad_available = True
        except Exception as e:
            print(f"[System Error] Vosk model missing: {e}. Cannot run Neural VAD.")
            self.vad_available = False

        self.pa = pyaudio.PyAudio()
        self.sample_rate = 16000
        
        self.interrupt_thread_running = False
        self.interrupted = False
        self.interrupt_thread = None

    def _get_wav_bytes(self, frames):
        wav_io = io.BytesIO()
        with wave.open(wav_io, 'wb') as wf:
            wf.setnchannels(1)
            wf.setsampwidth(self.pa.get_sample_size(pyaudio.paInt16))
            wf.setframerate(self.sample_rate)
            wf.writeframes(b"".join(frames))
        return wav_io.getvalue()

    def _is_connected(self):
        try:
            socket.create_connection(("8.8.8.8", 53), timeout=1.0)
            return True
        except OSError:
            pass
        return False

    def _is_hallucination(self, text):
        cleaned_text = re.sub(r'[^\w\s]', '', text).strip().lower()
        cleaned_text = re.sub(r'\s+', ' ', cleaned_text) 
        if len(cleaned_text) <= 2: return True
        ghosts = [
            "you", "thank you", "thanks for watching", "im sorry", "am", "bye", "ok", "a", "oh", "so", "go",
            "thank you very much", "thank you so much", "thankyou very much", "thankyou yery much",
            "thanks", "subscribe", "please subscribe", "thanks for tuning in", "well see you in the next video",
            "we will see you in the next video", "see you in the next one", "see you next time", "bye bye", 
            "make sure to subscribe", "ill see you in the next one", "ill see you in the next video",
            "ah", "up", "ah up"
        ]
        if cleaned_text in ghosts: return True
        words = cleaned_text.split()
        if len(words) >= 3 and len(set(words)) == 1: return True
        return False

    def start_interrupt_listener(self):
        self.interrupted = False
        self.interrupt_thread_running = True
        self.interrupt_thread = threading.Thread(target=self._interrupt_worker, daemon=True)
        self.interrupt_thread.start()

    def stop_interrupt_listener(self):
        self.interrupt_thread_running = False
        if self.interrupt_thread and self.interrupt_thread.is_alive():
            self.interrupt_thread.join(timeout=1.0)
        time.sleep(0.1) 

    def _interrupt_worker(self):
        time.sleep(0.5) 
        stream = None
        try:
            kwargs = {
                'format': pyaudio.paInt16,
                'channels': 1,
                'rate': self.sample_rate,
                'input': True,
                'frames_per_buffer': 1024
            }
            if MIC_INDEX is not None:
                kwargs['input_device_index'] = MIC_INDEX
                
            try:
                stream = self.pa.open(**kwargs)
            except Exception:
                kwargs.pop('input_device_index', None)
                stream = self.pa.open(**kwargs)

            # --- SMART INTERRUPT: Uses Neural Net instead of raw volume! ---
            vosk_interrupt = vosk.KaldiRecognizer(self.vosk_model, self.sample_rate)
            
            while self.interrupt_thread_running:
                data = stream.read(1024, exception_on_overflow=False)
                
                if vosk_interrupt.AcceptWaveform(data):
                    res = json.loads(vosk_interrupt.Result())
                    text = res.get("text", "").lower()
                else:
                    partial = json.loads(vosk_interrupt.PartialResult())
                    text = partial.get("partial", "").lower()

                fast_words = text.split()
                if "stop" in fast_words or "shut" in fast_words:
                    print(f"\n[Ear] Emergency verbal interrupt detected ('{text}')! Cutting audio...")
                    self.interrupted = True
                    break
                    
        except Exception:
            pass
        finally:
            if stream:
                stream.stop_stream()
                stream.close()

    def listen_for_command(self, timeout=2.0, phrase_time_limit=15.0, visual_wake_check=None):
        if not self.vad_available:
            return None
            
        kwargs = {
            'format': pyaudio.paInt16,
            'channels': 1,
            'rate': self.sample_rate,
            'input': True,
            'frames_per_buffer': 2000
        }
        if MIC_INDEX is not None:
            kwargs['input_device_index'] = MIC_INDEX
            
        try:
            stream = self.pa.open(**kwargs)
        except Exception as e:
            print(f"[Ear Error] Mic {MIC_INDEX} failed ({e}). Falling back to Default...")
            kwargs.pop('input_device_index', None)
            stream = self.pa.open(**kwargs)
            
        vosk_rec = vosk.KaldiRecognizer(self.vosk_model, self.sample_rate)
        
        frames = []
        # --- ACOUSTIC MEMORY: 2.5 seconds of pre-roll ensures first words are captured ---
        pre_roll = collections.deque(maxlen=20) 
        
        is_speaking = False
        start_time = time.time()
        phrase_start_time = None
        silence_timeout = 0
        
        try:
            while True:
                if visual_wake_check and visual_wake_check():
                    print("\n[Ear] VISUAL OVERRIDE (Rock On) DETECTED! Flushing garbage audio buffer...")
                    return "<VISUAL_WAKE>"

                data = stream.read(2000, exception_on_overflow=False)
                audio_np = np.frombuffer(data, dtype=np.int16).astype(np.float32) / 32768.0
                vol = np.max(np.abs(audio_np))
                
                if not is_speaking and (time.time() - start_time) > timeout:
                    return None
                    
                if is_speaking and (time.time() - phrase_start_time) > phrase_time_limit:
                    break

                is_boundary = vosk_rec.AcceptWaveform(data)
                
                if is_boundary:
                    res = json.loads(vosk_rec.Result())
                    current_text = res.get("text", "").strip()
                else:
                    partial = json.loads(vosk_rec.PartialResult())
                    current_text = partial.get("partial", "").strip()

                if current_text:
                    fast_words = current_text.lower().split()
                    if "stop" in fast_words or "shut" in fast_words:
                        print("\n[Ear] EMERGENCY OVERRIDE: 'Stop' heard in live stream! Cutting audio...")
                        return "stop"

                # --- HYBRID VAD: Vosk opens the stream, Volume securely closes it ---
                if current_text:
                    if not is_speaking:
                        is_speaking = True
                        phrase_start_time = time.time()
                        frames = list(pre_roll) 
                    frames.append(data)
                    
                    if vol > 0.015:
                        silence_timeout = 0
                    else:
                        silence_timeout += 1
                        if silence_timeout > 15: 
                            break
                else:
                    if is_speaking:
                        frames.append(data)
                        silence_timeout += 1
                        if silence_timeout > 15: 
                            break
                    else:
                        pre_roll.append(data)
                            
        finally:
            stream.stop_stream()
            stream.close()

        if not frames:
            return None
            
        raw_audio = b"".join(frames)
        audio_np = np.frombuffer(raw_audio, dtype=np.int16).astype(np.float32) / 32768.0
        
        if np.max(np.abs(audio_np)) < 0.002:
            return None 

        full_text = ""
        engine_used = ""
        is_online = self._is_connected()
        wav_bytes = self._get_wav_bytes(frames)

        if is_online and self.groq_api_key:
            try:
                url = "https://api.groq.com/openai/v1/audio/transcriptions"
                headers = {"Authorization": f"Bearer {self.groq_api_key}"}
                files = {"file": ("audio.wav", wav_bytes, "audio/wav")}
                data = {"model": "whisper-large-v3-turbo", "language": "en"}
                
                response = requests.post(url, headers=headers, files=files, data=data, timeout=5)
                response.raise_for_status()
                full_text = response.json().get("text", "").strip()
                
                if full_text and self._is_hallucination(full_text): full_text = ""
                elif full_text: engine_used = "Groq"
            except Exception:
                pass

        if not full_text:
            segments, info = self.model.transcribe(audio_np, beam_size=5, condition_on_previous_text=False)
            full_text = " ".join([segment.text for segment in segments]).strip()
            
            if full_text and self._is_hallucination(full_text): full_text = ""
            elif full_text: engine_used = "Whisper"

        if not full_text:
            return None
            
        print(f"[Ear - {engine_used}] Heard: '{full_text}'", flush=True)
        return full_text
        
    def close(self):
        self.stop_interrupt_listener()
        self.pa.terminate()

    def __del__(self):
        self.close()