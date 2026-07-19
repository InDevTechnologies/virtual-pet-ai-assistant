import threading
import pyaudio
import cv2
from face_e import PetFace
from router import Router

def start_ai_system(face):
    app = Router(
        ui_callback=face.update_emotion, 
        state_callback=face.set_state
    )
    app.run()

def main():
    print("[System] Booting Full AI Pet Architecture...")
    face = PetFace(fullscreen=False)
    
    ai_thread = threading.Thread(target=start_ai_system, args=(face,), daemon=True)
    ai_thread.start()
    
    try:
        face.render_loop()
    except KeyboardInterrupt:
        print("\n[System] Shutting down AI Pet.")

if __name__ == "__main__":
    main()