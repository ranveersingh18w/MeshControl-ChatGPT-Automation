"""
MeshControl Server
==================
Runs TWO things in ONE process:
  • REST API  →  http://0.0.0.0:8000/api/chat
  • Web GUI   →  http://0.0.0.0:8000/

Start with:
    python server.py
"""

import asyncio
import os
import sys
import logging
import json
import uuid
import time
from datetime import datetime
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional
from pycloudflared import try_cloudflare

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

# ── Camoufox ────────────────────────────────────────────────────────────────
try:
    from camoufox.async_api import AsyncCamoufox
    CAMOUFOX_AVAILABLE = True
except ImportError:
    CAMOUFOX_AVAILABLE = False
    logging.warning("camoufox not installed. Browser automation disabled.")

# ── Logging ─────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("meshcontrol")

# ── Global browser state ─────────────────────────────────────────────────────
_browser_context = None
MAX_TABS = 10
tab_semaphore = asyncio.Semaphore(MAX_TABS)

# active_pages maps username to {"page": Page_object, "chat_id": chat_id_string}
active_pages = {}
active_pages_lock = asyncio.Lock()

PROFILE_DIR = os.path.expanduser("~/camoufox_chatgpt_profile")
USERS_FILE = Path("users_db.json")
HISTORY_DIR = Path("history")
HISTORY_DIR.mkdir(exist_ok=True)

if not USERS_FILE.exists():
    USERS_FILE.write_text('{}')

def get_users():
    return json.loads(USERS_FILE.read_text())

def save_users(db):
    USERS_FILE.write_text(json.dumps(db))

def get_user_history_data(username):
    hf = HISTORY_DIR / f"{username}_history.json"
    if not hf.exists():
        return {"chats": {}}
    try:
        return json.loads(hf.read_text())
    except Exception:
        return {"chats": {}}

def save_user_history_data(username, data):
    hf = HISTORY_DIR / f"{username}_history.json"
    hf.write_text(json.dumps(data))

# ── Lifespan: start / stop Camoufox ─────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    global _browser_context

    if CAMOUFOX_AVAILABLE:
        os.makedirs(PROFILE_DIR, exist_ok=True)
        # ── Force clear locks on Windows to fix Ghost process issues ──
        lock_paths = [
            os.path.join(PROFILE_DIR, "parent.lock"),
            os.path.join(PROFILE_DIR, "lock")
        ]
        for lock_file in lock_paths:
            try:
                if os.path.exists(lock_file):
                    os.remove(lock_file)
            except Exception:
                pass
                
        log.info("Launching Camoufox browser...")
        try:
            _browser_context = await AsyncCamoufox(
                user_data_dir=PROFILE_DIR,
                persistent_context=True,
                headless=True, # Set to True in production!
                window=(1280, 720),
                no_viewport=True,
            ).__aenter__()

            log.info("Browser Context ready! Waiting for API requests.")
        except Exception as exc:
            log.error(f"Failed to start Camoufox: {exc}")
            _browser_context = None
    else:
        log.warning("Camoufox unavailable - API will return stub responses.")

    yield 

    # Shutdown
    if _browser_context is not None:
        log.info("Closing browser...")
        try:
            await _browser_context.__aexit__(None, None, None)
        except Exception:
            pass
    log.info("Server stopped.")


# ── App ──────────────────────────────────────────────────────────────────────
app = FastAPI(
    title="MeshControl API",
    description="ChatGPT Browser Automation via Camoufox",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve static assets (css, js, images, etc.) from this folder
STATIC_DIR = Path(__file__).parent
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


# ── Models ───────────────────────────────────────────────────────────────────
class AuthRequest(BaseModel):
    username: str
    password: str

class ChatRequest(BaseModel):
    prompt: str
    username: str
    chat_id: Optional[str] = None

class ChatResponse(BaseModel):
    response: str
    chat_id: str

class StatusResponse(BaseModel):
    status: str
    browser_ready: bool
    chatgpt_url: str


# ── JS Automation snippet ─────────────────────────────────────────────────────
CHATGPT_JS = """
async (message) => {
    return new Promise((resolve, reject) => {
        // 1. Find the new ProseMirror input element
        const editor = document.querySelector('.ProseMirror') || 
                       document.querySelector('p[data-placeholder]') ||
                       document.querySelector('#prompt-textarea');
                       
        if (!editor) return reject('Could not find ChatGPT input box.');

        const initialCount = document.querySelectorAll(
            'div[data-message-author-role="assistant"]'
        ).length;

        // 2. Focus the field
        editor.focus();

        // 3. Insert the text
        const success = document.execCommand('insertText', false, message);
        if (!success) return reject('Failed to insert text via execCommand.');

        // 4. Wait for the UI to register the text and enable the button
        setTimeout(() => {
            const sendBtn = document.querySelector('[data-testid="send-button"]');
            if (sendBtn) {
                sendBtn.click();
            } else {
                editor.dispatchEvent(new KeyboardEvent('keydown', {
                    key: 'Enter', code: 'Enter',
                    keyCode: 13, which: 13, bubbles: true
                }));
            }

            let ticks = 0;
            const interval = setInterval(() => {
                ticks++;
                const msgs = document.querySelectorAll(
                    'div[data-message-author-role="assistant"]'
                );
                if (msgs.length > initialCount) {
                    const latest = msgs[msgs.length - 1];
                    const streaming = latest.classList.contains('result-streaming') ||
                                      latest.querySelector('.streaming-animation') !== null;
                    const stopBtn  = document.querySelector('[data-testid="stop-button"]');
                    const md       = latest.querySelector('.markdown');
                    const text     = md ? md.innerText.trim() : latest.innerText.trim();

                    if (!streaming && !stopBtn && text.length > 0 && ticks > 2) {
                        clearInterval(interval);
                        resolve(text);
                    }
                } else if (ticks > 240) {
                    clearInterval(interval);
                    reject('Timeout: ChatGPT took too long.');
                }
            }, 500);
        }, 500);
    });
}
"""


# ── Routes ───────────────────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse, include_in_schema=False)
async def serve_ui():
    html_file = STATIC_DIR / "index.html"
    if not html_file.exists():
        return HTMLResponse("<h1>index.html not found</h1>", status_code=404)
    return HTMLResponse(html_file.read_text(encoding="utf-8"))


@app.get("/{filename}", include_in_schema=False)
async def serve_file(filename: str):
    target = STATIC_DIR / filename
    if target.exists() and target.suffix in (".html", ".css", ".js", ".ico", ".png", ".svg"):
        return FileResponse(str(target))
    raise HTTPException(status_code=404, detail=f"{filename} not found")

@app.post("/api/auth/signup")
async def signup(req: AuthRequest):
    users = get_users()
    if req.username in users:
        raise HTTPException(status_code=400, detail="User already exists")
    users[req.username] = {"password": req.password}
    save_users(users)
    return {"message": "Signup successful"}

@app.post("/api/auth/login")
async def login(req: AuthRequest):
    users = get_users()
    if req.username not in users or users[req.username]["password"] != req.password:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    return {"token": req.username, "username": req.username}


# ── History Routes ──
@app.get("/api/chat/history")
async def get_history_list(username: str):
    """Get the list of chat sessions."""
    if not username:
        raise HTTPException(status_code=400, detail="Username required")
    data = get_user_history_data(username)
    
    chats = []
    for cid, chat_info in data.get("chats", {}).items():
        chats.append({
            "chat_id": cid,
            "title": chat_info.get("title", "New Chat"),
            "updated_at": chat_info.get("updated_at")
        })
    # sort by updated_at descending
    chats.sort(key=lambda x: x["updated_at"], reverse=True)
    return {"chats": chats}

@app.get("/api/chat/history/{chat_id}")
async def get_chat_history(chat_id: str, username: str):
    """Get messages for a specific chat."""
    data = get_user_history_data(username)
    chat = data.get("chats", {}).get(chat_id)
    if not chat:
        raise HTTPException(status_code=404, detail="Chat not found")
    return {"chat_id": chat_id, "messages": chat.get("messages", [])}

@app.delete("/api/chat/history/{chat_id}")
async def delete_chat(chat_id: str, username: str):
    data = get_user_history_data(username)
    if chat_id in data.get("chats", {}):
        del data["chats"][chat_id]
        save_user_history_data(username, data)
        return {"message": "Deleted"}
    raise HTTPException(status_code=404, detail="Chat not found")

@app.delete("/api/chat/history")
async def clear_all_history(username: str):
    save_user_history_data(username, {"chats": {}})
    async with active_pages_lock:
        sess = active_pages.pop(username, None)
    if sess:
        try:
            await sess["page"].close()
        except: pass
        tab_semaphore.release()
    return {"message": "Cleared"}


@app.get("/api/status", response_model=StatusResponse)
async def api_status():
    return StatusResponse(
        status="online",
        browser_ready=(_browser_context is not None),
        chatgpt_url="https://chatgpt.com",
    )

@app.post("/api/chat/disconnect")
async def disconnect_chat(req: Request):
    data = await req.json()
    username = data.get("username")
    async with active_pages_lock:
        sess = active_pages.pop(username, None)
    if sess:
        try:
            await sess["page"].close()
        except:
            pass
        tab_semaphore.release()
    return {"message": "Chat disconnected"}

@app.post("/api/chat", response_model=ChatResponse)
async def api_chat(req: ChatRequest):
    if not req.prompt.strip():
        raise HTTPException(status_code=400, detail="prompt cannot be empty")
    if not req.username.strip():
        raise HTTPException(status_code=400, detail="username cannot be empty")

    chat_id = req.chat_id
    if not chat_id:
        chat_id = str(uuid.uuid4())

    if _browser_context is None:
        # Stub response
        data = get_user_history_data(req.username)
        if chat_id not in data["chats"]:
            data["chats"][chat_id] = {"title": req.prompt[:30], "messages": [], "updated_at": datetime.now().isoformat()}
        data["chats"][chat_id]["messages"].append({"role": "user", "content": req.prompt})
        ans = f"[STUB] Camoufox not running. User asked: {req.prompt}"
        data["chats"][chat_id]["messages"].append({"role": "assistant", "content": ans})
        data["chats"][chat_id]["updated_at"] = datetime.now().isoformat()
        save_user_history_data(req.username, data)
        return ChatResponse(response=ans, chat_id=chat_id)

    # Are we switching chats? 
    async with active_pages_lock:
        sess = active_pages.get(req.username)
        needs_new_page = True
        page = None
        
        if sess:
            if sess["chat_id"] == chat_id:
                # Same chat, keep going
                needs_new_page = False
                page = sess["page"]
            else:
                # Switching to a different chat! Close old page.
                try:
                    active_pages.pop(req.username)
                    asyncio.create_task(sess["page"].close())
                    tab_semaphore.release()
                except: pass

    data = get_user_history_data(req.username)
    is_new = chat_id not in data["chats"]
    if is_new:
        data["chats"][chat_id] = {"title": req.prompt[:30], "messages": [], "updated_at": datetime.now().isoformat()}
    
    # If we switch to an old chat, we should feed history context
    history_context = ""
    if needs_new_page and not is_new:
        msgs = data["chats"][chat_id]["messages"]
        if msgs:
            history_context = "Here is our past conversation context prior to my next message:\\n"
            for m in msgs:
                history_context += f"{m['role'].upper()}: {m['content']}\\n"
            history_context += "\\nNow answer my next message keeping this context in mind.\\n"

    if needs_new_page:
        try:
            await asyncio.wait_for(tab_semaphore.acquire(), timeout=5.0)
        except asyncio.TimeoutError:
            raise HTTPException(status_code=429, detail="Server busy: 10 active tabs reached. Try again later.")
            
        try:
            page = await _browser_context.new_page()
            await page.goto("https://chatgpt.com/?temporary-chat=true")
            await page.wait_for_selector('#prompt-textarea', timeout=30000)
            async with active_pages_lock:
                active_pages[req.username] = {"page": page, "chat_id": chat_id}
        except Exception as exc:
            tab_semaphore.release()
            if page:
                await page.close()
            raise HTTPException(status_code=500, detail=f"Failed to open browser tab: {exc}")

    try:
        final_prompt = req.prompt
        if history_context:
            final_prompt = history_context + "Next Message: " + req.prompt

        answer = await asyncio.wait_for(
            page.evaluate(CHATGPT_JS, final_prompt),
            timeout=180,
        )
        
        # Save to DB
        data["chats"][chat_id]["messages"].append({"role": "user", "content": req.prompt})
        data["chats"][chat_id]["messages"].append({"role": "assistant", "content": answer})
        data["chats"][chat_id]["updated_at"] = datetime.now().isoformat()
        save_user_history_data(req.username, data)
        
        return ChatResponse(response=answer, chat_id=chat_id)
        
    except asyncio.TimeoutError:
        raise HTTPException(status_code=504, detail="ChatGPT timed out (>3 min).")
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


# ── Entry ────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "8000"))

    print()
    print("=" * 58)
    print("  === MeshControl Server ===")
    print("=" * 58)
    print(f"  GUI  ->  http://{host}:{port}/")
    print(f"  API  ->  http://{host}:{port}/api/chat")
    print(f"  Docs ->  http://{host}:{port}/docs")
    print("=" * 58)
    print()

    # ── Cloudflare Tunnel Magic ────────────────────────────────────────────────
    print("🚀 Setting up Cloudflare Tunnel...")
    try:
        cf = try_cloudflare(port=port, verbose=False)
        print(f"✅ Cloudflare Tunnel is LIVE at: {cf.tunnel}")
        print("💡 Use this URL instead of DuckDNS/Ngrok to bypass browser warnings!")
    except Exception as e:
        print(f"❌ Failed to start Cloudflare Tunnel: {e}")

    uvicorn.run(
        "server:app",
        host=host,
        port=port,
        reload=False,
        log_level="info",
    )
