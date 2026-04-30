/* =====================================================
   MeshControl — Main Application Flow
   ===================================================== */

const DOM = {
  sidebar: document.getElementById('sidebar'),
  overlay: document.getElementById('sidebarOverlay'),
  toggleBtn: document.getElementById('sidebarToggle'),
  mobileBtn: document.getElementById('mobileMenuBtn'),
  
  statusDot: document.getElementById('statusDot'),
  statusText: document.getElementById('statusText'),
  browserDot: document.getElementById('browserDot'),
  browserText: document.getElementById('browserText'),

  chatArea: document.getElementById('chatArea'),
  chatMessages: document.getElementById('chatMessages'),
  welcomeCard: document.getElementById('welcomeCard'),
  promptInput: document.getElementById('promptInput'),
  sendBtn: document.getElementById('sendBtn'),
  charCount: document.getElementById('charCount'),
  clearBtn: document.getElementById('clearBtn'),
  inputWrapper: document.getElementById('inputWrapper'),
  
  authOverlay: document.getElementById('authOverlay'),
  authForm: document.getElementById('authForm'),
  authUsername: document.getElementById('authUsername'),
  authPassword: document.getElementById('authPassword'),
  authError: document.getElementById('authError'),
  authSubmitBtn: document.getElementById('authSubmitBtn'),
  tabLogin: document.getElementById('tabLogin'),
  tabSignup: document.getElementById('tabSignup'),
  
  historyList: document.getElementById('historyList'),
  displayUsername: document.getElementById('displayUsername')
};

let authMode = 'login';
let currentUsername = localStorage.getItem('mesh_username');
let currentChatId = null;

// ── Init ──
function initApp() {
  if (currentUsername) {
    if (DOM.authOverlay) DOM.authOverlay.classList.remove('active');
    if (DOM.displayUsername) DOM.displayUsername.textContent = currentUsername;
    loadHistory();
  } else {
    if (DOM.authOverlay) DOM.authOverlay.classList.add('active');
  }
}

// ── Auth Logic ──
function switchAuthTab(mode) {
  authMode = mode;
  DOM.authError.textContent = '';
  if (mode === 'login') {
    DOM.tabLogin.classList.add('active');
    DOM.tabSignup.classList.remove('active');
    DOM.authSubmitBtn.textContent = 'Log In';
  } else {
    DOM.tabLogin.classList.remove('active');
    DOM.tabSignup.classList.add('active');
    DOM.authSubmitBtn.textContent = 'Sign Up';
  }
}

async function handleAuth(e) {
  e.preventDefault();
  const user = DOM.authUsername.value.trim();
  const pass = DOM.authPassword.value.trim();
  
  try {
    const url = authMode === 'login' ? '/api/auth/login' : '/api/auth/signup';
    const res = await fetch(url, {
      method: 'POST',
      headers: { 
        'Content-Type': 'application/json',
        'ngrok-skip-browser-warning': 'true'
      },
      body: JSON.stringify({ username: user, password: pass })
    });
    const data = await res.json();
    
    if (!res.ok) throw new Error(data.detail || 'Auth failed');
    
    if (authMode === 'login') {
      currentUsername = data.username;
      localStorage.setItem('mesh_username', currentUsername);
      DOM.authOverlay.classList.remove('active');
      DOM.displayUsername.textContent = currentUsername;
      DOM.authUsername.value = '';
      DOM.authPassword.value = '';
      startNewChat();
      loadHistory();
    } else {
      switchAuthTab('login');
      DOM.authError.style.color = 'var(--green)';
      DOM.authError.textContent = 'Signup successful! Please log in.';
      setTimeout(()=> { DOM.authError.style.color = 'var(--red)'; DOM.authError.textContent = ''; }, 3000);
    }
  } catch(err) {
    DOM.authError.textContent = err.message;
  }
}

function logout() {
  if(confirm("Log out?")) {
    currentUsername = null;
    currentChatId = null;
    localStorage.removeItem('mesh_username');
    DOM.chatMessages.innerHTML = '';
    DOM.historyList.innerHTML = '';
    if(DOM.welcomeCard) DOM.chatMessages.appendChild(DOM.welcomeCard);
    DOM.welcomeCard.style.display = 'block';
    DOM.authOverlay.classList.add('active');
  }
}

// ── History Logic ──
async function loadHistory() {
  if (!currentUsername) return;
  try {
    const res = await fetch(`/api/chat/history?username=${currentUsername}`, {
      headers: { 'ngrok-skip-browser-warning': 'true' }
    });
    const data = await res.json();
    renderHistoryList(data.chats || []);
  } catch(err) {
    console.error("Failed to load history", err);
  }
}

function renderHistoryList(historyData) {
  if (!DOM.historyList) return;
  DOM.historyList.innerHTML = '';
  
  if (historyData.length > 0) {
    const clearBtn = document.createElement('button');
    clearBtn.className = 'btn btn-ghost clear-all-btn';
    clearBtn.textContent = 'Clear All Chats';
    clearBtn.style.marginBottom = '10px';
    clearBtn.style.borderColor = 'rgba(239, 68, 68, 0.4)';
    clearBtn.style.color = 'var(--red)';
    clearBtn.onclick = clearAllHistory;
    DOM.historyList.appendChild(clearBtn);
  }

  historyData.forEach(item => {
    const div = document.createElement('div');
    div.className = 'history-item';
    if (item.chat_id === currentChatId) div.classList.add('active');
    
    const titleSpan = document.createElement('span');
    titleSpan.className = 'history-title';
    titleSpan.textContent = item.title;
    
    const delBtn = document.createElement('span');
    delBtn.className = 'history-del';
    delBtn.innerHTML = '&times;';
    delBtn.onclick = (e) => { e.stopPropagation(); deleteChat(item.chat_id); };

    div.appendChild(titleSpan);
    div.appendChild(delBtn);
    div.onclick = () => loadPastChat(item.chat_id);
    DOM.historyList.appendChild(div);
  });
}

async function deleteChat(chatId) {
  if(!confirm("Delete this chat?")) return;
  try {
    await fetch(`/api/chat/history/${chatId}?username=${currentUsername}`, { 
      method: 'DELETE',
      headers: { 'ngrok-skip-browser-warning': 'true' }
    });
    if(chatId === currentChatId) startNewChat();
    loadHistory();
  } catch(err) {}
}

async function clearAllHistory() {
  if(!confirm("Are you sure you want to delete ALL chats?")) return;
  try {
    await fetch(`/api/chat/history?username=${currentUsername}`, { 
      method: 'DELETE',
      headers: { 'ngrok-skip-browser-warning': 'true' }
    });
    startNewChat();
    loadHistory();
  } catch(err) {}
}

async function startNewChat() {
  currentChatId = null;
  if (currentUsername) {
    try {
      await fetch('/api/chat/disconnect', {
        method: 'POST',
        headers: { 
          'Content-Type': 'application/json',
          'ngrok-skip-browser-warning': 'true'
        },
        body: JSON.stringify({ username: currentUsername })
      });
    } catch(err) {}
  }
  DOM.chatMessages.innerHTML = '';
  if (DOM.welcomeCard) {
    DOM.chatMessages.appendChild(DOM.welcomeCard);
    DOM.welcomeCard.style.display = 'block';
  }
  loadHistory(); 
}

async function loadPastChat(chatId) {
  currentChatId = chatId;
  try {
    const res = await fetch(`/api/chat/history/${chatId}?username=${currentUsername}`, {
      headers: { 'ngrok-skip-browser-warning': 'true' }
    });
    const data = await res.json();
    
    DOM.chatMessages.innerHTML = '';
    if(DOM.welcomeCard) DOM.welcomeCard.style.display = 'none';
    
    data.messages.forEach(m => {
       DOM.chatMessages.appendChild(createMessage(m.content, m.role === 'user'));
    });
    scrollToBottom();
    loadHistory(); 
  } catch(err) {
    console.error(err);
  }
}

// ── Sidebar Logic ──
function toggleSidebar() {
  DOM.sidebar.classList.toggle('open');
  DOM.overlay.classList.toggle('active');
}

if (DOM.toggleBtn) DOM.toggleBtn.addEventListener('click', toggleSidebar);
if (DOM.mobileBtn) DOM.mobileBtn.addEventListener('click', toggleSidebar);
if (DOM.overlay) DOM.overlay.addEventListener('click', toggleSidebar);

// ── Status Polling ──
async function checkStatus() {
  try {
    const res = await fetch('/api/status', {
      headers: { 'ngrok-skip-browser-warning': 'true' }
    });
    const data = await res.json();
    
    if (DOM.statusDot) {
      DOM.statusDot.className = 'status-dot online';
      DOM.statusText.textContent = 'Online';
    }
    if (DOM.browserDot) {
      if (data.browser_ready) {
        DOM.browserDot.className = 'status-dot online';
        DOM.browserText.textContent = 'Browser Ready';
      } else {
        DOM.browserDot.className = 'status-dot checking';
        DOM.browserText.textContent = 'Browser Starting…';
      }
    }
  } catch (err) {
    if (DOM.statusDot) {
      DOM.statusDot.className = 'status-dot offline';
      DOM.statusText.textContent = 'Offline';
    }
    if (DOM.browserDot) {
      DOM.browserDot.className = 'status-dot offline';
      DOM.browserText.textContent = 'Unknown';
    }
  }
}

checkStatus();
setInterval(checkStatus, 5000);

// ── Input & Resizing ──
function autoResize() {
  if (!DOM.promptInput) return;
  DOM.promptInput.style.height = 'auto';
  DOM.promptInput.style.height = Math.min(DOM.promptInput.scrollHeight, 150) + 'px';
  DOM.charCount.textContent = `${DOM.promptInput.value.length} / 4000`;
}

function onInputChange() {
  autoResize();
  if (DOM.promptInput.value.trim().length > 0) {
    DOM.sendBtn.style.opacity = '1';
    DOM.inputWrapper.style.borderColor = 'var(--border-accent)';
  } else {
    DOM.sendBtn.style.opacity = '0.5';
    DOM.inputWrapper.style.borderColor = 'var(--border)';
  }
}

function handleKey(e) {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault();
    sendMessage();
  }
}

// ── Chat Logic ──
function scrollToBottom() {
  if (DOM.chatArea) {
    DOM.chatArea.scrollTo({
      top: DOM.chatArea.scrollHeight,
      behavior: 'smooth'
    });
  }
}

function createMessage(text, isUser, isError = false) {
  const row = document.createElement('div');
  row.className = `message-row ${isUser ? 'user-row' : ''}`;
  
  let formattedText = text
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
    
  if (!isUser) {
    formattedText = formattedText.replace(/```([\s\S]*?)```/g, '<pre>$1</pre>');
  }

  const avatar = isUser 
    ? `<div class="avatar avatar-user">You</div>`
    : `<div class="avatar avatar-ai"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/></svg></div>`;
    
  let bubbleClass = isUser ? 'bubble-user' : 'bubble-ai';
  if (isError) bubbleClass += ' bubble-error';

  row.innerHTML = `
    ${avatar}
    <div class="bubble ${bubbleClass}">
      ${isUser ? `<p style="white-space:pre-wrap">${formattedText}</p>` : formattedText.replace(/\n/g, '<br>')}
    </div>
  `;
  return row;
}

function showTyping() {
  const row = document.createElement('div');
  row.className = 'message-row';
  row.id = 'typingIndicator';
  
  row.innerHTML = `
    <div class="avatar avatar-ai">
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/></svg>
    </div>
    <div class="bubble bubble-ai typing-bubble">
      <span class="typing-dot"></span>
      <span class="typing-dot"></span>
      <span class="typing-dot"></span>
    </div>
  `;
  
  DOM.chatMessages.appendChild(row);
  scrollToBottom();
}

function removeTyping() {
  const ind = document.getElementById('typingIndicator');
  if (ind) ind.remove();
}

async function sendMessage() {
  if (!DOM.promptInput || !DOM.chatMessages) return;
  if (!currentUsername) {
    DOM.authOverlay.classList.add('active');
    return;
  }
  
  const text = DOM.promptInput.value.trim();
  if (!text) return;
  
  if (DOM.welcomeCard) DOM.welcomeCard.style.display = 'none';
  DOM.chatMessages.appendChild(createMessage(text, true));
  
  DOM.promptInput.value = '';
  DOM.promptInput.disabled = true;
  DOM.sendBtn.disabled = true;
  DOM.promptInput.style.height = 'auto';
  onInputChange();
  
  showTyping();
  
  try {
    const payload = { prompt: text, username: currentUsername };
    if (currentChatId) payload.chat_id = currentChatId;

    const res = await fetch('/api/chat', {
      method: 'POST',
      headers: { 
        'Content-Type': 'application/json',
        'ngrok-skip-browser-warning': 'true'
      },
      body: JSON.stringify(payload)
    });
    
    const data = await res.json();
    removeTyping();
    
    if (!res.ok) {
      DOM.chatMessages.appendChild(createMessage(data.detail || JSON.stringify(data), false, true));
    } else {
      currentChatId = data.chat_id;
      DOM.chatMessages.appendChild(createMessage(data.response, false));
      // Refresh history silently
      loadHistory();
    }
  } catch (err) {
    removeTyping();
    DOM.chatMessages.appendChild(createMessage('Network Error: Could not connect to API server.', false, true));
  } finally {
    DOM.promptInput.disabled = false;
    DOM.sendBtn.disabled = false;
    DOM.promptInput.focus();
    scrollToBottom();
  }
}

function quickPrompt(text) {
  if (!DOM.promptInput) return;
  DOM.promptInput.value = text;
  onInputChange();
  DOM.promptInput.focus();
}

if (DOM.clearBtn) {
  DOM.clearBtn.addEventListener('click', () => {
    if (confirm('Create a new Chat session?')) {
      startNewChat();
    }
  });
}

function copyCode(btn) {
  const pre = btn.closest('.code-block').querySelector('pre');
  navigator.clipboard.writeText(pre.innerText).then(() => {
    const origHtml = btn.innerHTML;
    btn.innerHTML = `<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="20 6 9 17 4 12"/></svg> Copied`;
    btn.classList.add('copied');
    setTimeout(() => {
      btn.innerHTML = origHtml;
      btn.classList.remove('copied');
    }, 2000);
  });
}

window.addEventListener('beforeunload', () => {
  if (currentUsername) {
    navigator.sendBeacon('/api/chat/disconnect', JSON.stringify({ username: currentUsername }));
  }
});

initApp();
