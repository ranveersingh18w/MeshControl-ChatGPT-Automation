import asyncio
import os
from camoufox.async_api import AsyncCamoufox

async def main():
    profile_dir = os.path.expanduser("~/camoufox_chatgpt_profile_cli")
    os.makedirs(profile_dir, exist_ok=True)

    print("🦊 Launching Camoufox...")
    
    async with AsyncCamoufox(
        user_data_dir=profile_dir, 
        persistent_context=True, 
        headless=True,
        window=(1280, 720),     # Sets a nice, wide default OS window
        no_viewport=True        # Forces the webpage to stretch and become freely resizable!
    ) as context: 
        
        if len(context.pages) > 0:
            page = context.pages[0]
        else:
            page = await context.new_page()

        await page.goto("https://chatgpt.com")
        
        print("✅ Opened ChatGPT. You can now resize and maximize this window normally!")
        
        # ---------------------------------------------------------
        # THE CHAT LOOP: This lets you ask unlimited questions
        # ---------------------------------------------------------
        while True:
            # Safely ask for input without freezing Playwright
            user_input = await asyncio.to_thread(input, "\n💬 Enter your prompt (or type 'exit' to quit): ")
            
            # Check if the user wants to quit
            if user_input.strip().lower() == 'exit':
                print("👋 Exiting chat...")
                break

            prompt = user_input if user_input.strip() else "Say hello!"
            
            print("⏳ Waiting for ChatGPT to finish typing...")
            
            try:
                answer = await page.evaluate("""
                    async (message) => {
                        return new Promise((resolve, reject) => {
                            
                            // 1. Find the new ProseMirror input element
                            const editor = document.querySelector('.ProseMirror') || 
                                           document.querySelector('p[data-placeholder]') ||
                                           document.querySelector('#prompt-textarea');
                                           
                            if (!editor) return reject("❌ Could not find the ChatGPT ProseMirror editor.");

                            // Count current messages so we know when a NEW one is added
                            const initialCount = document.querySelectorAll('div[data-message-author-role="assistant"]').length;

                            // 2. Focus the field (Required for execCommand to work)
                            editor.focus();

                            // 3. Insert the text
                            // Using execCommand simulates actual typing events that React/ProseMirror will recognize
                            const success = document.execCommand('insertText', false, message);
                            
                            if (!success) {
                                return reject("❌ Failed to insert text. The browser might be blocking execCommand.");
                            }

                            // 4. Wait for the UI to register the text and enable the button
                            setTimeout(() => {
                                // Find the send button
                                const sendButton = document.querySelector('[data-testid="send-button"]');
                                
                                if (sendButton) {
                                    sendButton.click();
                                } else {
                                    // Fallback to Enter key
                                    editor.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', code: 'Enter', keyCode: 13, which: 13, bubbles: true }));
                                }

                                // Polling Logic to wait for response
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
                        });
                    }
                """, prompt) 
                
                print("\n" + "="*50)
                print("✅ CHATGPT:")
                print("="*50)
                print(answer)
                print("="*50)

            except Exception as e:
                print(f"\n❌ Script failed: {e}")

if __name__ == "__main__":
    asyncio.run(main())