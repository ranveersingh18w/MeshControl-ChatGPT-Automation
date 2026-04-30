import asyncio
import os
from camoufox.async_api import AsyncCamoufox
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
import uvicorn

# Global variable to store the page
chat_page = None
camoufox_instance = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    global chat_page, camoufox_instance
    profile_dir = os.path.expanduser("~/camoufox_chatgpt_profile")
    os.makedirs(profile_dir, exist_ok=True)

    print("🦊 Launching Camoufox...")
    camoufox_instance = AsyncCamoufox(
        user_data_dir=profile_dir, 
        persistent_context=True, 
        headless=True,
        window=(1280, 720),
        no_viewport=True
    )
    context = await camoufox_instance.__aenter__()
    
    if len(context.pages) > 0:
        chat_page = context.pages[0]
    else:
        chat_page = await context.new_page()

    await chat_page.goto("https://chatgpt.com")
    print("✅ Opened ChatGPT. API and Web UI are ready!")
    
    yield
    
    # Cleanup
    await camoufox_instance.__aexit__(None, None, None)

app = FastAPI(lifespan=lifespan)

class ChatRequest(BaseModel):
    prompt: str

@app.post("/api/chat")
async def chat_endpoint(req: ChatRequest):
    if not chat_page:
        return {"error": "Browser is not ready yet."}
    
    print(f"💬 Received prompt: {req.prompt}")
    try:
        answer = await chat_page.evaluate("""
            async (message) => {
                return new Promise((resolve, reject) => {
                    
                    const editor = document.querySelector('#prompt-textarea');
                    if (!editor) return reject("❌ Could not find the input box.");

                    const initialCount = document.querySelectorAll('div[data-message-author-role="assistant"]').length;

                    editor.focus();
                    editor.click();
                    editor.dispatchEvent(new MouseEvent('mousedown', { bubbles: true }));
                    editor.dispatchEvent(new MouseEvent('mouseup', { bubbles: true }));

                    setTimeout(() => {
                        editor.focus();
                        document.execCommand('selectAll', false, null);
                        document.execCommand('delete', false, null);
                        document.execCommand('insertText', false, message);
                        editor.dispatchEvent(new Event('input', { bubbles: true }));

                        setTimeout(() => {
                            const sendBtn = document.querySelector('[data-testid="send-button"]');

                            if (sendBtn && !sendBtn.disabled) {
                                sendBtn.click();
                            } else {
                                editor.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', code: 'Enter', keyCode: 13, which: 13, bubbles: true }));
                            }

                            let checkCount = 0;
                            const checkInterval = setInterval(() => {
                                checkCount++;
                                const assistantMessages = document.querySelectorAll('div[data-message-author-role="assistant"]');

                                if (assistantMessages.length > initialCount) {
                                    const latestMsg = assistantMessages[assistantMessages.length - 1];

                                    const isStreaming = latestMsg.classList.contains('result-streaming') || 
                                                        latestMsg.querySelector('.streaming-animation') !== null;
                                    
                                    const stopBtn = document.querySelector('[data-testid="stop-button"]');
                                    
                                    const markdown = latestMsg.querySelector('.markdown');
                                    const textContent = markdown ? markdown.innerText.trim() : latestMsg.innerText.trim();

                                    if (!isStreaming && !stopBtn && textContent.length > 0 && checkCount > 2) {
                                        clearInterval(checkInterval);
                                        resolve(textContent);
                                    }
                                } else if (checkCount > 240) { 
                                    clearInterval(checkInterval);
                                    reject("Timeout: ChatGPT took too long or got stuck.");
                                }
                            }, 500); 
                        }, 500); 
                    }, 300); 
                });
            }
        """, req.prompt) 
        
        return {"response": answer}
    except Exception as e:
        return {"error": str(e)}

@app.get("/", response_class=HTMLResponse)
async def serve_ui():
    return """
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>ChatGPT Auto-API UI</title>
        <style>
            body { font-family: Arial, sans-serif; max-width: 800px; margin: 0 auto; padding: 20px; background-color: #f4f4f9; color: #333; }
            #chat-box { height: 60vh; overflow-y: auto; background: white; padding: 20px; border-radius: 8px; box-shadow: 0 4px 6px rgba(0,0,0,0.1); margin-bottom: 20px; }
            .message { margin-bottom: 15px; padding: 10px; border-radius: 5px; }
            .user-msg { background-color: #007bff; color: white; text-align: right; margin-left: auto; width: fit-content; max-width: 80%; }
            .bot-msg { background-color: #e9ecef; color: black; margin-right: auto; width: fit-content; max-width: 80%; white-space: pre-wrap; }
            .input-area { display: flex; gap: 10px; }
            input[type="text"] { flex: 1; padding: 10px; border: 1px solid #ccc; border-radius: 4px; font-size: 16px; }
            button { padding: 10px 20px; background-color: #28a745; color: white; border: none; border-radius: 4px; cursor: pointer; font-size: 16px; }
            button:disabled { background-color: #6c757d; cursor: not-allowed; }
        </style>
    </head>
    <body>
        <h2>ChatGPT Automated Web UI</h2>
        <div id="chat-box"></div>
        <div class="input-area">
            <input type="text" id="prompt-input" placeholder="Type your message here..." onkeypress="handleKeyPress(event)">
            <button id="send-btn" onclick="sendMessage()">Send</button>
        </div>

        <script>
            const chatBox = document.getElementById("chat-box");
            const promptInput = document.getElementById("prompt-input");
            const sendBtn = document.getElementById("send-btn");

            function addMessage(text, isUser) {
                const msgDiv = document.createElement("div");
                msgDiv.className = "message " + (isUser ? "user-msg" : "bot-msg");
                msgDiv.textContent = text;
                chatBox.appendChild(msgDiv);
                chatBox.scrollTop = chatBox.scrollHeight;
            }

            async function sendMessage() {
                const text = promptInput.value.trim();
                if (!text) return;

                addMessage(text, true);
                promptInput.value = "";
                promptInput.disabled = true;
                sendBtn.disabled = true;
                
                try {
                    const response = await fetch("/api/chat", {
                        method: "POST",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify({ prompt: text })
                    });
                    const data = await response.json();
                    
                    if (data.error) {
                        addMessage("❌ Error: " + data.error, false);
                    } else {
                        addMessage(data.response, false);
                    }
                } catch (err) {
                    addMessage("❌ Network Error: " + err.message, false);
                } finally {
                    promptInput.disabled = false;
                    sendBtn.disabled = false;
                    promptInput.focus();
                }
            }

            function handleKeyPress(e) {
                if (e.key === 'Enter') {
                    sendMessage();
                }
            }
        </script>
    </body>
    </html>
    """

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)