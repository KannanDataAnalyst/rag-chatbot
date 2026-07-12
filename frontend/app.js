// Constants
const BACKEND_URL = "http://127.0.0.1:8000";

// State
let provider = localStorage.getItem("api_provider") || "gemini";
let geminiApiKey = localStorage.getItem("gemini_api_key") || "";
let openaiApiKey = localStorage.getItem("openai_api_key") || "";
let hasGeminiKeyEnv = false;
let hasOpenaiKeyEnv = false;
let isConnected = false;
let topK = 4;

// DOM Elements
const apiProviderSelect = document.getElementById("apiProvider");
const keyLabel = document.getElementById("keyLabel");
const apiKeyInput = document.getElementById("apiKey");
const toggleApiKeyBtn = document.getElementById("toggleApiKeyBtn");
const eyeIcon = document.getElementById("eyeIcon");
const saveSettingsBtn = document.getElementById("saveSettingsBtn");
const settingsStatus = document.getElementById("settingsStatus");

const uploadZone = document.getElementById("uploadZone");
const fileInput = document.getElementById("fileInput");
const uploadProgressContainer = document.getElementById("uploadProgressContainer");
const uploadingFileName = document.getElementById("uploadingFileName");
const uploadingPercent = document.getElementById("uploadingPercent");
const uploadProgressBar = document.getElementById("uploadProgressBar");
const documentList = document.getElementById("documentList");
const clearAllDocsBtn = document.getElementById("clearAllDocsBtn");

const connectionDot = document.getElementById("connectionDot");
const connectionText = document.getElementById("connectionText");
const docCountBadge = document.getElementById("docCountBadge");

const chatLog = document.getElementById("chatLog");
const chatForm = document.getElementById("chatForm");
const chatInput = document.getElementById("chatInput");
const sendBtn = document.getElementById("sendBtn");
const welcomeContainer = document.getElementById("welcomeContainer");
const topKSlider = document.getElementById("topKSlider");
const topKValue = document.getElementById("topKValue");
const modelIndicator = document.getElementById("modelIndicator");

// Initialize marked options
marked.setOptions({
  breaks: true,
  gfm: true
});

// Initialize UI
window.addEventListener("DOMContentLoaded", () => {
  // Sync provider dropdown state
  apiProviderSelect.value = provider;
  
  // Load saved API keys and update UI elements
  updateProviderUi();
  
  // Set slider value
  topKValue.textContent = topKSlider.value;
  topK = parseInt(topKSlider.value);
  
  // Initial check
  checkConnection();
  
  // Setup event listeners
  setupEventListeners();
  
  // Create icons
  lucide.createIcons();
});

// Event Listeners Setup
function setupEventListeners() {
  // Toggle API key visibility
  toggleApiKeyBtn.addEventListener("click", () => {
    if (apiKeyInput.type === "password") {
      apiKeyInput.type = "text";
      eyeIcon.setAttribute("data-lucide", "eye-off");
    } else {
      apiKeyInput.type = "password";
      eyeIcon.setAttribute("data-lucide", "eye");
    }
    lucide.createIcons();
  });

  // Switch Provider Selection
  apiProviderSelect.addEventListener("change", (e) => {
    provider = e.target.value;
    localStorage.setItem("api_provider", provider);
    
    // Update labels, cached keys, and listing filters
    updateProviderUi();
    
    // Refresh documents listing based on the selected provider
    loadDocuments();
  });

  // Save Settings
  saveSettingsBtn.addEventListener("click", () => {
    const val = apiKeyInput.value.trim();
    if (provider === "gemini") {
      localStorage.setItem("gemini_api_key", val);
      geminiApiKey = val;
    } else {
      localStorage.setItem("openai_api_key", val);
      openaiApiKey = val;
    }
    
    showStatusMsg(settingsStatus, `${provider === 'gemini' ? 'Gemini' : 'OpenAI'} settings saved!`, "success");
    checkConnection();
  });

  // Top-K Slider
  topKSlider.addEventListener("input", (e) => {
    topK = parseInt(e.target.value);
    topKValue.textContent = topK;
  });

  // Upload Dropzone Click
  uploadZone.addEventListener("click", () => fileInput.click());
  
  // File Input Change
  fileInput.addEventListener("change", (e) => {
    if (e.target.files.length > 0) {
      uploadFiles(e.target.files);
    }
  });

  // Drag and Drop
  uploadZone.addEventListener("dragover", (e) => {
    e.preventDefault();
    uploadZone.classList.add("dragover");
  });

  uploadZone.addEventListener("dragleave", () => {
    uploadZone.classList.remove("dragover");
  });

  uploadZone.addEventListener("drop", (e) => {
    e.preventDefault();
    uploadZone.classList.remove("dragover");
    if (e.dataTransfer.files.length > 0) {
      uploadFiles(e.dataTransfer.files);
    }
  });

  // Clear Index
  clearAllDocsBtn.addEventListener("click", clearIndex);

  // Chat Submit
  chatForm.addEventListener("submit", (e) => {
    e.preventDefault();
    submitQuery();
  });

  // Textarea Auto-grow and Enter key support
  chatInput.addEventListener("input", autoResizeInput);
  chatInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      chatForm.dispatchEvent(new Event("submit"));
    }
  });

  // Welcome Screen Quick Starts
  document.querySelectorAll(".quick-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      chatInput.value = btn.getAttribute("data-query");
      autoResizeInput();
      chatInput.focus();
    });
  });
}

// Update settings UI values based on active provider
function updateProviderUi() {
  if (provider === "gemini") {
    keyLabel.textContent = "Gemini API Key";
    apiKeyInput.value = geminiApiKey;
    modelIndicator.textContent = "gemini-2.5-flash";
    
    if (hasGeminiKeyEnv) {
      apiKeyInput.placeholder = "Configured in backend .env";
    } else {
      apiKeyInput.placeholder = "Enter Gemini API Key...";
    }
  } else {
    keyLabel.textContent = "OpenAI API Key";
    apiKeyInput.value = openaiApiKey;
    modelIndicator.textContent = "gpt-4o-mini";
    
    if (hasOpenaiKeyEnv) {
      apiKeyInput.placeholder = "Configured in backend .env";
    } else {
      apiKeyInput.placeholder = "Enter OpenAI API Key...";
    }
  }
}

// Helpers
function autoResizeInput() {
  chatInput.style.height = "auto";
  chatInput.style.height = (chatInput.scrollHeight - 6) + "px";
}

function showStatusMsg(element, text, type) {
  element.textContent = text;
  element.className = `status-msg ${type}`;
  
  setTimeout(() => {
    element.className = "status-msg hide";
  }, 4000);
}

// Active API Key helper
function getActiveKey() {
  return provider === "gemini" ? geminiApiKey : openaiApiKey;
}

// Backend Communication
async function checkConnection() {
  try {
    const res = await fetch(`${BACKEND_URL}/api/settings`);
    if (!res.ok) throw new Error("API returned error status");
    const data = await res.json();
    
    hasGeminiKeyEnv = data.has_gemini_key;
    hasOpenaiKeyEnv = data.has_openai_key;
    isConnected = true;
    
    // Update Badge connection state
    connectionDot.className = "badge-dot connected pulse";
    connectionText.textContent = "Connected to backend";
    
    // Sync UI elements
    updateProviderUi();
    
    // Retrieve docs
    await loadDocuments();
  } catch (err) {
    isConnected = false;
    connectionDot.className = "badge-dot disconnected";
    connectionText.textContent = "Backend offline";
    console.error("Connection check failed:", err);
  }
}

async function loadDocuments() {
  if (!isConnected) return;
  try {
    const res = await fetch(`${BACKEND_URL}/api/documents`, {
      headers: {
        "X-Provider": provider
      }
    });
    const data = await res.json();
    const docs = data.documents;
    
    // Update count badges
    docCountBadge.textContent = `${docs.length} document${docs.length === 1 ? '' : 's'}`;
    
    if (docs.length > 0) {
      clearAllDocsBtn.classList.remove("hide");
      renderDocumentList(docs);
    } else {
      clearAllDocsBtn.classList.add("hide");
      renderEmptyDocs();
    }
  } catch (err) {
    console.error("Failed to load documents:", err);
  }
}

function renderDocumentList(docs) {
  documentList.innerHTML = "";
  docs.forEach(doc => {
    const docItem = document.createElement("div");
    docItem.className = "doc-item";
    
    const sizeKB = (doc.size_chars / 1024).toFixed(1);
    
    docItem.innerHTML = `
      <div class="doc-info">
        <i data-lucide="file-text"></i>
        <div class="doc-details">
          <span class="doc-name" title="${doc.filename}">${doc.filename}</span>
          <span class="doc-stats">${doc.chunks} chunks • ${sizeKB} KB</span>
        </div>
      </div>
      <div class="doc-actions">
        <button class="delete-doc-btn" data-filename="${doc.filename}" title="Delete Document">
          <i data-lucide="trash-2"></i>
        </button>
      </div>
    `;
    
    // Register delete action
    docItem.querySelector(".delete-doc-btn").addEventListener("click", (e) => {
      const filename = e.currentTarget.getAttribute("data-filename");
      deleteDocument(filename);
    });
    
    documentList.appendChild(docItem);
  });
  
  lucide.createIcons();
}

function renderEmptyDocs() {
  documentList.innerHTML = `
    <div class="empty-state">
      <i data-lucide="folder-open"></i>
      <p>No documents uploaded yet for ${provider === 'gemini' ? 'Gemini' : 'OpenAI'}. Add files to build your index.</p>
    </div>
  `;
  lucide.createIcons();
}

// Upload Actions
async function uploadFiles(files) {
  if (!isConnected) {
    alert("Backend is currently offline. Please start your backend server.");
    return;
  }
  
  const key = getActiveKey();
  const hasEnvKey = provider === "gemini" ? hasGeminiKeyEnv : hasOpenaiKeyEnv;
  
  if (!key && !hasEnvKey) {
    alert(`Please enter an API Key for ${provider === 'gemini' ? 'Gemini' : 'OpenAI'} in the Settings panel or configure it in the backend \`.env\` file first.`);
    return;
  }
  
  // Sequentially upload if multiple
  uploadProgressContainer.classList.remove("hide");
  
  for (let i = 0; i < files.length; i++) {
    const file = files[i];
    uploadingFileName.textContent = `Indexing ${file.name} (${provider})...`;
    uploadProgressBar.style.width = "0%";
    uploadingPercent.textContent = "0%";
    
    try {
      await uploadSingleFile(file, key);
    } catch (err) {
      alert(`Failed to upload ${file.name}: ${err.message}`);
    }
  }
  
  uploadProgressContainer.classList.add("hide");
  fileInput.value = ""; // Reset
  loadDocuments();
}

function uploadSingleFile(file, key) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    const formData = new FormData();
    formData.append("file", file);
    
    xhr.open("POST", `${BACKEND_URL}/api/upload`);
    
    // Set headers
    xhr.setRequestHeader("X-Provider", provider);
    if (key) {
      xhr.setRequestHeader("X-API-Key", key);
    }
    
    // Track Progress
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable) {
        const percent = Math.round((e.loaded / e.total) * 100);
        uploadProgressBar.style.width = `${percent}%`;
        uploadingPercent.textContent = `${percent}%`;
      }
    };
    
    xhr.onload = () => {
      if (xhr.status === 200 || xhr.status === 201) {
        resolve(JSON.parse(xhr.responseText));
      } else {
        let errMsg = "Unknown upload error";
        try {
          errMsg = JSON.parse(xhr.responseText).detail || errMsg;
        } catch(e) {}
        reject(new Error(errMsg));
      }
    };
    
    xhr.onerror = () => reject(new Error("Network connection error."));
    xhr.send(formData);
  });
}

// Delete Document
async function deleteDocument(filename) {
  if (!confirm(`Are you sure you want to delete ${filename} from the ${provider} index?`)) return;
  
  try {
    const res = await fetch(`${BACKEND_URL}/api/documents/${encodeURIComponent(filename)}`, {
      method: "DELETE",
      headers: {
        "X-Provider": provider
      }
    });
    
    if (!res.ok) {
      const data = await res.json();
      throw new Error(data.detail || "Delete operation failed.");
    }
    
    loadDocuments();
  } catch (err) {
    alert(err.message);
  }
}

// Clear Entire Index
async function clearIndex() {
  if (!confirm("Are you sure you want to delete ALL documents across ALL indices? This will wipe the database and cannot be undone.")) return;
  
  try {
    const res = await fetch(`${BACKEND_URL}/api/documents`, {
      method: "DELETE"
    });
    
    if (!res.ok) throw new Error("Wipe operation failed.");
    loadDocuments();
  } catch (err) {
    alert(err.message);
  }
}

// Submit RAG Query
async function submitQuery() {
  const queryText = chatInput.value.trim();
  if (!queryText) return;
  
  if (!isConnected) {
    alert("Backend is offline. Cannot process query.");
    return;
  }
  
  const key = getActiveKey();
  const hasEnvKey = provider === "gemini" ? hasGeminiKeyEnv : hasOpenaiKeyEnv;
  
  if (!key && !hasEnvKey) {
    alert(`API Key for ${provider === 'gemini' ? 'Gemini' : 'OpenAI'} is missing. Please save it in the settings card first.`);
    return;
  }
  
  // Hide Welcome Screen on first query
  welcomeContainer.classList.add("hide");
  
  // Reset input state
  chatInput.value = "";
  chatInput.style.height = "auto";
  
  // Append User message bubble
  appendMessage("user", queryText);
  
  // Append loading bubble
  const typingBubbleId = appendTypingIndicator();
  
  try {
    const headers = { 
      "Content-Type": "application/json",
      "X-Provider": provider
    };
    if (key) {
      headers["X-API-Key"] = key;
    }
    
    const response = await fetch(`${BACKEND_URL}/api/query`, {
      method: "POST",
      headers: headers,
      body: JSON.stringify({
        query: queryText,
        top_k: topK
      })
    });
    
    // Remove typing bubble
    removeElement(typingBubbleId);
    
    if (!response.ok) {
      const errorData = await response.json();
      throw new Error(errorData.detail || "Query failed to generate a response.");
    }
    
    const data = await response.json();
    appendMessage("assistant", data.answer, data.sources);
    
  } catch (err) {
    removeElement(typingBubbleId);
    appendMessage("assistant", `❌ **Error querying ${provider.toUpperCase()} engine:** ${err.message}\n\nPlease check that your key is valid and you have internet connectivity. Check your backend console logs for extra details.`);
  }
}

// Message Rendering
function appendMessage(sender, text, sources = []) {
  const row = document.createElement("div");
  row.className = `message-row ${sender}`;
  
  const timestamp = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  const markedText = marked.parse(text);
  
  let sourceHtml = "";
  if (sender === "assistant" && sources && sources.length > 0) {
    const sourcesId = `sources-${Math.random().toString(36).substr(2, 9)}`;
    
    const sourceItemsHtml = sources.map(src => {
      return `
        <div class="source-item">
          <div class="source-meta">
            <span class="source-doc">
              <i data-lucide="file-text"></i>
              ${src.document} (chunk #${src.index + 1})
            </span>
            <span class="source-score">${Math.round(src.similarity * 100)}% Match</span>
          </div>
          <div class="source-text">${escapeHtml(src.content)}</div>
        </div>
      `;
    }).join("");
    
    sourceHtml = `
      <div class="sources-card">
        <button class="sources-trigger" onclick="toggleSources('${sourcesId}', this)">
          <i data-lucide="chevron-down"></i>
          Sources retrieved (${sources.length})
        </button>
        <div id="${sourcesId}" class="sources-content hide">
          ${sourceItemsHtml}
        </div>
      </div>
    `;
  }
  
  row.innerHTML = `
    <div class="message-wrapper">
      <div class="message-meta">
        <span>${sender === 'user' ? 'You' : 'Assistant (' + provider.toUpperCase() + ')'}</span>
        <span>${timestamp}</span>
      </div>
      <div class="message-bubble">
        ${markedText}
      </div>
      ${sourceHtml}
    </div>
  `;
  
  chatLog.appendChild(row);
  
  // Re-run icons inside the new bubble elements
  lucide.createIcons();
  
  // Scroll to bottom
  chatLog.scrollTop = chatLog.scrollHeight;
}

function appendTypingIndicator() {
  const id = `typing-${Date.now()}`;
  const row = document.createElement("div");
  row.className = "message-row assistant";
  row.id = id;
  
  row.innerHTML = `
    <div class="message-wrapper">
      <div class="message-meta">
        <span>Assistant</span>
      </div>
      <div class="message-bubble">
        <div class="typing-indicator">
          <div class="typing-dot"></div>
          <div class="typing-dot"></div>
          <div class="typing-dot"></div>
        </div>
      </div>
    </div>
  `;
  
  chatLog.appendChild(row);
  chatLog.scrollTop = chatLog.scrollHeight;
  return id;
}

function removeElement(id) {
  const el = document.getElementById(id);
  if (el) el.remove();
}

function toggleSources(id, btn) {
  const element = document.getElementById(id);
  if (element.classList.contains("hide")) {
    element.classList.remove("hide");
    btn.classList.add("active");
  } else {
    element.classList.add("hide");
    btn.classList.remove("active");
  }
}

// Utility
function escapeHtml(text) {
  const map = {
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    '"': '&quot;',
    "'": '&#039;'
  };
  return text.replace(/[&<>"']/g, function(m) { return map[m]; });
}
