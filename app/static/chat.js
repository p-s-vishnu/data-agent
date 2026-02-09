// Global state
let conversationId = null;
let isStreaming = false;
let messageIdCounter = 0;

// Initialize conversation ID
function initializeConversation() {
    conversationId = localStorage.getItem('conversationId');
    if (!conversationId) {
        conversationId = 'conv_' + Date.now() + '_' + Math.random().toString(36).substr(2, 9);
        localStorage.setItem('conversationId', conversationId);
    }
}

// Create user message bubble
function createUserMessage(content) {
    const messageDiv = document.createElement('div');
    messageDiv.className = 'message mb-6 flex justify-start';
    messageDiv.innerHTML = `
        <div class="max-w-[80%] px-5 py-3 rounded-2xl rounded-tl-sm" style="background: var(--bg-user); color: var(--text-primary);">
            ${escapeHtml(content)}
        </div>
    `;
    return messageDiv;
}

// Create AI message bubble (initially empty for streaming)
function createAIMessage() {
    const messageId = 'msg_' + (messageIdCounter++);
    const messageDiv = document.createElement('div');
    messageDiv.className = 'message mb-6 flex justify-end';
    messageDiv.innerHTML = `
        <div class="max-w-[80%]">
            <div id="${messageId}" class="px-5 py-3 rounded-2xl rounded-tr-sm whitespace-pre-wrap" style="background: var(--bg-ai); color: var(--text-primary);"></div>
            <div id="${messageId}_sql" class="mt-3"></div>
        </div>
    `;
    return { element: messageDiv, id: messageId };
}

// Create thinking indicator
function createThinkingIndicator() {
    const thinkingDiv = document.createElement('div');
    thinkingDiv.id = 'thinkingIndicator';
    thinkingDiv.className = 'message mb-6 flex justify-end';
    thinkingDiv.innerHTML = `
        <div class="px-5 py-3 rounded-2xl rounded-tr-sm flex gap-1" style="background: var(--bg-ai);">
            <div class="w-2 h-2 rounded-full thinking-dot" style="background: var(--text-secondary);"></div>
            <div class="w-2 h-2 rounded-full thinking-dot" style="background: var(--text-secondary);"></div>
            <div class="w-2 h-2 rounded-full thinking-dot" style="background: var(--text-secondary);"></div>
        </div>
    `;
    return thinkingDiv;
}

// Append token to AI message
function appendToken(messageId, token) {
    const messageEl = document.getElementById(messageId);
    if (messageEl) {
        messageEl.textContent += token;
        scrollToBottom();
    }
}

// Finalize message: parse markdown, extract SQL, apply syntax highlighting
function finalizeMessage(messageId, fullContent) {
    const messageEl = document.getElementById(messageId);
    const sqlContainer = document.getElementById(messageId + '_sql');

    if (!messageEl) return;

    // Extract SQL blocks
    const sqlRegex = /```sql\n([\s\S]*?)\n```/g;
    const sqlBlocks = [];
    let match;

    while ((match = sqlRegex.exec(fullContent)) !== null) {
        sqlBlocks.push(match[1]);
    }

    // Remove SQL blocks from main content
    const textContent = fullContent.replace(sqlRegex, '').trim();

    // Update main message content
    messageEl.textContent = textContent;

    // Render SQL blocks
    if (sqlBlocks.length > 0 && sqlContainer) {
        sqlBlocks.forEach((sql, index) => {
            const sqlCard = document.createElement('div');
            sqlCard.className = 'sql-block mt-2 overflow-hidden';
            sqlCard.style.background = 'var(--bg-secondary)';
            sqlCard.style.border = '1px solid var(--border-color)';

            sqlCard.innerHTML = `
                <div class="flex items-center justify-between px-4 py-2" style="border-bottom: 1px solid var(--border-color);">
                    <span class="text-xs font-medium" style="color: var(--text-secondary);">SQL Query</span>
                    <button onclick="copySQL(this, ${index})" class="text-xs px-3 py-1 rounded-lg transition-colors" style="background: var(--bg-primary); color: var(--accent-color);" data-sql="${escapeHtml(sql)}">
                        Copy
                    </button>
                </div>
                <pre class="m-0"><code class="language-sql">${escapeHtml(sql)}</code></pre>
            `;

            sqlContainer.appendChild(sqlCard);
        });

        // Apply syntax highlighting
        sqlContainer.querySelectorAll('pre code').forEach((block) => {
            hljs.highlightElement(block);
        });
    }
}

// Copy SQL to clipboard
function copySQL(button, index) {
    const sql = button.getAttribute('data-sql');
    navigator.clipboard.writeText(sql).then(() => {
        const originalText = button.textContent;
        button.textContent = 'Copied!';
        setTimeout(() => {
            button.textContent = originalText;
        }, 2000);
    });
}

// Send message and handle streaming response
async function sendMessage(message) {
    if (!message.trim() || isStreaming) return;

    isStreaming = true;
    const sendButton = document.getElementById('sendButton');
    const messageInput = document.getElementById('messageInput');
    sendButton.disabled = true;

    // Hide welcome screen
    const welcomeScreen = document.getElementById('welcomeScreen');
    if (welcomeScreen) {
        welcomeScreen.style.display = 'none';
    }

    const chatContainer = document.getElementById('chatContainer');

    // Add user message
    const userMessage = createUserMessage(message);
    chatContainer.appendChild(userMessage);
    scrollToBottom();

    // Clear input
    messageInput.value = '';

    // Add thinking indicator
    const thinkingIndicator = createThinkingIndicator();
    chatContainer.appendChild(thinkingIndicator);
    scrollToBottom();

    try {
        const response = await fetch('/api/chat/stream', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                message: message,
                conversation_id: conversationId,
            }),
        });

        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }

        // Remove thinking indicator
        thinkingIndicator.remove();

        // Create AI message bubble
        const { element: aiMessageEl, id: messageId } = createAIMessage();
        chatContainer.appendChild(aiMessageEl);
        scrollToBottom();

        // Process SSE stream
        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let buffer = '';
        let fullContent = '';

        while (true) {
            const { done, value } = await reader.read();

            if (done) break;

            buffer += decoder.decode(value, { stream: true });
            const lines = buffer.split('\n');
            buffer = lines.pop(); // Keep incomplete line in buffer

            for (const line of lines) {
                if (line.startsWith('data: ')) {
                    try {
                        const data = JSON.parse(line.substring(6));
                        if (data.token) {
                            fullContent += data.token;
                            appendToken(messageId, data.token);
                        }
                    } catch (e) {
                        console.error('Failed to parse SSE data:', e);
                    }
                }
            }
        }

        // Finalize message (extract SQL, apply highlighting)
        finalizeMessage(messageId, fullContent);

    } catch (error) {
        console.error('Error sending message:', error);
        thinkingIndicator.remove();

        const errorDiv = document.createElement('div');
        errorDiv.className = 'message mb-6 flex justify-end';
        errorDiv.innerHTML = `
            <div class="max-w-[80%] px-5 py-3 rounded-2xl rounded-tr-sm" style="background: #fce8e8; color: #c5221f;">
                Sorry, I encountered an error. Please try again.
            </div>
        `;
        chatContainer.appendChild(errorDiv);
        scrollToBottom();
    } finally {
        isStreaming = false;
        sendButton.disabled = false;
        messageInput.focus();
    }
}

// Clear chat and reset conversation
function clearChat() {
    const chatContainer = document.getElementById('chatContainer');
    chatContainer.innerHTML = '';

    const welcomeScreen = document.getElementById('welcomeScreen');
    if (welcomeScreen) {
        welcomeScreen.style.display = 'block';
    }

    // Generate new conversation ID
    conversationId = 'conv_' + Date.now() + '_' + Math.random().toString(36).substr(2, 9);
    localStorage.setItem('conversationId', conversationId);
}

// Scroll to bottom of chat
function scrollToBottom() {
    const chatContainer = document.getElementById('chatContainer');
    chatContainer.scrollTop = chatContainer.scrollHeight;
}

// Escape HTML to prevent XSS
function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

// Event listeners
document.addEventListener('DOMContentLoaded', () => {
    initializeConversation();

    const chatForm = document.getElementById('chatForm');
    const messageInput = document.getElementById('messageInput');
    const sendButton = document.getElementById('sendButton');
    const clearChatBtn = document.getElementById('clearChat');

    // Form submission
    chatForm.addEventListener('submit', (e) => {
        e.preventDefault();
        const message = messageInput.value.trim();
        if (message) {
            sendMessage(message);
        }
    });

    // Enable/disable send button based on input
    messageInput.addEventListener('input', () => {
        sendButton.disabled = !messageInput.value.trim() || isStreaming;
    });

    // Clear chat button
    clearChatBtn.addEventListener('click', () => {
        clearChat();
    });

    // Example question cards
    document.querySelectorAll('.example-card').forEach(card => {
        card.addEventListener('click', () => {
            const example = card.getAttribute('data-example');
            messageInput.value = example;
            sendButton.disabled = false;
            messageInput.focus();
            sendMessage(example);
        });
    });

    // Focus input on load
    messageInput.focus();
});
