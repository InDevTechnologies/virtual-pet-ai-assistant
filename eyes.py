import os
import sys
import types
import base64
import collections 
import math 
import glob
import numpy as np

os.environ["PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION"] = "python"

try:
    import google.protobuf
    if not hasattr(google.protobuf, 'runtime_version'):
        dummy_module = types.ModuleType("google.protobuf.runtime_version")
        dummy_module.Domain = type("Domain", (), {"PUBLIC": 0, "GOOGLE_INTERNAL": 1})
        dummy_module.ValidateProtobufRuntimeVersion = lambda *args, **kwargs: None
        sys.modules["google.protobuf.runtime_version"] = dummy_module
        google.protobuf.runtime_version = dummy_module
except ImportError:
    pass 

import cv2
import mediapipe as mp
import threading
import time
import face_recognition

class PetEyes:
    def __init__(self, ui_callback=None, debug=False):
        print("[System] Initializing Upgraded Multi-Gesture Vision & Identity Recognition...")
        self.ui_callback = ui_callback
        self.debug = debug
        
        self.current_look_dir = "idle"
        self.current_intensity = 1.0
        
        self.current_gesture = "none" 
        self.ui_gesture_state = "none"
        self.current_identity = "None"
        
        self.running = False
        self.cap = None
        self.latest_frame = None 

        self.look_history = collections.deque(maxlen=10) 
        self.tracking_lost_frames = 0 
        
        self.gesture_history = collections.deque(maxlen=25)
        self.fist_locked = False
        self.is_person_visible = False
        
        self.known_face_encodings = []
        self.known_face_names = []
        self.face_scan_counter = 0
        self.face_scan_interval = 30 
        self._load_known_faces()

    def _load_known_faces(self):
        faces_dir = "known_faces"
        if not os.path.exists(faces_dir):
            os.makedirs(faces_dir)
            return

        for filepath in glob.glob(os.path.join(faces_dir, "*.*")):
            if filepath.lower().endswith(('.png', '.jpg', '.jpeg')):
                name = os.path.splitext(os.path.basename(filepath))[0]
                try:
                    img_bgr = cv2.imread(filepath)
                    if img_bgr is not None:
                        img_rgb = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB)
                        clean_img = np.zeros((img_rgb.shape[0], img_rgb.shape[1], 3), dtype=np.uint8)
                        clean_img[:, :, :] = img_rgb[:, :, :3]
                        
                        encodings = face_recognition.face_encodings(clean_img)
                        if encodings:
                            self.known_face_encodings.append(encodings[0])
                            self.known_face_names.append(name)
                            print(f"[Eyes/Identity] Successfully memorized face: {name}")
                except Exception:
                    pass

    def start_vision_loop(self):
        self.running = True
        vision_thread = threading.Thread(target=self._process_camera, daemon=True)
        vision_thread.start()

    def get_snapshot_base64(self):
        if self.latest_frame is None: return None
        height, width = self.latest_frame.shape[:2]
        max_dim = 512 
        if max(height, width) > max_dim:
            scale = max_dim / max(height, width)
            resized_frame = cv2.resize(self.latest_frame, (int(width * scale), int(height * scale)))
        else:
            resized_frame = self.latest_frame
        success, buffer = cv2.imencode('.jpg', resized_frame, [int(cv2.IMWRITE_JPEG_QUALITY), 70])
        if not success: return None
        return base64.b64encode(buffer).decode('utf-8')

    def save_snapshot(self):
        if self.latest_frame is None: return False
        try:
            if not os.path.exists("photos"):
                os.makedirs("photos")
            filename = f"photos/photo_{int(time.time())}.jpg"
            cv2.imwrite(filename, self.latest_frame)
            return True
        except Exception:
            return False

    def _is_folded(self, hand, tip_idx, pip_idx):
        wrist = hand.landmark[0]
        tip = hand.landmark[tip_idx]
        pip = hand.landmark[pip_idx]
        d_tip = math.hypot(tip.x - wrist.x, tip.y - wrist.y)
        d_pip = math.hypot(pip.x - wrist.x, pip.y - wrist.y)
        return d_tip <= d_pip 

    def _process_camera(self):
        self.mp_face_detection = mp.solutions.face_detection
        self.mp_hands = mp.solutions.hands
        self.mp_drawing = mp.solutions.drawing_utils 
        
        self.face_detector = self.mp_face_detection.FaceDetection(min_detection_confidence=0.6)
        self.hand_detector = self.mp_hands.Hands(min_detection_confidence=0.5, min_tracking_confidence=0.3, max_num_hands=1)
        self.cap = cv2.VideoCapture(0)
        
        gesture_emotions = {
            "thumbs_up": "happy", 
            "thumbs_down": "sad", 
            "finger_heart": "shy", 
            "too_close": "eye squeeze",
            "peace_sign": "happy",
            "rock_on": "happy"
        }

        while self.running and self.cap.isOpened():
            success, frame = self.cap.read()
            if not success: continue

            self.latest_frame = cv2.flip(frame, 1) 
            rgb_frame = cv2.cvtColor(self.latest_frame, cv2.COLOR_BGR2RGB)

            raw_gesture = "none"
            current_hand = None
            hand_results = self.hand_detector.process(rgb_frame)
            
            if hand_results.multi_hand_landmarks:
                current_hand = hand_results.multi_hand_landmarks[0]
                if self.debug: self.mp_drawing.draw_landmarks(self.latest_frame, current_hand, self.mp_hands.HAND_CONNECTIONS)

                index_folded = self._is_folded(current_hand, 8, 6)
                middle_folded = self._is_folded(current_hand, 12, 10)
                ring_folded = self._is_folded(current_hand, 16, 14)
                pinky_folded = self._is_folded(current_hand, 20, 18)
                
                all_fingers_folded = index_folded and middle_folded and ring_folded and pinky_folded
                
                thumb_tip = current_hand.landmark[4]
                thumb_ip = current_hand.landmark[3]
                thumb_mcp = current_hand.landmark[2]
                index_mcp = current_hand.landmark[5]
                index_tip = current_hand.landmark[8]
                middle_tip = current_hand.landmark[12]
                middle_mcp = current_hand.landmark[9]
                wrist = current_hand.landmark[0]
                
                palm_length = math.hypot(middle_mcp.x - wrist.x, middle_mcp.y - wrist.y)
                palm_width = math.hypot(current_hand.landmark[17].x - index_mcp.x, current_hand.landmark[17].y - index_mcp.y)
                
                thumb_to_index_mcp = math.hypot(thumb_tip.x - index_mcp.x, thumb_tip.y - index_mcp.y)
                thumb_is_separated = thumb_to_index_mcp > (palm_length * 0.6)

                is_thumb_straight_up = (thumb_tip.y < thumb_ip.y) and (thumb_ip.y < thumb_mcp.y)
                is_thumb_straight_down = (thumb_tip.y > thumb_ip.y) and (thumb_ip.y > thumb_mcp.y)

                thumb_dy = abs(thumb_tip.y - thumb_mcp.y)
                thumb_dx = abs(thumb_tip.x - thumb_mcp.x)
                is_vertically_aligned = thumb_dy > (thumb_dx * 1.2) 

                is_high_enough = thumb_tip.y < (index_mcp.y - palm_length * 0.25)
                is_low_enough = thumb_tip.y > (index_mcp.y + palm_length * 0.25)

                thumb_strictly_up = thumb_is_separated and is_thumb_straight_up and is_vertically_aligned and is_high_enough
                thumb_strictly_down = thumb_is_separated and is_thumb_straight_down and is_vertically_aligned and is_low_enough

                thumb_index_dist = math.hypot(thumb_tip.x - index_tip.x, thumb_tip.y - index_tip.y)
                heart_threshold = palm_length * 0.50

                is_facing_camera = palm_width > (palm_length * 0.45)
                hand_dy = wrist.y - middle_mcp.y 
                is_hand_vertical = hand_dy > (palm_length * 0.7)
                
                index_straight = (index_tip.y < current_hand.landmark[6].y) and (current_hand.landmark[6].y < index_mcp.y)
                middle_straight = (middle_tip.y < current_hand.landmark[10].y) and (current_hand.landmark[10].y < middle_mcp.y)
                ring_straight = (current_hand.landmark[16].y < current_hand.landmark[14].y) and (current_hand.landmark[14].y < current_hand.landmark[13].y)
                pinky_tip = current_hand.landmark[20]
                pinky_straight = (pinky_tip.y < current_hand.landmark[18].y) and (current_hand.landmark[18].y < current_hand.landmark[17].y)
                is_all_straight = index_straight and middle_straight and ring_straight and pinky_straight
                
                finger_spread_dist = math.hypot(index_tip.x - pinky_tip.x, index_tip.y - pinky_tip.y)
                is_fingers_splayed = finger_spread_dist > (palm_length * 0.7)
                
                thumb_out_dist = math.hypot(thumb_tip.x - index_mcp.x, thumb_tip.y - index_mcp.y)
                is_thumb_outward = thumb_out_dist > (palm_length * 0.75)

                fingers_up = (index_tip.y < index_mcp.y) and (middle_tip.y < middle_mcp.y)
                is_peace_sign = (not index_folded) and (not middle_folded) and ring_folded and pinky_folded and fingers_up

                is_rock_on = (not index_folded) and middle_folded and ring_folded and (not pinky_folded)

                if raw_gesture == "none":
                    if palm_length > 0.55: raw_gesture = "too_close"
                    elif all_fingers_folded and thumb_strictly_up: raw_gesture = "thumbs_up"
                    elif all_fingers_folded and thumb_strictly_down: raw_gesture = "thumbs_down"
                    elif thumb_index_dist < heart_threshold and not index_folded and (ring_folded or pinky_folded): raw_gesture = "finger_heart"
                    elif is_peace_sign: raw_gesture = "peace_sign"
                    elif is_rock_on: raw_gesture = "rock_on" 
                    elif is_facing_camera and is_hand_vertical and is_all_straight and is_fingers_splayed and is_thumb_outward: 
                        raw_gesture = "open_palm" 
                    elif all_fingers_folded: raw_gesture = "fist"

            self.gesture_history.append(raw_gesture)
            confirmed_gesture = self.current_gesture 
            
            if len(self.gesture_history) > 0:
                counts = {}
                for g in self.gesture_history: counts[g] = counts.get(g, 0) + 1
                best_g = max(counts, key=counts.get)
                if counts[best_g] >= int(self.gesture_history.maxlen * 0.85):
                    confirmed_gesture = best_g

            self.current_gesture = confirmed_gesture
            ui_gesture = confirmed_gesture if confirmed_gesture not in ["fist", "none", "open_palm", "rock_on"] else "none"

            track_x, track_y = 0.5, 0.5
            tracking_active = False
            self.fist_locked = False

            if confirmed_gesture == "fist" and current_hand:
                self.fist_locked = True
                track_x, track_y = current_hand.landmark[9].x, current_hand.landmark[9].y
                tracking_active = True
            else:
                face_results = self.face_detector.process(rgb_frame)
                if face_results.detections:
                    face = face_results.detections[0]
                    bboxC = face.location_data.relative_bounding_box
                    track_x = bboxC.xmin + (bboxC.width / 2)
                    track_y = bboxC.ymin + (bboxC.height / 2)
                    tracking_active = True
                    
                    if self.debug: self.mp_drawing.draw_detection(self.latest_frame, face)
                    
                    self.face_scan_counter += 1
                    if self.face_scan_counter >= self.face_scan_interval:
                        self.face_scan_counter = 0
                        
                        if self.current_identity == "None":
                            self.current_identity = "Stranger"
                            
                        try:
                            small_frame = cv2.resize(self.latest_frame, (0, 0), fx=0.25, fy=0.25)
                            rgb_small_frame = cv2.cvtColor(small_frame, cv2.COLOR_BGR2RGB)
                            rgb_small_frame = np.ascontiguousarray(rgb_small_frame)
                            
                            fr_boxes = face_recognition.face_locations(rgb_small_frame, model="hog")
                            if fr_boxes:
                                encodings = face_recognition.face_encodings(rgb_small_frame, fr_boxes)
                                if encodings:
                                    face_enc = encodings[0]
                                    matched_name = "Stranger"
                                    
                                    if self.known_face_encodings:
                                        distances = face_recognition.face_distance(self.known_face_encodings, face_enc)
                                        if len(distances) > 0:
                                            best_idx = np.argmin(distances)
                                            if distances[best_idx] <= 0.65: 
                                                matched_name = self.known_face_names[best_idx]
                                    self.current_identity = matched_name
                        except Exception:
                            pass

            if tracking_active:
                self.tracking_lost_frames = 0 
                self.is_person_visible = True
                v_zone, h_zone = "center", "center"
                v_intensity, h_intensity = 0.0, 0.0

                if track_y > 0.55: v_zone, v_intensity = "bottom", min(1.0, (track_y - 0.55) / 0.35)
                elif track_y < 0.40: v_zone, v_intensity = "top", min(1.0, (0.40 - track_y) / 0.35)
                if track_x < 0.40: h_zone, h_intensity = "left", min(1.0, (0.40 - track_x) / 0.35)
                elif track_x > 0.60: h_zone, h_intensity = "right", min(1.0, (track_x - 0.60) / 0.35)

                if v_zone != "center" and h_zone != "center":
                    raw_look_dir, raw_intensity = f"{v_zone}-{h_zone}", max(v_intensity, h_intensity)
                elif v_zone != "center":
                    raw_look_dir, raw_intensity = v_zone, v_intensity
                elif h_zone != "center":
                    raw_look_dir, raw_intensity = h_zone, h_intensity
                else:
                    raw_look_dir, raw_intensity = "idle", 1.0
                    
                self.look_history.append((raw_look_dir, raw_intensity))
            else:
                self.tracking_lost_frames += 1
                if self.tracking_lost_frames > 20:
                    self.look_history.append(("idle", 1.0))
                    self.is_person_visible = False 
                    self.current_identity = "None" 

            if self.look_history:
                dirs = [item[0] for item in self.look_history]
                new_look_dir = max(set(dirs), key=dirs.count)
                target_intensities = [item[1] for item in self.look_history if item[0] == new_look_dir]
                target_intensity = sum(target_intensities) / len(target_intensities) if target_intensities else 1.0
                new_intensity = (self.current_intensity * 0.75) + (target_intensity * 0.25)
            else:
                new_look_dir, new_intensity = "idle", 1.0

            if ui_gesture != "none" and self.ui_gesture_state != ui_gesture:
                self.ui_gesture_state = ui_gesture
                emotion = gesture_emotions.get(ui_gesture, "idle")
                if self.ui_callback: 
                    try: self.ui_callback(emotion, intensity=1.0)
                    except TypeError: self.ui_callback(emotion) 
            elif ui_gesture == "none":
                if self.ui_gesture_state != "none":
                    self.ui_gesture_state = "none"
                    if self.ui_callback: 
                        try: self.ui_callback(new_look_dir, intensity=new_intensity)
                        except TypeError: self.ui_callback(new_look_dir)
                    self.current_look_dir, self.current_intensity = new_look_dir, new_intensity
                elif new_look_dir != self.current_look_dir or abs(new_intensity - self.current_intensity) > 0.02:
                    if self.ui_callback: 
                        try: self.ui_callback(new_look_dir, intensity=new_intensity)
                        except TypeError: self.ui_callback(new_look_dir)
                    self.current_look_dir, self.current_intensity = new_look_dir, new_intensity

            if self.debug:
                tracking_subject = "Fist Locked!" if self.fist_locked else "Face" if tracking_active else "None"
                gesture_text = confirmed_gesture.upper() if confirmed_gesture != "none" else "NONE"
                cv2.putText(self.latest_frame, f"Tracking: {tracking_subject}", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2)
                cv2.putText(self.latest_frame, f"Gesture: {gesture_text}", (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 0), 2)
                cv2.putText(self.latest_frame, f"Identity: {self.current_identity}", (10, 90), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
                cv2.imshow("Debug View", self.latest_frame)
                if cv2.waitKey(1) & 0xFF == ord('q'): break
            else:
                time.sleep(0.03) 

        if self.cap: self.cap.release()
        if self.debug: cv2.destroyAllWindows()

    def stop(self):
        self.running = False