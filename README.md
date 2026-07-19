# Virtual Pet AI Assistant — Vision & Voice Companion Engine

![Python](https://img.shields.io/badge/Language-Python-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Groq API](https://img.shields.io/badge/LLM-Groq%20Llama%203.3-F05032?style=for-the-badge)
![OpenCV](https://img.shields.io/badge/Vision-OpenCV-5C3EE8?style=for-the-badge&logo=opencv&logoColor=white)
![SQLite](https://img.shields.io/badge/Memory-SQLite-003B57?style=for-the-badge&logo=sqlite&logoColor=white)

An intelligent, multi-layered desktop AI pet companion featuring real-time computer vision, voice recognition (STT), speech synthesis (TTS), dynamic facial expression rendering, and evolving episodic memory. Developed by **InDevTechnologies**.

---

## 🧠 Architecture Highlights

- **3-Tier Routing Architecture**:
  - **Layer 1 (Fast Intent)**: Handles local instant commands and state transitions.
  - **Layer 2 (Cloud Brain)**: Powered by Groq LLM (Llama 3.3 70B) for deep reasoning and conversational dynamics.
  - **Layer 3 (Memory Sync)**: Updates episodic SQLite memory database and evolves pet personality over time.
- **Synchronized UI Animations**: Dynamic face state engine reflecting pet emotions (happy, sleep, confused, shy, curious).
- **Computer Vision Feed**: Analyzes webcam input for human presence and user emotion cues.

---

## 🔧 Installation & Usage

1. Clone the repository:
   ```bash
   git clone https://github.com/InDevTechnologies/virtual-pet-ai-assistant.git
   cd virtual-pet-ai-assistant
   ```

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

3. Set up your Groq API key:
   - Copy `.env.example` to `.env` or paste your key into `keys.txt`:
     ```
     YOUR_GROQ_API_KEY_HERE
     ```

4. Launch the virtual pet:
   ```bash
   python main.py
   ```

---

## 📜 License

Created by **Arka Pal** ([InDevTechnologies](https://indev.vercel.app)). Licensed under the MIT License.
