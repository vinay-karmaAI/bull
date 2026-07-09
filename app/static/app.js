(() => {
  const form = document.getElementById("genForm");
  const drop = document.getElementById("drop");
  const fileInput = document.getElementById("files");
  const fileList = document.getElementById("filelist");
  const submitBtn = document.getElementById("submitBtn");
  const btnLabel = submitBtn.querySelector(".btn-label");
  const status = document.getElementById("status");
  const result = document.getElementById("result");
  const rCompany = document.getElementById("rCompany");
  const rMode = document.getElementById("rMode");
  const downloadBtn = document.getElementById("downloadBtn");
  const metaLink = document.getElementById("metaLink");

  const MODE_LABEL = {
    gemini: "Google Gemini",
    claude: "Anthropic Claude",
    heuristic: "Heuristic parser (add an LLM API key for full narrative)",
  };

  function renderFiles(files) {
    fileList.innerHTML = "";
    Array.from(files).forEach((f) => {
      const li = document.createElement("li");
      const kb = f.size < 1024 * 1024
        ? `${(f.size / 1024).toFixed(1)} KB`
        : `${(f.size / (1024 * 1024)).toFixed(2)} MB`;
      li.textContent = `${f.name} · ${kb}`;
      fileList.appendChild(li);
    });
  }

  fileInput.addEventListener("change", () => renderFiles(fileInput.files));

  ["dragenter", "dragover"].forEach((ev) =>
    drop.addEventListener(ev, (e) => {
      e.preventDefault();
      drop.classList.add("dragging");
    })
  );
  ["dragleave", "drop"].forEach((ev) =>
    drop.addEventListener(ev, (e) => {
      e.preventDefault();
      drop.classList.remove("dragging");
    })
  );
  drop.addEventListener("drop", (e) => {
    if (e.dataTransfer.files.length) {
      fileInput.files = e.dataTransfer.files;
      renderFiles(fileInput.files);
    }
  });

  function setStatus(msg, cls = "", spinner = false) {
    status.className = "status-line" + (cls ? " " + cls : "");
    status.innerHTML = spinner
      ? `<span class="spinner"></span> ${msg}`
      : msg;
  }

  form.addEventListener("submit", async (e) => {
    e.preventDefault();

    const company = document.getElementById("company_name").value.trim();
    if (!company) {
      setStatus("Please enter a company name.", "err");
      return;
    }
    if (!fileInput.files.length) {
      setStatus("Attach at least one document.", "err");
      return;
    }

    const fd = new FormData();
    fd.append("company_name", company);
    Array.from(fileInput.files).forEach((f) => fd.append("files", f));

    submitBtn.disabled = true;
    btnLabel.textContent = "Working…";
    setStatus("Extracting figures, drafting narrative, laying out charts…", "", true);
    result.classList.add("hidden");

    try {
      const res = await fetch("/api/generate", { method: "POST", body: fd });
      if (!res.ok) {
        let msg = "Generation failed.";
        try {
          const j = await res.json();
          msg = j.detail || msg;
        } catch (_) {}
        throw new Error(msg);
      }
      const data = await res.json();
      rCompany.textContent = data.company_name;
      rMode.textContent = MODE_LABEL[data.extraction_mode] || data.extraction_mode;
      downloadBtn.href = data.download_url;
      metaLink.href = data.metadata_url;
      result.classList.remove("hidden");
      setStatus("Report ready.", "ok");
    } catch (err) {
      setStatus(err.message, "err");
    } finally {
      submitBtn.disabled = false;
      btnLabel.textContent = "Generate report";
    }
  });
})();
