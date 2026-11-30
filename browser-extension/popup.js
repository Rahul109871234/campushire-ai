const API_BASE = "http://127.0.0.1:8000/api/v1";

async function initPopup() {
  const select = document.getElementById("profileSelect");
  const toggle = document.getElementById("autoToggle");
  const trackBtn = document.getElementById("trackNowBtn");
  const statusMsg = document.getElementById("statusMsg");
  const recentList = document.getElementById("recentList");

  const stored = await chrome.storage.local.get(["autoTrackEnabled", "selectedStudentId", "recentTracked"]);
  toggle.checked = stored.autoTrackEnabled !== false;

  try {
    const res = await fetch(`${API_BASE}/resumes`);
    if (res.ok) {
      const resumes = await res.json();
      const seen = new Set();
      for (const r of resumes) {
        if (seen.has(r.student_id)) continue;
        seen.add(r.student_id);
        const opt = document.createElement("option");
        opt.value = r.student_id;
        opt.textContent = `${r.structured_profile?.full_name || r.filename} (${r.structured_profile?.graduation_year || "Student"})`;
        if (stored.selectedStudentId === r.student_id) opt.selected = true;
        select.appendChild(opt);
      }
    }
  } catch {
    statusMsg.textContent = "Start CampusHire backend on port 8000 to sync profiles.";
  }

  select.addEventListener("change", async () => {
    await chrome.storage.local.set({ selectedStudentId: select.value });
  });

  toggle.addEventListener("change", async () => {
    await chrome.storage.local.set({ autoTrackEnabled: toggle.checked });
  });

  function renderRecent(items) {
    recentList.innerHTML = "<div class='muted' style='margin-bottom:6px;'>Recently Tracked</div>";
    if (!items || items.length === 0) {
      recentList.innerHTML += "<div class='muted'>No auto-tracked applications yet.</div>";
      return;
    }
    for (const item of items) {
      const div = document.createElement("div");
      div.className = "item";
      div.innerHTML = `<strong>${item.company}</strong> — ${item.role}<div class='muted'>${item.platform} · Applied ${item.applied_date || "today"} · Reminder ${item.follow_up_date || "-"}</div>`;
      recentList.appendChild(div);
    }
  }

  renderRecent(stored.recentTracked || []);

  trackBtn.addEventListener("click", async () => {
    statusMsg.textContent = "Capturing tab...";
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (!tab?.id) return;
    chrome.tabs.sendMessage(tab.id, { type: "EXTRACT_AND_TRACK_NOW" }, async (resp) => {
      if (resp?.ok) {
        statusMsg.textContent = `✓ Logged ${resp.saved.company_name} (${resp.saved.source_platform})`;
        const upd = await chrome.storage.local.get(["recentTracked"]);
        renderRecent(upd.recentTracked || []);
      } else {
        statusMsg.textContent = resp?.error || "Open a supported job site tab first.";
      }
    });
  });
}

initPopup();
