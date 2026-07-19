import pygame
import os
import glob
import random

class PetFace:
    def __init__(self, width=400, height=400, fullscreen=False):
        print("[System] Initializing Progressive Face Renderer...")
        pygame.init()
        self.width = width
        self.height = height
        self.is_fullscreen = fullscreen
        
        # Internal surface guarantees scaling never crashes
        self.internal_surface = pygame.Surface((self.width, self.height))
        
        if self.is_fullscreen:
            self.screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        else:
            self.screen = pygame.display.set_mode((self.width, self.height))
        
        pygame.display.set_caption("AI Pet Face")
        self.clock = pygame.time.Clock()
        
        self.frames = {}
        self.current_emotion = "sleep"
        self.target_emotion = "idle"
        self.target_intensity = 1.0  
        
        self.current_frame_idx = 0
        self.frame_counter = 0
        self.animation_speed = 4  
        self.is_reversing = False
        
        self.is_blinking = False
        self.last_blink_time = pygame.time.get_ticks()
        self.blink_interval = 4000  

        self.is_thinking = False
        self.is_squeezing = False
        self.next_squeeze_time = pygame.time.get_ticks() + random.randint(45000, 75000)
        
        self.emotion_lock_time = 0
        self.pet_state = "SLEEP"

        self.load_faces()
        if "sleep" in self.frames and self.frames["sleep"]:
            self.current_frame_idx = len(self.frames["sleep"]) - 1
            
        self.running = True

    def load_faces(self):
        print("[System] Loading pre-designed faces into Pygame...")
        emotions = [
            "idle", "idle blink", "happy", "sad", "confused", "sleep", 
            "question", "shy", "top", "bottom", "left", "right", "eye squeeze",
            "right to bottom-right", "right to top-right", 
            "left to bottom-left", "left to top-left",
            "bottom to bottom-left", "bottom to bottom-right",
            "top to top-left", "top to top-right"
        ]
        base_path = "faces"

        for emotion in emotions:
            folder_path = os.path.join(base_path, emotion)
            self.frames[emotion] = []
            
            if os.path.exists(folder_path):
                image_files = sorted(glob.glob(os.path.join(folder_path, "*.png")) + 
                                     glob.glob(os.path.join(folder_path, "*.gif")) +
                                     glob.glob(os.path.join(folder_path, "*.jpg")))
                for img_file in image_files:
                    try:
                        img = pygame.image.load(img_file).convert_alpha()
                        img = pygame.transform.scale(img, (self.width, self.height))
                        self.frames[emotion].append(img)
                    except Exception as e:
                        pass

    def update_emotion(self, emotion, intensity=1.0):
        now = pygame.time.get_ticks()
        reaction_emotions = ["happy", "sad", "shy", "eye squeeze"]
        
        emotion = emotion.lower()
        if emotion == "thinking":
            emotion = "question"
            self.is_thinking = True
        else:
            self.is_thinking = False

        valid_targets = list(self.frames.keys()) + ["bottom-left", "top-left", "bottom-right", "top-right"]
        if emotion not in valid_targets:
            emotion = "idle"

        if emotion in reaction_emotions and self.target_emotion != emotion:
            self.emotion_lock_time = now

        self.target_emotion = emotion
        self.target_intensity = intensity
        
        if emotion != "idle":
            self.is_blinking = False
            
    def set_state(self, new_state):
        self.pet_state = new_state

    def render_loop(self):
        print("[System] Starting Pygame Render Loop...")
        
        base_of = {
            "left to bottom-left": "left", "left to top-left": "left",
            "right to bottom-right": "right", "right to top-right": "right",
            "bottom to bottom-left": "bottom", "bottom to bottom-right": "bottom",
            "top to top-left": "top", "top to top-right": "top"
        }
        
        cross_branch_map = {
            ("left to bottom-left", "bottom"): "bottom to bottom-left",
            ("right to bottom-right", "bottom"): "bottom to bottom-right",
            ("left to top-left", "top"): "top to top-left",
            ("right to top-right", "top"): "top to top-right",
            ("bottom to bottom-left", "left"): "left to bottom-left",
            ("top to top-left", "left"): "left to top-left",
            ("bottom to bottom-right", "right"): "right to bottom-right",
            ("top to top-right", "right"): "right to top-right",
            ("left to bottom-left", "bottom-right"): "bottom to bottom-left",
            ("right to bottom-right", "bottom-left"): "bottom to bottom-right",
            ("left to top-left", "top-right"): "top to top-left",
            ("right to top-right", "top-left"): "top to top-right",
            ("bottom to bottom-left", "top-left"): "left to bottom-left",
            ("top to top-left", "bottom-left"): "left to top-left",
            ("bottom to bottom-right", "top-right"): "right to bottom-right",
            ("top to top-right", "bottom-right"): "right to top-right",
        }

        while self.running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_f:
                        self.is_fullscreen = not self.is_fullscreen
                        if self.is_fullscreen:
                            self.screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
                        else:
                            self.screen = pygame.display.set_mode((self.width, self.height))
                    elif event.key == pygame.K_ESCAPE and self.is_fullscreen:
                        self.is_fullscreen = False
                        self.screen = pygame.display.set_mode((self.width, self.height))

            self.internal_surface.fill((18, 18, 18))
            now = pygame.time.get_ticks()

            if self.target_emotion in ["happy", "sad", "shy", "eye squeeze"] and (now - self.emotion_lock_time >= 5000):
                self.target_emotion = "idle"
                self.emotion_lock_time = 0

            if self.current_emotion in self.frames and self.frames[self.current_emotion]:
                swap_key = (self.current_emotion, self.target_emotion)
                if swap_key in cross_branch_map:
                    new_folder = cross_branch_map[swap_key]
                    if new_folder in self.frames and self.frames[new_folder]:
                        pct = self.current_frame_idx / max(1, len(self.frames[self.current_emotion]) - 1)
                        self.current_emotion = new_folder
                        new_max = len(self.frames[new_folder]) - 1
                        self.current_frame_idx = int(round(pct * new_max))
                
                if self.current_emotion == "idle":
                    self.is_reversing = False
                    if self.target_emotion != "idle":
                        next_emo = self.target_emotion
                        if next_emo in ["bottom-left", "top-left"]: next_emo = "left"
                        elif next_emo in ["bottom-right", "top-right"]: next_emo = "right"
                        
                        if next_emo in self.frames and self.frames[next_emo]:
                            self.current_emotion = next_emo
                            self.current_frame_idx = 0
                        else:
                            self.target_emotion = "idle"
                            
                elif self.current_emotion in base_of:
                    my_base = base_of[self.current_emotion]
                    target_diag = f"{my_base} to {self.target_emotion}" if self.target_emotion in ["bottom-left", "top-left", "bottom-right", "top-right"] else None
                    self.is_reversing = (self.current_emotion != target_diag)
                else:
                    if self.target_emotion == self.current_emotion: self.is_reversing = False
                    elif self.target_emotion in ["bottom-left", "top-left"] and self.current_emotion == "left": self.is_reversing = False 
                    elif self.target_emotion in ["bottom-right", "top-right"] and self.current_emotion == "right": self.is_reversing = False 
                    elif self.target_emotion in ["bottom-left", "bottom-right"] and self.current_emotion == "bottom": self.is_reversing = False 
                    elif self.target_emotion in ["top-left", "top-right"] and self.current_emotion == "top": self.is_reversing = False 
                    else: self.is_reversing = True 

                current_speed = self.animation_speed
                if self.current_emotion == "question": current_speed = int(self.animation_speed / 0.65)
                elif self.current_emotion == "shy": current_speed = 15

                if self.is_squeezing:
                    frames_list = self.frames.get("eye squeeze", [])
                    if frames_list:
                        self.internal_surface.blit(frames_list[self.current_frame_idx], (0, 0))
                        self.frame_counter += 1
                        if self.frame_counter >= current_speed:
                            self.current_frame_idx += 1
                            self.frame_counter = 0
                            if self.current_frame_idx >= len(frames_list):
                                self.is_squeezing = False
                                self.current_emotion = "idle"
                                self.current_frame_idx = 0
                                self.last_blink_time = now
                                self.next_squeeze_time = now + random.randint(45000, 75000)
                    else:
                        self.is_squeezing = False
                elif self.current_emotion == "idle" and self.target_emotion == "idle" and not self.is_thinking:
                    has_idle = "idle" in self.frames and len(self.frames["idle"]) > 0
                    has_blink = "idle blink" in self.frames and len(self.frames["idle blink"]) > 0

                    if now >= self.next_squeeze_time and "eye squeeze" in self.frames and len(self.frames["eye squeeze"]) > 0:
                        self.is_squeezing = True
                        self.current_emotion = "eye squeeze"
                        self.current_frame_idx = 0
                        self.frame_counter = 0
                    elif has_idle and has_blink:
                        if not self.is_blinking:
                            self.internal_surface.blit(self.frames["idle"][0], (0, 0))
                            if now - self.last_blink_time >= self.blink_interval:
                                self.is_blinking = True
                                self.current_frame_idx = 0
                                self.frame_counter = 0
                        else:
                            blink_frames = self.frames["idle blink"]
                            if self.current_frame_idx < len(blink_frames):
                                self.internal_surface.blit(blink_frames[self.current_frame_idx], (0, 0))
                            self.frame_counter += 1
                            if self.frame_counter >= current_speed:
                                self.current_frame_idx += 1
                                self.frame_counter = 0
                                if self.current_frame_idx >= len(blink_frames):
                                    self.is_blinking = False
                                    self.current_frame_idx = 0
                                    self.last_blink_time = now
                    elif has_idle:
                        self.internal_surface.blit(self.frames["idle"][0], (0, 0))
                else:
                    frames_list = self.frames[self.current_emotion]
                    max_frame = len(frames_list) - 1
                    if self.is_thinking and self.current_emotion == "question": max_frame = min(2, max_frame)

                    is_at_target_folder = False
                    if self.current_emotion == self.target_emotion: is_at_target_folder = True
                    elif self.target_emotion in ["bottom-left", "top-left"] and self.current_emotion == f"left to {self.target_emotion}": is_at_target_folder = True
                    elif self.target_emotion in ["bottom-right", "top-right"] and self.current_emotion == f"right to {self.target_emotion}": is_at_target_folder = True
                    elif self.target_emotion in ["bottom-left", "bottom-right"] and self.current_emotion == f"bottom to {self.target_emotion}": is_at_target_folder = True
                    elif self.target_emotion in ["top-left", "top-right"] and self.current_emotion == f"top to {self.target_emotion}": is_at_target_folder = True

                    if is_at_target_folder:
                        if self.current_emotion in ["shy", "happy", "sad", "confused", "question", "sleep", "top", "bottom", "left", "right"]: target_frame = max_frame 
                        else: target_frame = max(0, min(max_frame, int(round(self.target_intensity * max_frame)))) 
                    elif self.is_reversing: target_frame = 0 
                    else: target_frame = max_frame 

                    if self.current_frame_idx > max_frame: self.current_frame_idx = max_frame

                    self.internal_surface.blit(frames_list[self.current_frame_idx], (0, 0))

                    if self.current_frame_idx < target_frame:
                        self.frame_counter += 1
                        if self.frame_counter >= current_speed:
                            self.current_frame_idx += 1
                            self.frame_counter = 0
                            if self.current_frame_idx == max_frame and not is_at_target_folder:
                                diag = None
                                if self.current_emotion == "left" and self.target_emotion in ["bottom-left", "top-left"]: diag = f"left to {self.target_emotion}"
                                elif self.current_emotion == "right" and self.target_emotion in ["bottom-right", "top-right"]: diag = f"right to {self.target_emotion}"
                                elif self.current_emotion == "bottom" and self.target_emotion in ["bottom-left", "bottom-right"]: diag = f"bottom to {self.target_emotion}"
                                elif self.current_emotion == "top" and self.target_emotion in ["top-left", "top-right"]: diag = f"top to {self.target_emotion}"
                                if diag and diag in self.frames and self.frames[diag]:
                                    self.current_emotion = diag
                                    self.current_frame_idx = 0

                    elif self.current_frame_idx > target_frame:
                        self.frame_counter += 1
                        if self.frame_counter >= current_speed:
                            self.current_frame_idx -= 1
                            self.frame_counter = 0
                            if self.current_frame_idx == 0 and not is_at_target_folder:
                                if self.current_emotion in base_of:
                                    self.current_emotion = base_of[self.current_emotion]
                                    self.current_frame_idx = len(self.frames[self.current_emotion]) - 1
                                else:
                                    self.current_emotion = "idle"
                                    self.current_frame_idx = 0
                                    self.last_blink_time = now
                                    
                    elif self.current_frame_idx == target_frame:
                        if target_frame == 0 and not is_at_target_folder and self.is_reversing:
                            if self.current_emotion in base_of:
                                self.current_emotion = base_of[self.current_emotion]
                                self.current_frame_idx = len(self.frames[self.current_emotion]) - 1
                            else:
                                self.current_emotion = "idle"
                                self.current_frame_idx = 0
                                self.last_blink_time = now
                        elif target_frame == max_frame and not is_at_target_folder and not self.is_reversing:
                            diag = None
                            if self.current_emotion == "left" and self.target_emotion in ["bottom-left", "top-left"]: diag = f"left to {self.target_emotion}"
                            elif self.current_emotion == "right" and self.target_emotion in ["bottom-right", "top-right"]: diag = f"right to {self.target_emotion}"
                            elif self.current_emotion == "bottom" and self.target_emotion in ["bottom-left", "bottom-right"]: diag = f"bottom to {self.target_emotion}"
                            elif self.current_emotion == "top" and self.target_emotion in ["top-left", "top-right"]: diag = f"top to {self.target_emotion}"
                            if diag and diag in self.frames and self.frames[diag]:
                                self.current_emotion = diag
                                self.current_frame_idx = 0
            else:
                font = pygame.font.SysFont(None, 48)
                text = font.render(f"[{self.current_emotion}]", True, (0, 255, 204))
                text_rect = text.get_rect(center=(self.width//2, self.height//2))
                self.internal_surface.blit(text, text_rect)

            if self.pet_state != "SLEEP":
                dot_color = (255, 204, 0)
                if self.pet_state == "ACTIVE": dot_color = (0, 255, 100) 
                pygame.draw.circle(self.internal_surface, dot_color, (self.width - 30, 30), 10)

            self.screen.fill((18, 18, 18))
            
            if self.is_fullscreen:
                screen_w, screen_h = self.screen.get_size()
                size = min(screen_w, screen_h) 
                scaled_surface = pygame.transform.smoothscale(self.internal_surface, (size, size))
                x, y = (screen_w - size) // 2, (screen_h - size) // 2
                self.screen.blit(scaled_surface, (x, y))
            else:
                self.screen.blit(self.internal_surface, (0, 0))

            pygame.display.flip()
            self.clock.tick(30) 
        
        pygame.quit()