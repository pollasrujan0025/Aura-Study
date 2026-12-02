(() => {
  const DEFAULT_LOCAL_API = "http://127.0.0.1:8000";
  const STORAGE_KEY = "aura_study_api_base";

  const SAMPLE_MATERIALS = {
    photosynthesis:
      "Photosynthesis is the biochemical process used by plants, algae, and some bacteria to convert light energy into chemical energy stored in glucose. Inside chloroplasts, chlorophyll absorbs sunlight, splitting water (H2O) into oxygen gas (released as a byproduct) and energized electrons during the light-dependent reactions. In the Calvin cycle (light-independent reactions in the stroma), ATP and NADPH power the conversion of carbon dioxide (CO2) from the air into sugar.",
    tcp:
      "TCP (Transmission Control Protocol) is connection-oriented: it performs a 3-way handshake (SYN, SYN-ACK, ACK), guarantees ordered delivery, retransmits lost packets, and uses flow/congestion control. UDP (User Datagram Protocol) is connectionless: it sends datagrams immediately without a handshake or delivery guarantees, making it faster and lower-latency for live video calls, gaming, and DNS lookups.",
  };

  const SPEECH_LANG_MAP = {
    English: "en-IN",
    Telugu: "te-IN",
    Tenglish: "en-IN",
    Hindi: "hi-IN",
    Tamil: "ta-IN",
  };

  // Application state (in-memory only for uploaded files)
  const state = {
    selectedFile: null,
    previewObjectUrl: null,
    topicContext: "",
    activeTab: "explain",
    recognition: null,
    isListening: false,
  };

  // DOM helpers
  const $ = (id) => document.getElementById(id);

  function getApiBase() {
    const saved = localStorage.getItem(STORAGE_KEY);
    if (saved && saved.trim()) return saved.trim().replace(/\/+$/, "");
    if (window.AURA_API_BASE) return String(window.AURA_API_BASE).replace(/\/+$/, "");
    return DEFAULT_LOCAL_API;
  }

  function setApiBase(url) {
    const clean = (url || "").trim().replace(/\/+$/, "");
    if (clean) {
      localStorage.setItem(STORAGE_KEY, clean);
    } else {
      localStorage.removeItem(STORAGE_KEY);
    }
  }

  // Health Check
  async function checkBackendHealth() {
    const dot = $("health-dot");
    const text = $("health-text");
    dot.className = "h-2 w-2 rounded-full bg-amber-400 animate-pulse";
    text.textContent = "Checking API…";

    try {
      const controller = new AbortController();
      const timer = setTimeout(() => controller.abort(), 5000);
      const res = await fetch(`${getApiBase()}/health`, { signal: controller.signal });
      clearTimeout(timer);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      if (data.status === "ok") {
        dot.className = "h-2 w-2 rounded-full bg-emerald-400";
        text.textContent = "API Online";
        return;
      }
      throw new Error("Unexpected payload");
    } catch {
      dot.className = "h-2 w-2 rounded-full bg-rose-400";
      text.textContent = "API Offline";
    }
  }

  // File management (RAM only)
  function clearSelectedFile() {
    state.selectedFile = null;
    if (state.previewObjectUrl) {
      URL.revokeObjectURL(state.previewObjectUrl);
      state.previewObjectUrl = null;
    }
    $("file-input").value = "";
    $("image-preview-thumb").src = "";
    $("image-preview-thumb").classList.add("hidden");
    $("file-preview").classList.add("hidden");
    $("dropzone-empty").classList.remove("hidden");
  }

  function formatBytes(bytes) {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  }

  function handleFileSelected(file) {
    if (!file) return;
    const isPdf = file.type === "application/pdf" || file.name.toLowerCase().endsWith(".pdf");
    const isImage = file.type.startsWith("image/");
    if (!isPdf && !isImage) {
      showMaterialError("Unsupported file. Upload a PDF or image (PNG, JPG, WEBP, GIF).");
      return;
    }
    if (file.size > 10 * 1024 * 1024) {
      showMaterialError("File exceeds 10 MB limit for free-tier in-memory processing.");
      return;
    }

    clearMaterialError();
    if (state.previewObjectUrl) {
      URL.revokeObjectURL(state.previewObjectUrl);
      state.previewObjectUrl = null;
    }

    state.selectedFile = file;
    $("file-badge-type").textContent = isPdf ? "PDF" : "IMG";
    $("file-name-label").textContent = file.name;
    $("file-size-label").textContent = formatBytes(file.size);

    if (isImage) {
      state.previewObjectUrl = URL.createObjectURL(file);
      $("image-preview-thumb").src = state.previewObjectUrl;
      $("image-preview-thumb").classList.remove("hidden");
    } else {
      $("image-preview-thumb").classList.add("hidden");
    }

    $("dropzone-empty").classList.add("hidden");
    $("file-preview").classList.remove("hidden");
    $("file-preview").classList.add("flex");
  }

  function showMaterialError(msg) {
    const el = $("material-error");
    el.textContent = msg;
    el.classList.remove("hidden");
  }

  function clearMaterialError() {
    const el = $("material-error");
    el.textContent = "";
    el.classList.add("hidden");
  }

  // Tabs
  function switchTab(tab) {
    state.activeTab = tab;
    const isExplain = tab === "explain";

    $("panel-explain").classList.toggle("hidden", !isExplain);
    $("panel-teach").classList.toggle("hidden", isExplain);

    $("tab-explain-btn").setAttribute("aria-selected", String(isExplain));
    $("tab-teach-btn").setAttribute("aria-selected", String(!isExplain));

    const activeClasses = "rounded-lg bg-gradient-to-r from-violet-600 to-indigo-600 px-4 py-2 text-sm font-semibold text-white shadow transition";
    const idleClasses = "rounded-lg px-4 py-2 text-sm font-medium text-zinc-400 transition hover:text-white";

    $("tab-explain-btn").className = isExplain ? activeClasses : idleClasses;
    $("tab-teach-btn").className = !isExplain ? activeClasses : idleClasses;

    // Sync context preview if user pasted raw text without running Explain yet
    if (!isExplain && !state.topicContext.trim()) {
      const pasted = $("raw-text-input").value.trim();
      if (pasted.length >= 10) {
        updateTopicContext(pasted, "Pasted Study Notes");
      }
    }
  }

  function updateTopicContext(contextText, titleLabel = "") {
    state.topicContext = contextText.trim();
    $("teach-context-input").value = state.topicContext;

    if (state.topicContext) {
      const snippet = state.topicContext.length > 140
        ? `${state.topicContext.slice(0, 140)}…`
        : state.topicContext;
      $("context-preview-text").textContent = snippet;
    } else {
      $("context-preview-text").textContent =
        'No topic context yet — run Explain first or click "Edit Reference Context".';
    }

    if (titleLabel) {
      $("active-topic-pill-text").textContent = titleLabel;
      $("active-topic-pill").classList.remove("hidden");
      $("active-topic-pill").classList.add("inline-flex");
    }
  }

  // Feature B: Visual Doubt Solver (/api/explain)
  async function handleExplainSubmit() {
    clearMaterialError();
    const rawText = $("raw-text-input").value.trim();
    const language = $("language-select").value;

    if (!state.selectedFile && rawText.length < 5) {
      showMaterialError("Upload a PDF/image or paste at least a short study note.");
      return;
    }

    switchTab("explain");
    $("explain-empty").classList.add("hidden");
    $("explain-result").classList.add("hidden");
    $("explain-loading").classList.remove("hidden");
    $("explain-submit-btn").disabled = true;
    $("explain-btn-label").textContent = "Generating…";

    const formData = new FormData();
    if (state.selectedFile) {
      formData.append("file", state.selectedFile);
    }
    if (rawText) {
      formData.append("text", rawText);
    }
    formData.append("language", language);

    try {
      const res = await fetch(`${getApiBase()}/api/explain`, {
        method: "POST",
        body: formData,
      });

      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data.detail || `Server error (${res.status})`);
      }

      renderExplainResult(data);
    } catch (err) {
      $("explain-empty").classList.remove("hidden");
      showMaterialError(err.message || "Could not reach backend API.");
    } finally {
      $("explain-loading").classList.add("hidden");
      $("explain-submit-btn").disabled = false;
      $("explain-btn-label").textContent = "Explain Like I'm 12";
    }
  }

  function renderExplainResult(data) {
    $("explain-title").textContent = data.title || "Topic Breakdown";
    $("explain-model-badge").textContent = data.model_used ? `Model: ${data.model_used}` : "";
    $("explain-body").textContent = data.simple_explanation || "";

    const takeawaysEl = $("explain-takeaways");
    takeawaysEl.innerHTML = "";
    (data.key_takeaways || []).forEach((point) => {
      const li = document.createElement("li");
      li.className = "flex items-start gap-2.5";
      const bullet = document.createElement("span");
      bullet.className = "mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-indigo-400";
      const span = document.createElement("span");
      span.textContent = point;
      li.append(bullet, span);
      takeawaysEl.appendChild(li);
    });

    $("explain-question").textContent = data.quick_check_question || "";

    const fallbackContext =
      data.extracted_context ||
      `${data.title}\n${data.simple_explanation}\nKey points: ${(data.key_takeaways || []).join("; ")}`;
    updateTopicContext(fallbackContext, data.title || "Active Topic");

    $("explain-result").classList.remove("hidden");
  }

  // Feature C: Teach It Back (/api/teach-back)
  async function handleTeachBackSubmit() {
    const errEl = $("teach-error");
    errEl.textContent = "";

    const context = $("teach-context-input").value.trim() || state.topicContext.trim();
    const explanation = $("student-explanation-input").value.trim();
    const language = $("language-select").value;

    if (context.length < 10) {
      errEl.textContent = "Add a topic first (run Explain or click 'Edit Reference Context').";
      return;
    }
    if (explanation.length < 5) {
      errEl.textContent = "Type or speak your explanation before evaluating.";
      return;
    }

    stopVoiceInput();
    $("teach-result").classList.add("hidden");
    $("teach-loading").classList.remove("hidden");
    $("teach-submit-btn").disabled = true;
    $("teach-btn-label").textContent = "Evaluating…";

    try {
      const res = await fetch(`${getApiBase()}/api/teach-back`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          topic_context: context,
          student_explanation: explanation,
          language,
        }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data.detail || `Server error (${res.status})`);
      }
      renderTeachBackResult(data);
    } catch (err) {
      errEl.textContent = err.message || "Failed to evaluate explanation.";
    } finally {
      $("teach-loading").classList.add("hidden");
      $("teach-submit-btn").disabled = false;
      $("teach-btn-label").textContent = "Evaluate My Understanding";
    }
  }

  function renderBulletList(element, items, dotClass, emptyText) {
    element.innerHTML = "";
    if (!items || items.length === 0) {
      const li = document.createElement("li");
      li.className = "text-xs text-zinc-400 italic";
      li.textContent = emptyText;
      element.appendChild(li);
      return;
    }
    items.forEach((text) => {
      const li = document.createElement("li");
      li.className = "flex items-start gap-2";
      const dot = document.createElement("span");
      dot.className = `mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full ${dotClass}`;
      const body = document.createElement("span");
      body.textContent = text;
      li.append(dot, body);
      element.appendChild(li);
    });
  }

  function renderTeachBackResult(data) {
    const score = Math.max(0, Math.min(100, Number(data.clarity_score ?? 0)));
    $("clarity-score-value").textContent = String(score);

    const circumference = 263.89;
    const offset = circumference - (score / 100) * circumference;
    $("score-ring").style.strokeDashoffset = String(offset);

    let verdict = "Keep going—you're building the foundation!";
    if (score >= 85) verdict = "Mastery level! Crystal-clear teaching.";
    else if (score >= 65) verdict = "Solid grasp! Just a few gaps to tighten.";
    else if (score >= 40) verdict = "Good start—review the missed pieces below.";
    $("clarity-verdict").textContent = verdict;
    $("teach-model-badge").textContent = data.model_used ? `Evaluated with ${data.model_used}` : "";

    renderBulletList($("nailed-list"), data.what_you_nailed, "bg-emerald-400", "Keep refining—try explaining the core idea first.");
    renderBulletList($("missed-list"), data.what_you_missed, "bg-amber-400", "Nothing major missed!");
    renderBulletList($("corrections-list"), data.corrections, "bg-rose-400", "Spot-on! No corrections needed.");

    $("next-tip-text").textContent = data.next_tip || "";
    $("teach-result").classList.remove("hidden");
  }

  // Web Speech API (Voice-to-Text)
  function initSpeechRecognition() {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    const micBtn = $("mic-btn");
    const statusEl = $("speech-status");

    if (!SpeechRecognition) {
      micBtn.disabled = true;
      micBtn.classList.add("opacity-50", "cursor-not-allowed");
      statusEl.textContent = "Voice input unavailable in this browser (use Chrome/Edge).";
      return;
    }

    micBtn.addEventListener("click", () => {
      if (state.isListening) {
        stopVoiceInput();
      } else {
        startVoiceInput(SpeechRecognition);
      }
    });
  }

  function startVoiceInput(SpeechRecognition) {
    const recognition = new SpeechRecognition();
    const selectedLang = $("language-select").value;
    recognition.lang = SPEECH_LANG_MAP[selectedLang] || "en-US";
    recognition.continuous = true;
    recognition.interimResults = true;

    const textarea = $("student-explanation-input");
    const baseText = textarea.value.trim();
    let finalTranscript = "";

    recognition.onstart = () => {
      state.isListening = true;
      $("mic-btn").classList.add("mic-listening", "border-rose-400/60", "bg-rose-500/20", "text-rose-200");
      $("mic-btn-label").textContent = "Stop Listening";
      $("speech-status").textContent = "Listening… speak naturally";
    };

    recognition.onresult = (event) => {
      let interim = "";
      finalTranscript = "";
      for (let i = 0; i < event.results.length; i++) {
        const chunk = event.results[i][0].transcript;
        if (event.results[i].isFinal) {
          finalTranscript += chunk + " ";
        } else {
          interim += chunk;
        }
      }
      const combined = [baseText, finalTranscript.trim(), interim.trim()]
        .filter(Boolean)
        .join(" ");
      textarea.value = combined;
    };

    recognition.onerror = (event) => {
      $("speech-status").textContent = `Mic error: ${event.error}`;
      stopVoiceInput();
    };

    recognition.onend = () => {
      if (state.isListening) {
        stopVoiceInput();
      }
    };

    state.recognition = recognition;
    recognition.start();
  }

  function stopVoiceInput() {
    state.isListening = false;
    if (state.recognition) {
      try {
        state.recognition.stop();
      } catch {
        // Ignore already-stopped recognition
      }
      state.recognition = null;
    }
    $("mic-btn").classList.remove("mic-listening", "border-rose-400/60", "bg-rose-500/20", "text-rose-200");
    $("mic-btn-label").textContent = "Speak Explanation";
    if ($("speech-status").textContent.startsWith("Listening")) {
      $("speech-status").textContent = "Voice captured";
    }
  }

  // Event wiring
  function init() {
    $("api-base-input").value = getApiBase();
    checkBackendHealth();

    $("api-settings-toggle").addEventListener("click", () => {
      $("api-settings-panel").classList.toggle("hidden");
    });

    $("api-base-save").addEventListener("click", () => {
      setApiBase($("api-base-input").value);
      checkBackendHealth();
    });

    $("api-base-reset").addEventListener("click", () => {
      localStorage.removeItem(STORAGE_KEY);
      $("api-base-input").value = getApiBase();
      checkBackendHealth();
    });

    // Dropzone & file input
    const dropzone = $("dropzone");
    const fileInput = $("file-input");

    fileInput.addEventListener("change", (e) => {
      if (e.target.files && e.target.files[0]) {
        handleFileSelected(e.target.files[0]);
      }
    });

    ["dragenter", "dragover"].forEach((evtName) => {
      dropzone.addEventListener(evtName, (e) => {
        e.preventDefault();
        dropzone.classList.add("aura-dropzone-active");
      });
    });

    ["dragleave", "drop"].forEach((evtName) => {
      dropzone.addEventListener(evtName, (e) => {
        e.preventDefault();
        dropzone.classList.remove("aura-dropzone-active");
      });
    });

    dropzone.addEventListener("drop", (e) => {
      const files = e.dataTransfer?.files;
      if (files && files[0]) {
        handleFileSelected(files[0]);
      }
    });

    $("clear-file-btn").addEventListener("click", (e) => {
      e.preventDefault();
      e.stopPropagation();
      clearSelectedFile();
    });

    $("clear-text-btn").addEventListener("click", () => {
      $("raw-text-input").value = "";
      clearMaterialError();
    });

    document.querySelectorAll(".sample-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const key = btn.getAttribute("data-sample");
        if (SAMPLE_MATERIALS[key]) {
          clearSelectedFile();
          $("raw-text-input").value = SAMPLE_MATERIALS[key];
          clearMaterialError();
        }
      });
    });

    $("explain-submit-btn").addEventListener("click", handleExplainSubmit);
    $("tab-explain-btn").addEventListener("click", () => switchTab("explain"));
    $("tab-teach-btn").addEventListener("click", () => switchTab("teach"));
    $("go-teach-back-btn").addEventListener("click", () => switchTab("teach"));

    $("toggle-context-btn").addEventListener("click", () => {
      $("context-editor-wrap").classList.toggle("hidden");
    });

    $("teach-context-input").addEventListener("input", (e) => {
      state.topicContext = e.target.value;
    });

    $("teach-submit-btn").addEventListener("click", handleTeachBackSubmit);

    initSpeechRecognition();
  }

  document.addEventListener("DOMContentLoaded", init);
})();
