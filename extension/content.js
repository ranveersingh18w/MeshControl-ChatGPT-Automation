// Listen for the prompt coming from background.js
chrome.runtime.onMessage.addListener((request, sender, sendResponse) => {
    if (request.action === "ask_chatgpt") {
        console.log("Received prompt:", request.message);
        askChatGPT(request.message, sendResponse);
        return true; // async response
    }
});

function askChatGPT(message, callback) {
    // 1. Find the new ProseMirror input element
    const box = document.querySelector('.ProseMirror') || 
                document.querySelector('p[data-placeholder]') ||
                document.querySelector('#prompt-textarea');
                
    if (!box) {
        console.error("Input box not found");
        return;
    }

    // Get current count of assistant messages (turn="assistant")
    const attempts = document.querySelectorAll('div[data-message-author-role="assistant"]').length;

    // 2. Type and Send
    box.focus();
    const success = document.execCommand('insertText', false, message);
    if (!success) {
        console.error("Failed to insert text");
        return;
    }
    box.dispatchEvent(new Event('input', { bubbles: true }));

    setTimeout(() => {
        const sendBtn = document.querySelector('button[data-testid="send-button"]') || 
                       document.querySelector('button#composer-submit-button');
        if (sendBtn) {
            sendBtn.click();
            waitForCompletion(attempts, callback);
        } else {
            box.dispatchEvent(new KeyboardEvent('keydown', {
                key: 'Enter', code: 'Enter',
                keyCode: 13, which: 13, bubbles: true
            }));
            waitForCompletion(attempts, callback);
        }
    }, 500);
}

function waitForCompletion(initialCount, callback) {
    const maxWaitTime = 60000;
    const startTime = Date.now();

    const checkInterval = setInterval(() => {
        if(Date.now() - startTime > maxWaitTime) {
            clearInterval(checkInterval);
            callback({ error: "Timeout" });
            return;
        }

        const messages = document.querySelectorAll('div[data-message-author-role="assistant"]');
        
        if (messages.length > initialCount) {
            const latestMessage = messages[messages.length - 1];
            
            // Look for indicators that generation is done:
            // 1. "Copy" button usually appears in the Action Bar at the bottom of the message when done.
            // 2. The "Stop generating" button disappears from the main input area.
            
            // Selector for the copy button (often aria-label="Copy")
            const copyButton = latestMessage.querySelector('button[aria-label="Copy"]');
            
            // If the copy button exists, the message is likely complete.
            if (copyButton) {
                clearInterval(checkInterval);
                
                // Extract HTML content
                const contentDiv = latestMessage.querySelector('.markdown') || latestMessage;
                callback({ success: true, answer: contentDiv.innerHTML });
            }
        }
    }, 500); 
}
