# 🤖 AI Browser Automation Reference

This document contains the core automation logic used to interact with AI web interfaces.

## 🔗 Target URL
- **ChatGPT**: `https://chatgpt.com/?temporary-chat=true`

## ⌨️ JavaScript Automation Logic (Sending & Receiving)

The following script is injected into the browser context to handle message input, sending, and response polling.

```javascript
/**
 * Automates the ChatGPT interface to send a prompt and wait for the response.
 * @param {string} message - The prompt to send.
 * @returns {Promise<string>} - The assistant's response text.
 */
async (message) => {
    return new Promise((resolve, reject) => {
        // 1. Find the input element (Supports standard and ProseMirror editors)
        const editor = document.querySelector('.ProseMirror') || 
                       document.querySelector('p[data-placeholder]') ||
                       document.querySelector('#prompt-textarea');
                       
        if (!editor) return reject('Could not find ChatGPT input box.');

        // Get the current message count to detect when a new response arrives
        const initialCount = document.querySelectorAll(
            'div[data-message-author-role="assistant"]'
        ).length;

        // 2. Focus the field
        editor.focus();

        // 3. Insert the text using execCommand (simulates real user typing)
        const success = document.execCommand('insertText', false, message);
        if (!success) return reject('Failed to insert text via execCommand.');

        // 4. Wait for the UI to register the text and enable the send button
        setTimeout(() => {
            const sendBtn = document.querySelector('[data-testid="send-button"]');
            if (sendBtn) {
                sendBtn.click();
            } else {
                // Fallback to Enter key if the button isn't clickable
                editor.dispatchEvent(new KeyboardEvent('keydown', {
                    key: 'Enter', code: 'Enter',
                    keyCode: 13, which: 13, bubbles: true
                }));
            }

            // 5. Polling Logic: Check every 500ms for a new assistant message
            let ticks = 0;
            const interval = setInterval(() => {
                ticks++;
                const msgs = document.querySelectorAll(
                    'div[data-message-author-role="assistant"]'
                );
                
                if (msgs.length > initialCount) {
                    const latest = msgs[msgs.length - 1];
                    
                    // Check if the message is still "streaming" (typing)
                    const streaming = latest.classList.contains('result-streaming') ||
                                      latest.querySelector('.streaming-animation') !== null;
                    
                    const stopBtn  = document.querySelector('[data-testid="stop-button"]');
                    const md       = latest.querySelector('.markdown');
                    const text     = md ? md.innerText.trim() : latest.innerText.trim();

                    // Resolve only when streaming is done and text is present
                    if (!streaming && !stopBtn && text.length > 0 && ticks > 2) {
                        clearInterval(interval);
                        resolve(text);
                    }
                } else if (ticks > 240) {
                    // Timeout after ~2 minutes
                    clearInterval(interval);
                    reject('Timeout: ChatGPT took too long.');
                }
            }, 500);
        }, 500);
    });
}
```

---

## 🛠️ Design Philosophy
- **Human-Like Interation**: Using `execCommand` and `dispatchEvent` ensures that the React/ProseMirror state is correctly updated, avoiding detection.
- **Polling over Events**: While MutationObservers are more efficient, simple polling is more resilient to the frequent UI updates made by AI platforms.
- **Robust Selectors**: Uses multiple fallback selectors to ensure compatibility with A/B tests and platform updates.
