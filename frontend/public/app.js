document.addEventListener("DOMContentLoaded", () => {
  // Configurable backend URL for decoupled architecture
  const API_BASE_URL = window.API_BASE_URL || (window.location.protocol + "//" + window.location.hostname + ":4001");

  // DOM Elements
  const dropZone = document.getElementById("drop-zone");
  const fileInput = document.getElementById("file-input");
  const jobsList = document.getElementById("jobs-list");
  
  const tabLogs = document.getElementById("tab-logs");
  const tabReport = document.getElementById("tab-report");
  const logsView = document.getElementById("logs-view");
  const reportView = document.getElementById("report-view");
  
  const currentJobIdLabel = document.getElementById("current-job-id");
  const logsTerminal = document.getElementById("logs-terminal");
  
  const reportTitle = document.getElementById("report-title");
  const reportChunksCount = document.getElementById("report-chunks-count");
  const reportMatchesCount = document.getElementById("report-matches-count");
  const reportScoreCircle = document.getElementById("report-score-circle");
  const reportScoreValue = document.getElementById("report-score-value");
  const reportAiValue = document.getElementById("report-ai-value");
  const reportRiskStatus = document.getElementById("report-risk-status");
  const reportStatusBanner = document.getElementById("report-status-banner");
  const reportSourcesTable = document.getElementById("report-sources-table");
  const reportMatchesList = document.getElementById("report-matches-list");
  
  const downloadJsonBtn = document.getElementById("download-json-btn");
  const downloadMdBtn = document.getElementById("download-md-btn");
  const downloadCsvBtn = document.getElementById("download-csv-btn");
  
  // App State
  let activeJobId = null;
  let pollIntervalId = null;
  let jobLogsCount = 0;

  // Init App
  checkOllamaStatus();
  loadJobs();
  // Poll jobs list regularly
  setInterval(loadJobs, 5000);

  // Event Listeners for tabs
  tabLogs.addEventListener("click", () => {
    tabLogs.classList.add("active");
    tabReport.classList.remove("active");
    logsView.classList.remove("hidden");
    reportView.classList.add("hidden");
  });

  tabReport.addEventListener("click", () => {
    tabReport.classList.add("active");
    tabLogs.classList.remove("active");
    reportView.classList.remove("hidden");
    logsView.classList.add("hidden");
  });

  // Global drag events to prevent missed drops opening in browser
  document.addEventListener("dragover", e => e.preventDefault());
  document.addEventListener("drop", e => e.preventDefault());

  // Removed manual click listener because drop-zone is now a <label for="file-input"> which natively passes clicks.

  ["dragenter", "dragover"].forEach(type => {
    dropZone.addEventListener(type, (e) => {
      e.preventDefault();
      dropZone.classList.add("dragover");
    });
  });

  ["dragleave", "dragend"].forEach(type => {
    dropZone.addEventListener(type, () => {
      dropZone.classList.remove("dragover");
    });
  });

  dropZone.addEventListener("drop", (e) => {
    e.preventDefault();
    dropZone.classList.remove("dragover");
    if (e.dataTransfer.files.length > 0) {
      handleFiles(e.dataTransfer.files);
    }
  });

  fileInput.addEventListener("change", () => {
    if (fileInput.files.length > 0) {
      handleFiles(fileInput.files);
    }
  });

  // Functions
  function checkOllamaStatus() {
    // Simple verification check to see if the server itself is running fine
    fetch(`${API_BASE_URL}/api/jobs`)
      .then(res => {
        const dot = document.getElementById("ollama-status-dot");
        if (res.ok) {
          dot.classList.add("green");
        } else {
          dot.classList.remove("green");
        }
      })
      .catch(() => {
        const dot = document.getElementById("ollama-status-dot");
        dot.classList.remove("green");
      });
  }

  function handleFiles(files) {
    const formData = new FormData();
    for (let i = 0; i < files.length; i++) {
      formData.append("files", files[i]);
    }

    // Clear logs terminal for fresh run
    logsTerminal.replaceChildren();
    const startLine = document.createElement("div");
    startLine.className = "term-line system-msg";
    startLine.textContent = "Uploading files to server...";
    logsTerminal.appendChild(startLine);

    fetch(`${API_BASE_URL}/api/upload`, {
      method: "POST",
      body: formData
    })
    .then(res => res.json())
    .then(data => {
      if (data.error) {
        showTermError(data.error);
        return;
      }
      
      const line = document.createElement("div");
      line.className = "term-line success-msg";
      line.textContent = data.message || "Files uploaded successfully.";
      logsTerminal.appendChild(line);
      
      // Auto-select the first job returned
      if (data.jobs && data.jobs.length > 0) {
        selectJob(data.jobs[0].job_id);
      }
      loadJobs();
    })
    .catch(err => {
      showTermError("Failed to upload files: " + err.message);
    });
  }

  function showTermError(msg) {
    const line = document.createElement("div");
    line.className = "term-line warning-msg";
    line.textContent = "❌ ERROR: " + msg;
    logsTerminal.appendChild(line);
    logsTerminal.scrollTop = logsTerminal.scrollHeight;
  }

  function loadJobs() {
    fetch(`${API_BASE_URL}/api/jobs`)
      .then(res => res.json())
      .then(jobs => {
        if (!jobs || jobs.length === 0) return;
        
        // Remove empty placeholder
        const emptyText = jobsList.querySelector(".empty-text");
        if (emptyText) emptyText.remove();
        
        // Build cards
        jobs.forEach(job => {
          let card = document.getElementById(`job-card-${job.id}`);
          
          if (!card) {
            // Create a new card
            card = document.createElement("div");
            card.id = `job-card-${job.id}`;
            card.className = "job-card";
            
            const header = document.createElement("div");
            header.className = "job-card-header";
            
            const nameEl = document.createElement("span");
            nameEl.className = "job-filename";
            nameEl.textContent = job.filename;
            
            const statusEl = document.createElement("span");
            statusEl.className = `job-status-tag ${job.status}`;
            statusEl.id = `job-tag-${job.id}`;
            statusEl.textContent = job.status;
            
            header.appendChild(nameEl);
            header.appendChild(statusEl);
            
            const progressContainer = document.createElement("div");
            progressContainer.className = "job-card-progress";
            
            const barFill = document.createElement("div");
            barFill.className = "progress-bar-fill";
            barFill.id = `job-bar-${job.id}`;
            barFill.style.width = `${job.progress}%`;
            
            progressContainer.appendChild(barFill);
            
            const scoreEl = document.createElement("span");
            scoreEl.className = "job-card-score";
            scoreEl.id = `job-score-${job.id}`;
            scoreEl.textContent = "-";
            
            card.appendChild(header);
            card.appendChild(progressContainer);
            card.appendChild(scoreEl);
            
            card.addEventListener("click", () => selectJob(job.id));
            
            // Insert at the top of list
            jobsList.insertBefore(card, jobsList.firstChild);
          } else {
            // Update existing card
            const statusEl = document.getElementById(`job-tag-${job.id}`);
            statusEl.className = `job-status-tag ${job.status}`;
            statusEl.textContent = job.status;
            
            const barFill = document.getElementById(`job-bar-${job.id}`);
            barFill.style.width = `${job.progress}%`;
            
            if (job.status === "failed") {
              card.classList.add("failed");
            }
          }
          
          // If active card, ensure it matches class
          if (activeJobId === job.id) {
            card.classList.add("active-card");
          } else {
            card.classList.remove("active-card");
          }
        });
      })
      .catch(err => console.error("Error loading jobs:", err));
  }

  function selectJob(jobId) {
    if (pollIntervalId) {
      clearInterval(pollIntervalId);
    }
    
    activeJobId = jobId;
    jobLogsCount = 0;
    
    // Highlight active job card
    document.querySelectorAll(".job-card").forEach(c => {
      if (c.id === `job-card-${jobId}`) {
        c.classList.add("active-card");
      } else {
        c.classList.remove("active-card");
      }
    });

    currentJobIdLabel.textContent = `Job ID: ${jobId}`;
    
    // Clean logs terminal
    logsTerminal.replaceChildren();
    
    // Reset tabs
    tabLogs.click();
    tabReport.disabled = true;

    // Fast poll when actively tracing
    pollJobStatus();
    pollIntervalId = setInterval(pollJobStatus, 2000);
  }

  function pollJobStatus() {
    if (!activeJobId) return;

    fetch(`${API_BASE_URL}/api/jobs/${activeJobId}`)
      .then(res => res.json())
      .then(job => {
        // Render new logs
        if (job.logs && job.logs.length > jobLogsCount) {
          const newLogs = job.logs.slice(jobLogsCount);
          newLogs.forEach(log => {
            const line = document.createElement("div");
            line.className = "term-line info-msg";
            
            // Highlight specific lines
            if (log.includes("⚠️ Plagiarism Match")) {
              line.className = "term-line warning-msg";
            } else if (log.includes("finished successfully") || log.includes("success")) {
              line.className = "term-line success-msg";
            } else if (log.includes("ERROR") || log.includes("failed")) {
              line.className = "term-line warning-msg";
            }
            
            line.textContent = log;
            logsTerminal.appendChild(line);
          });
          
          jobLogsCount = job.logs.length;
          logsTerminal.scrollTop = logsTerminal.scrollHeight;
        }

        // Render card changes
        const barFill = document.getElementById(`job-bar-${activeJobId}`);
        if (barFill) barFill.style.width = `${job.progress}%`;
        
        const statusEl = document.getElementById(`job-tag-${activeJobId}`);
        if (statusEl) {
          statusEl.className = `job-status-tag ${job.status}`;
          statusEl.textContent = job.status;
        }

        // If completed, unlock and load report
        if (job.status === "completed") {
          clearInterval(pollIntervalId);
          pollIntervalId = null;
          tabReport.disabled = false;
          
          // Fetch overall score to update tag/card
          fetch(`${API_BASE_URL}/api/reports/${activeJobId}`)
            .then(res => res.json())
            .then(report => {
              const scoreEl = document.getElementById(`job-score-${activeJobId}`);
              if (scoreEl) scoreEl.textContent = `Score: ${report.overall_plagiarism_score}%`;
              renderReport(report);
            });
        } else if (job.status === "failed") {
          clearInterval(pollIntervalId);
          pollIntervalId = null;
          const card = document.getElementById(`job-card-${activeJobId}`);
          if (card) card.classList.add("failed");
          const scoreEl = document.getElementById(`job-score-${activeJobId}`);
          if (scoreEl) scoreEl.textContent = "Failed";
        }
      })
      .catch(err => {
        console.error("Error polling job status:", err);
      });
  }

  function renderReport(report) {
    reportTitle.textContent = report.filename;
    reportChunksCount.textContent = `Chunks: ${report.total_chunks}`;
    reportMatchesCount.textContent = `Matches: ${report.plagiarized_chunks}`;
    reportScoreValue.textContent = `${report.overall_plagiarism_score}%`;
    
    if (reportAiValue) {
      reportAiValue.textContent = `${report.overall_ai_score || 0}%`;
    }
    
    // Update score circle danger status
    reportScoreCircle.className = "score-circle";
    reportStatusBanner.className = "report-status-banner";
    
    const score = report.overall_plagiarism_score;
    if (score > 40) {
      reportScoreCircle.classList.add("high");
      reportStatusBanner.classList.add("high");
      reportRiskStatus.textContent = "HIGH RISK OF PLAGIARISM";
    } else if (score > 15) {
      reportScoreCircle.classList.add("moderate");
      reportStatusBanner.classList.add("moderate");
      reportRiskStatus.textContent = "MODERATE RISK / PARAPHRASING";
    } else {
      reportScoreCircle.classList.add("clean");
      reportStatusBanner.classList.add("clean");
      reportRiskStatus.textContent = "CLEAN / ORIGINAL CONTENT";
    }

    // Populate sources table safely
    reportSourcesTable.replaceChildren();
    if (!report.sources || report.sources.length === 0) {
      const row = document.createElement("tr");
      const cell = document.createElement("td");
      cell.colSpan = 4;
      cell.className = "empty-text";
      cell.textContent = "No plagiarized sources identified.";
      row.appendChild(cell);
      reportSourcesTable.appendChild(row);
    } else {
      report.sources.forEach(src => {
        const row = document.createElement("tr");
        
        const titleTd = document.createElement("td");
        titleTd.textContent = src.title;
        
        const urlTd = document.createElement("td");
        const a = document.createElement("a");
        a.href = src.url;
        a.target = "_blank";
        a.textContent = src.url;
        urlTd.appendChild(a);
        
        const simTd = document.createElement("td");
        simTd.textContent = `${src.max_similarity}%`;
        
        const countTd = document.createElement("td");
        countTd.textContent = src.match_count;
        
        row.appendChild(titleTd);
        row.appendChild(urlTd);
        row.appendChild(simTd);
        row.appendChild(countTd);
        reportSourcesTable.appendChild(row);
      });
    }

    // Populate matches list safely
    reportMatchesList.replaceChildren();
    if (!report.detailed_matches || report.detailed_matches.length === 0) {
      const empty = document.createElement("p");
      empty.className = "empty-text";
      empty.textContent = "No matching copy-paste blocks detected.";
      reportMatchesList.appendChild(empty);
    } else {
      report.detailed_matches.forEach((m, idx) => {
        const card = document.createElement("div");
        card.className = m.similarity_score > 60 ? "match-card high-match" : "match-card";
        
        const meta = document.createElement("div");
        meta.className = "match-card-meta";
        
        const idxSpan = document.createElement("span");
        idxSpan.className = "match-index";
        idxSpan.textContent = `Match #${idx + 1} (Chunk ${m.chunk_id})`;
        
        const scoreSpan = document.createElement("span");
        scoreSpan.className = m.similarity_score > 60 ? "match-score red" : "match-score amber";
        scoreSpan.textContent = `${m.similarity_score}% similarity`;
        
        const sourceSpan = document.createElement("span");
        sourceSpan.className = "match-source";
        sourceSpan.textContent = "Source: ";
        
        const a = document.createElement("a");
        a.href = m.url;
        a.target = "_blank";
        a.textContent = m.title;
        sourceSpan.appendChild(a);
        
        meta.appendChild(idxSpan);
        meta.appendChild(scoreSpan);
        meta.appendChild(sourceSpan);
        
        const text = document.createElement("div");
        text.className = "match-text";
        text.textContent = m.matched_segment;
        
        card.appendChild(meta);
        card.appendChild(text);
        reportMatchesList.appendChild(card);
      });
    }

    // Attach download URLs
    const download = (fmt) => window.location.href = `${API_BASE_URL}/api/reports/${activeJobId}/download/${fmt}`;
    downloadJsonBtn.onclick = () => download("json");
    downloadMdBtn.onclick = () => download("md");
    downloadCsvBtn.onclick = () => download("csv");
  }
});
