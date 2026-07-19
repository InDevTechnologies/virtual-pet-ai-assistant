
import threading
from face import PetFace
from eyes import PetEyes

def start_vision(face):
    # Setting debug=True opens the MediaPipe camera window!
    eyes = PetEyes(ui_callback=face.update_emotion, debug=True)
    eyes.start_vision_loop()

if __name__ == "__main__":
    print("--- Starting Instant Vision Sandbox ---")
    
    # 1. Initialize Face (Pygame)
    face = PetFace()
    
    # 2. Boot Vision Camera in the background
    t = threading.Thread(target=start_vision, args=(face,), daemon=True)
    t.start()
    
    # 3. Run Pygame UI Loop
    try:
        face.render_loop()
    except KeyboardInterrupt:
        print("\n[System] Sandbox closed.")