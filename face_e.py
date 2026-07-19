import pygame
import os
import glob
import random
import math

class PetFace:
    def __init__(self, width=400, height=400, fullscreen=False):
        print("[System] Initializing Experimental Mathematical Face Renderer...")
        pygame.init()
        self.width = width
        self.height = height
        self.is_fullscreen = fullscreen
        
        self.internal_surface = pygame.Surface((self.width, self.height))
        
        if self.is_fullscreen:
            self.screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        else:
            self.screen = pygame.display.set_mode((self.width, self.height))
        
        pygame.display.set_caption("AI Pet Face (Math Edition)")
        self.clock = pygame.time.Clock()
        
        self.frames = {}
        self.current_emotion = "sleep"
        self.target_emotion = "idle"
        self.target_intensity = 1.0  
        
        self.current_frame_idx = 0
        self.frame_counter = 0
        self.animation_speed = 4  
        
        self.is_blinking = False
        self.last_blink_time = pygame.time.get_ticks()
        self.blink_interval = 4000  

        self.is_thinking = False
        self.is_squeezing = False
        self.next_squeeze_time = pygame.time.get_ticks() + random.randint(45000, 75000)
        
        self.pet_state = "SLEEP"

        # --- EXPERIMENTAL PROCEDURAL VARIABLES ---
        self.eye_x = 0.0
        self.eye_y = 0.0
        self.target_eye_x = 0.0
        self.target_eye_y = 0.0
        
        self.proc_blink_height_max = 190.0 
        self.proc_blink_height = self.proc_blink_height_max
        self.proc_is_blinking = False
        self.proc_blink_speed = 0.0

        self.load_faces()
        if "sleep" in self.frames and self.frames["sleep"]:
            self.current_frame_idx = len(self.frames["sleep"]) - 1
            
        self.running = True

    def load_faces(self):
        print("[System] Loading pre-designed fallback faces into Pygame...")
        emotions = [
            "idle", "idle blink", "happy", "sad", "confused", "sleep", 
            "question", "shy", "eye squeeze"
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
                    except Exception:
                        pass

    def update_emotion(self, emotion, intensity=1.0):
        emotion = emotion.lower()
        if emotion == "thinking":
            emotion = "question"
            self.is_thinking = True
        else:
            self.is_thinking = False

        # Map directions to exact mathematical target offsets
        dir_map = {
            "idle": (0, 0), "left": (-1, 0), "right": (1, 0),
            "top": (0, -1), "bottom": (0, 1),
            "top-left": (-1, -1), "top-right": (1, -1),
            "bottom-left": (-1, 1), "bottom-right": (1, 1)
        }
        
        if emotion in dir_map:
            dx, dy = dir_map[emotion]
            
            # --- FIX 1: Vector Normalization ---
            # This ensures diagonal travel traces a smooth ellipse instead of a rigid square!
            length = math.hypot(dx, dy)
            if length > 0:
                dx = dx / length
                dy = dy / length
                
            max_travel_x = 42.0 
            max_travel_y = 80.0 
            self.target_eye_x = dx * max_travel_x * intensity
            self.target_eye_y = dy * max_travel_y * intensity
        else:
            self.target_eye_x = 0.0
            self.target_eye_y = 0.0

        valid_targets = list(self.frames.keys()) + list(dir_map.keys())
        if emotion not in valid_targets:
            emotion = "idle"

        self.target_emotion = emotion
        self.target_intensity = intensity
        
        if emotion != "idle":
            self.is_blinking = False
            
    def set_state(self, new_state):
        self.pet_state = new_state

    def render_loop(self):
        print("[System] Starting Experimental Mathematical Render Loop...")
        
        procedural_directions = ["idle", "left", "right", "top", "bottom", "top-left", "top-right", "bottom-left", "bottom-right"]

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

            self.internal_surface.fill((0, 0, 0))
            now = pygame.time.get_ticks()

            # Transitioning FROM Images TO Procedural Math
            if self.target_emotion in procedural_directions and self.current_emotion not in procedural_directions and not self.is_squeezing:
                if self.current_emotion in self.frames and len(self.frames[self.current_emotion]) > 0:
                    current_speed = self.animation_speed
                    if self.current_emotion == "question": current_speed = int(self.animation_speed / 0.65)
                    elif self.current_emotion == "shy": current_speed = 15
                    
                    if self.current_frame_idx > 0:
                        self.frame_counter += 1
                        if self.frame_counter >= current_speed:
                            self.current_frame_idx -= 1
                            self.frame_counter = 0
                    else:
                        self.current_emotion = self.target_emotion
                        self.current_frame_idx = 0
                else:
                    self.current_emotion = self.target_emotion
                    self.current_frame_idx = 0
                    
            # Transitioning FROM Procedural Math TO Images
            elif self.target_emotion not in procedural_directions and self.current_emotion in procedural_directions:
                if self.target_emotion in self.frames and len(self.frames[self.target_emotion]) > 0:
                    self.current_emotion = self.target_emotion
                    self.current_frame_idx = 0
                    self.frame_counter = 0
                else:
                    self.target_emotion = "idle"

            is_procedural = (self.current_emotion in procedural_directions and not self.is_squeezing)

            if is_procedural:
                if self.current_emotion == "idle" and self.target_emotion == "idle" and not self.is_thinking:
                    if now >= self.next_squeeze_time and "eye squeeze" in self.frames and len(self.frames["eye squeeze"]) > 0:
                        self.is_squeezing = True
                        self.current_emotion = "eye squeeze"
                        self.current_frame_idx = 0
                        self.frame_counter = 0
                        is_procedural = False 

            if is_procedural:
                # --- FIX 2: Explicitly update state to avoid cross-wiring ---
                if self.current_emotion != self.target_emotion:
                    self.current_emotion = self.target_emotion

                self.eye_x += (self.target_eye_x - self.eye_x) * 0.55
                self.eye_y += (self.target_eye_y - self.eye_y) * 0.55
                
                if abs(self.target_eye_x - self.eye_x) < 0.5: self.eye_x = self.target_eye_x
                if abs(self.target_eye_y - self.eye_y) < 0.5: self.eye_y = self.target_eye_y
                
                if not self.proc_is_blinking and now - self.last_blink_time > self.blink_interval:
                    self.proc_is_blinking = True
                    self.proc_blink_speed = -80.0 
                    
                if self.proc_is_blinking:
                    self.proc_blink_height += self.proc_blink_speed
                    if self.proc_blink_height <= 5.0:
                        self.proc_blink_height = 5.0
                        self.proc_blink_speed = 80.0 
                    elif self.proc_blink_height >= self.proc_blink_height_max:
                        self.proc_blink_height = self.proc_blink_height_max
                        self.proc_is_blinking = False
                        self.last_blink_time = now
                else:
                    self.proc_blink_height = self.proc_blink_height_max

                center_x, center_y = self.width // 2, self.height // 2
                
                eye_w = 120      
                spacing = 190    
                y_offset = -10   
                
                left_rect_x = int((center_x - (spacing / 2)) - (eye_w / 2) + self.eye_x)
                right_rect_x = int((center_x + (spacing / 2)) - (eye_w / 2) + self.eye_x)
                rect_y = int(center_y + y_offset - (self.proc_blink_height / 2) + self.eye_y)
                
                eye_color = (44, 177, 255) 
                
                pygame.draw.rect(self.internal_surface, eye_color, (left_rect_x, rect_y, eye_w, int(self.proc_blink_height)))
                pygame.draw.rect(self.internal_surface, eye_color, (right_rect_x, rect_y, eye_w, int(self.proc_blink_height)))
                
            else:
                current_speed = self.animation_speed
                if self.current_emotion == "question": current_speed = int(self.animation_speed / 0.65)
                elif self.current_emotion == "shy": current_speed = 15

                if self.is_squeezing:
                    frames_list = self.frames.get("eye squeeze", [])
                    if frames_list:
                        if self.current_frame_idx >= len(frames_list):
                            self.current_frame_idx = len(frames_list) - 1
                            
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
                        
                elif self.current_emotion in self.frames and len(self.frames[self.current_emotion]) > 0:
                    frames_list = self.frames[self.current_emotion]
                    max_frame = len(frames_list) - 1
                    
                    if self.is_thinking and self.current_emotion == "question": max_frame = min(2, max_frame)
                    
                    if self.current_frame_idx > max_frame: 
                        self.current_frame_idx = max_frame

                    self.internal_surface.blit(frames_list[self.current_frame_idx], (0, 0))

                    if self.current_frame_idx < max_frame and self.target_emotion == self.current_emotion:
                        self.frame_counter += 1
                        if self.frame_counter >= current_speed:
                            self.current_frame_idx += 1
                            self.frame_counter = 0

            if self.pet_state != "SLEEP":
                dot_color = (255, 204, 0)
                if self.pet_state == "ACTIVE": dot_color = (0, 255, 100) 
                pygame.draw.circle(self.internal_surface, dot_color, (self.width - 30, 30), 10)

            self.screen.fill((0, 0, 0))
            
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