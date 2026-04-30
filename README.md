# 🦊 MeshControl: ChatGPT Browser Automation

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![Playwright](https://img.shields.io/badge/powered%20by-Playwright-green.svg)](https://playwright.dev/)

**MeshControl** is a powerful, stealthy automation pipeline that bridges the gap between traditional REST APIs and the dynamic ChatGPT web interface. Using [Camoufox](https://github.com/ichano/camoufox), it bypasses common bot detection to provide a seamless, automated experience.

---

## 🚀 Key Features

### 🖥️ 1. Interactive Web GUI
A sleek, modern interface for real-time interaction.
- **Live Playground**: Send prompts and watch responses stream in.
- **History Management**: Browse and manage your previous conversations.
- **Session Control**: Visually monitor the status of the underlying browser.

### 🔌 2. Robust REST API
Integrate ChatGPT automation into any application.
- **Simple Endpoints**: Standard POST requests for chat and history.
- **Auto-context**: Intelligent handling of conversation threads and history.
- **FastAPI Powered**: High performance, asynchronous, and reliable.

### 📚 3. Interactive Documentation
Explorable API documentation powered by Swagger.
- **Try it Out**: Test API endpoints directly from the browser.
- **Schema Validation**: Clearly defined request/response models.
- **Developer Friendly**: Located at `/docs` for easy access.

---

## 🛠️ How it Works

MeshControl operates by orchestrating a fleet of stealthy browser instances:

1.  **Stealth Browser (Camoufox)**: Launches a specialized Playwright-based browser that mimics human fingerprints, bypassing Cloudflare and other protections.
2.  **ProseMirror Automation**: Uses advanced JavaScript injection to interact with the modern ProseMirror editor used by ChatGPT, simulating natural typing and event handling.
3.  **Context Synchronization**: Manages multiple user sessions and chat IDs, ensuring that conversations remain coherent across requests.
4.  **Cloudflare Tunneling**: Automatically exposes your local server to the web using `pycloudflared`, allowing for secure remote access without complex port forwarding.

---

## 📦 Installation & Setup

1. **Clone the repository**:
   ```bash
   git clone https://github.com/your-repo/meshcontrol.git
   cd meshcontrol
   ```

2. **Install dependencies**:
   ```bash
   pip install fastapi uvicorn camoufox pycloudflared pydantic
   ```

3. **Initialize Camoufox**:
   ```bash
   # Camoufox will automatically download the necessary browser binaries on first run
   ```

---

## 🚦 Usage

### Start the Server
```bash
python server.py
```
- **GUI**: `http://localhost:8000/`
- **API**: `http://localhost:8000/api/chat`
- **Docs**: `http://localhost:8000/docs`

### Run the CLI Tool
```bash
python 2.py
```
A lightweight, terminal-based chat loop for quick testing.

---

## ⚙️ Configuration

Edit `server.py` to customize:
- `headless`: Set to `True` for server deployment, `False` for manual login/debugging.
- `MAX_TABS`: Control the maximum number of concurrent browser tabs.
- `PROFILE_DIR`: Change where browser sessions and cookies are stored.

---

## 🛡️ Security Note
MeshControl is intended for educational and research purposes. Always adhere to the Terms of Service of the platforms you automate.

---

<p align="center">
  Built with ❤️ by the MeshControl Team
</p>
