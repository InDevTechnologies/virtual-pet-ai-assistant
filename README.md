# Virtual Pet AI Assistant — Vision & Voice Companion Engine

![Status](https://img.shields.io/badge/Status-Beta-yellow?style=for-the-badge)
![Python](https://img.shields.io/badge/Language-Python-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Groq API](https://img.shields.io/badge/LLM-Groq%20Llama%203.3-F05032?style=for-the-badge)
![Ollama](https://img.shields.io/badge/Offline%20LLM-Ollama%20Gemma%203-000000?style=for-the-badge)
![OpenCV](https://img.shields.io/badge/Vision-OpenCV-5C3EE8?style=for-the-badge&logo=opencv&logoColor=white)

**Development Status**: 🟡 **Beta** (v0.8.5-beta)

An intelligent, multi-layered desktop AI pet companion featuring real-time computer vision, local/cloud hybrid LLM routing, voice recognition (STT), speech synthesis (TTS), dynamic facial expression rendering, and evolving episodic memory. Developed by **InDevTechnologies**.

---

## 🧠 Architecture Overview

The system uses a **3-Tier Routing Architecture** designed for high availability and low latency:

```
[ Webcam & Microphone Sensors ]
               │
               ▼
[ Intent Classifier & Router ]
     ├── 1. Online Fast Brain  ──► Groq Cloud API (Llama 3.3 70B Versatile)
     ├── 2. Offline Fallback   ──► Local Ollama Service (Gemma 3:4b)
     └── 3. Memory & Persona   ──► SQLite Episodic Memory DB & ChromaDB
               │
               ▼
[ Synchronized Animated Face & Voice TTS Output ]
```

---

## 📋 Prerequisites & Hardware Requirements

Before running the Virtual Pet Assistant, ensure your system satisfies the following hardware and software requirements:

- **Operating System**: Windows 10/11, macOS, or Linux.
- **Hardware Needed**:
  - Webcam for OpenCV facial recognition and vision tracking.
  - Microphone for Speech-to-Text (STT) input.
  - Speakers/Headphones for Text-to-Speech (TTS) voice output.
  - Recommended: GPU with 4GB+ VRAM for fast local LLM inference (or CPU with 8GB+ RAM).

---

## 🦙 Step-by-Step Setup Guide

### 1. Offline Ollama Setup (Local Fallback LLM)

The Virtual Pet relies on **Ollama** for seamless offline fallback when an internet connection or cloud API key is unavailable.

1. **Download & Install Ollama**:
   - Download the installer for your OS from [ollama.com](https://ollama.com).
   - Follow the installation wizard and start the Ollama application.

2. **Pull the Required Model (`gemma3:4b`)**:
   Open Terminal / PowerShell and run:
   ```bash
   ollama pull gemma3:4b
   ```
   *(Alternative lightweight models like `llama3.2:1b` or `phi3:mini` can also be used by editing `model_name` in `brain.py`).*

3. **Verify Local Ollama Service**:
   Ensure Ollama is running in the background. Test it by opening your browser or using `curl`:
   ```bash
   curl http://localhost:11434/api/tags
   ```

---

### 2. Groq Cloud API Setup (Online High-Speed Brain)

For ultra-fast online responses using **Llama 3.3 70B Versatile**:

1. Sign up for a free API key at [console.groq.com](https://console.groq.com).
2. Copy `.env.example` to `.env` or create `keys.txt` in the root folder:
   ```env
   # .env
   GROQ_API_KEY=gsk_your_actual_groq_api_key_here
   ```
   *or paste your key inside `keys.txt`:*
   ```
   gsk_your_actual_groq_api_key_here
   ```

---

### 3. Python Environment & Dependency Installation

1. **Clone the Repository**:
   ```bash
   git clone https://github.com/InDevTechnologies/virtual-pet-ai-assistant.git
   cd virtual-pet-ai-assistant
   ```

2. **Create a Virtual Environment**:
   ```bash
   python -m venv .venv
   # Windows:
   .venv\Scripts\activate
   # macOS/Linux:
   source .venv/bin/activate
   ```

3. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

   > **Note for PyAudio Installation**:
   > - **Windows**: PyAudio will install automatically via `pip`.
   > - **macOS**: Run `brew install portaudio` before `pip install pyaudio`.
   > - **Linux (Ubuntu/Debian)**: Run `sudo apt-get install python3-pyaudio portaudio19-dev`.

---

## 🚀 Running the Virtual Pet Assistant

1. Make sure your webcam and microphone are connected.
2. Start the desktop assistant:
   ```bash
   python main.py
   ```
3. The animated pet face window will launch. Speak to your pet or interact via camera gestures!

---

## 🛠️ Troubleshooting

- **"LocalBrain Error: Ollama failed"**: Make sure the Ollama desktop app is running and you have run `ollama pull gemma3:4b`.
- **"No module named 'pyaudio'"**: Re-install PyAudio using pre-compiled wheels or system package manager.
- **Audio synthesis not playing**: Ensure pyttsx3 or pygame voice output is enabled in `voice.py`.

---

## 📜 License

Created by **Arka Pal** ([InDevTechnologies](https://indev.vercel.app)). Open-sourced under the MIT License.
