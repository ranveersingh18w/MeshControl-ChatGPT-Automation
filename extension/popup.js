document.addEventListener('DOMContentLoaded', () => {
    const serverUrlInput = document.getElementById('serverUrl');
    const extensionIdInput = document.getElementById('extensionId');
    const toggleBtn = document.getElementById('toggleBtn');
    const saveBtn = document.getElementById('saveBtn');
    const statusMsg = document.getElementById('statusMsg');

    let isEnabled = false;

    // Load saved settings
    chrome.storage.local.get(['serverUrl', 'extensionId', 'isEnabled'], (data) => {
        if (data.serverUrl) serverUrlInput.value = data.serverUrl;
        else serverUrlInput.value = 'http://localhost:3000';
        
        if (data.extensionId) extensionIdInput.value = data.extensionId;
        else extensionIdInput.value = 'Worker-' + Math.floor(Math.random() * 1000);
        
        isEnabled = data.isEnabled || false;
        updateToggleButton();
    });

    function updateToggleButton() {
        if (isEnabled) {
            toggleBtn.style.background = "#28a745"; // Green
            toggleBtn.innerText = "ON (Active)";
        } else {
            toggleBtn.style.background = "#dc3545"; // Red
            toggleBtn.innerText = "OFF (Paused)";
        }
    }

    toggleBtn.addEventListener('click', () => {
        isEnabled = !isEnabled;
        updateToggleButton();
        
        chrome.storage.local.set({ isEnabled }, () => {
            pingBackground();
        });
    });

    let currentServerUrl = "http://localhost:3000";
    let currentExtensionId = "Worker-Default";
    
    // Ensure UI stays synced with the background service worker immediately
    function pingBackground() {
        chrome.runtime.sendMessage({ action: "settings_updated" }, (response) => {
            if (chrome.runtime.lastError) {
                // Try again if background is asleep
                setTimeout(pingBackground, 500);
            }
        });
    }

    // Save and restart polling
    saveBtn.addEventListener('click', () => {
        const serverUrl = serverUrlInput.value.trim() || 'http://localhost:3000';
        const extensionId = extensionIdInput.value.trim() || ('Worker-' + Math.floor(Math.random() * 1000));

        // Always enable when explicitly saving & connecting
        isEnabled = true;
        updateToggleButton();

        chrome.storage.local.set({ serverUrl, extensionId, isEnabled }, () => {
            statusMsg.style.color = "green";
            statusMsg.innerText = "Settings Saved! Connecting...";
            
            // Wake up background script
            pingBackground();

            setTimeout(() => { statusMsg.innerText = ""; }, 2000);
        });
    });
});
