const API_BASE = "http://127.0.0.1:8000/api/v1";

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  if (msg?.type !== "TRACK_APPLICATION") return;

  (async () => {
    try {
      const stored = await chrome.storage.local.get(["autoTrackEnabled", "selectedStudentId", "recentTracked"]);
      if (stored.autoTrackEnabled === false && !msg.manual) {
        sendResponse({ ok: false, skipped: true, reason: "Auto-track disabled" });
        return;
      }

      const payload = {
        ...msg.payload,
        status: msg.payload.status || "Applied",
        process_stage: msg.payload.process_stage || "Applied",
        auto_remind_days: 5
      };
      if (stored.selectedStudentId) {
        payload.student_id = stored.selectedStudentId;
      }

      const res = await fetch(`${API_BASE}/applications`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      });
      if (!res.ok) {
        const errText = await res.text();
        sendResponse({ ok: false, error: `HTTP ${res.status}: ${errText}` });
        return;
      }
      const saved = await res.json();
      const recent = [
        {
          id: saved.id,
          company: saved.company_name,
          role: saved.role_title,
          platform: saved.source_platform,
          applied_date: saved.applied_date,
          follow_up_date: saved.follow_up_date
        },
        ...(stored.recentTracked || []).filter((r) => r.id !== saved.id)
      ].slice(0, 10);
      await chrome.storage.local.set({ recentTracked: recent });
      sendResponse({ ok: true, saved });
    } catch (err) {
      sendResponse({ ok: false, error: String(err) });
    }
  })();

  return true;
});
