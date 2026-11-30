(() => {
  const CONFIRM_PATTERNS = [
    /your application was sent/i,
    /application submitted/i,
    /thank you for applying/i,
    /thanks for applying/i,
    /successfully applied/i,
    /application has been received/i,
    /we have received your application/i,
    /you applied to this job/i
  ];

  const URL_CONFIRM_RE = /\/(thank-you|confirmation|application-submitted|post-apply|success)\b/i;
  let trackedUrls = new Set();

  function detectPlatform(host) {
    if (host.includes("linkedin.com")) return "LinkedIn";
    if (host.includes("myworkdayjobs.com")) return "Workday";
    if (host.includes("greenhouse.io")) return "Greenhouse";
    if (host.includes("lever.co")) return "Lever";
    if (host.includes("ashbyhq.com")) return "Ashby";
    if (host.includes("instahyre.com")) return "Instahyre";
    if (host.includes("internshala.com")) return "Internshala";
    if (host.includes("unstop.com")) return "Unstop";
    if (host.includes("naukri.com")) return "Naukri";
    return "Company Careers";
  }

  function extractRoleAndCompany() {
    const host = window.location.hostname.toLowerCase();
    const h1 = (document.querySelector("h1")?.textContent || "").trim();
    const titleParts = (document.title || "").split(/\s*[|\-–—]\s*/).map((s) => s.trim()).filter(Boolean);

    let role = h1 || titleParts[0] || "Engineering Role";
    let company = "";

    const compSelectors = [
      ".job-details-jobs-unified-top-card__company-name",
      ".topcard__org-name-link",
      ".company-name",
      ".company_name",
      "[data-automation-id='company']",
      ".posting-categories .sort-by-team"
    ];
    for (const sel of compSelectors) {
      const el = document.querySelector(sel);
      const txt = (el?.textContent || "").trim();
      if (txt && txt.length <= 80) {
        company = txt;
        break;
      }
    }

    if (!company && titleParts.length >= 2) {
      company = titleParts[1];
    }
    if (!company && host.includes("myworkdayjobs.com")) {
      company = host.split(".")[0];
    }

    return {
      role_title: role.slice(0, 180),
      company_name: company.slice(0, 120),
      source_platform: detectPlatform(host),
      application_url: window.location.href
    };
  }

  function showToast(text) {
    const existing = document.getElementById("campushire-auto-toast");
    if (existing) existing.remove();
    const div = document.createElement("div");
    div.id = "campushire-auto-toast";
    div.textContent = text;
    Object.assign(div.style, {
      position: "fixed",
      bottom: "20px",
      right: "20px",
      zIndex: "2147483647",
      background: "#059669",
      color: "#ffffff",
      padding: "10px 14px",
      borderRadius: "10px",
      fontSize: "12px",
      fontFamily: "system-ui, sans-serif",
      fontWeight: "600",
      boxShadow: "0 10px 25px rgba(0,0,0,0.25)"
    });
    document.body.appendChild(div);
    setTimeout(() => div.remove(), 4500);
  }

  function triggerTrack(manual = false) {
    const key = window.location.href.split("#")[0];
    if (!manual && trackedUrls.has(key)) return;
    const payload = extractRoleAndCompany();
    if (!payload.company_name && !manual) return;
    trackedUrls.add(key);

    chrome.runtime.sendMessage({ type: "TRACK_APPLICATION", manual, payload }, (resp) => {
      if (resp?.ok && resp.saved) {
        showToast(`✓ Tracked ${resp.saved.company_name} in CampusHire AI (Reminder: ${resp.saved.follow_up_date || "Set"})`);
      }
    });
  }

  function checkSubmissionSignals() {
    const url = window.location.href;
    if (URL_CONFIRM_RE.test(url)) {
      triggerTrack(false);
      return;
    }
    const bodySnippet = (document.body?.innerText || "").slice(0, 8000);
    if (CONFIRM_PATTERNS.some((re) => re.test(bodySnippet))) {
      triggerTrack(false);
    }
  }

  // Watch SPA route changes & confirmation modal renders (passive, user-driven only)
  const observer = new MutationObserver(() => {
    checkSubmissionSignals();
  });
  if (document.body) {
    observer.observe(document.body, { childList: true, subtree: true });
    setTimeout(checkSubmissionSignals, 1200);
  }

  // Also allow popup manual capture trigger
  chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
    if (msg?.type === "EXTRACT_AND_TRACK_NOW") {
      const payload = extractRoleAndCompany();
      chrome.runtime.sendMessage({ type: "TRACK_APPLICATION", manual: true, payload }, sendResponse);
      return true;
    }
  });
})();
