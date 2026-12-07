"use client";

import React, { useEffect, useRef, useState } from "react";
import {
  Activity,
  AlertTriangle,
  Bell,
  BookmarkPlus,
  Briefcase,
  Building2,
  Check,
  CheckCircle2,
  ClipboardList,
  Clock,
  Copy,
  ExternalLink,
  FileText,
  GraduationCap,
  LayoutDashboard,
  Lock,
  LogOut,
  MapPin,
  Moon,
  Play,
  RefreshCw,
  Search,
  Send,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Sun,
  ThumbsUp,
  Trash2,
  Upload,
  Users,
  X,
} from "lucide-react";
import {
  AgentRunRecord,
  ApplicationRecord,
  approveOutreachDraft,
  AuthStudent,
  clearEphemeralClientCache,
  CommunityPostRecord,
  computeMatches,
  createApplication,
  createCommunityPost,
  discoverJobs,
  discoverStartups,
  downloadTailoredResumeFile,
  encryptServerVault,
  exportPrivacyVault,
  fetchCommunityAnalytics,
  fetchCurrentStudent,
  fetchEmailSyncStatus,
  fetchHealth,
  fetchPrivacyStatus,
  fetchReferralSummary,
  findReferralsByLink,
  generateInterviewPrep,
  generateOutreachDraft,
  getAuthToken,
  getSessionCache,
  importReferralsCsv,
  importUploadedLinkedInZip,
  InterviewPrepResponse,
  JobMatchRecord,
  JobRecord,
  listAgentRuns,
  listApplications,
  listCommunityPosts,
  listJobs,
  listMatches,
  listOutreachDrafts,
  listReferrals,
  listResumes,
  listStartups,
  loginAccount,
  OutreachDraftRecord,
  PrivacySecurityStatus,
  purgeMyAccountData,
  ReferralLinkSearchResponse,
  ReferralMatchRecord,
  ReferralNetworkSummary,
  registerAccount,
  rejectOutreachDraft,
  ResumeRecord,
  runFullWorkflow,
  seedDemoReferrals,
  seedDemoResume,
  setAuthToken,
  setSessionCache,
  startDemoSession,
  StartupRecord,
  syncApplicationsEmail,
  tailorResumeForJob,
  TailorResumeResponse,
  updateApplication,
  updateOutreachDraft,
  updatePrivacyOptIn,
  uploadResumeFile,
  upvoteCommunityPost,
  verifyJobLive,
  verifyJobPayload,
} from "@/lib/api";

type NavKey =
  | "overview"
  | "resume"
  | "jobs"
  | "startups"
  | "referrals"
  | "outreach"
  | "tracker"
  | "community"
  | "admin";

const NAV_ITEMS: { key: NavKey; label: string; icon: React.ReactNode; phase: string }[] = [
  { key: "overview", label: "Overview Dashboard", icon: <LayoutDashboard className="h-4 w-4" />, phase: "Core" },
  { key: "resume", label: "My Resume", icon: <FileText className="h-4 w-4" />, phase: "P1" },
  { key: "jobs", label: "Recommended Jobs", icon: <Briefcase className="h-4 w-4" />, phase: "P2–P3" },
  { key: "startups", label: "Startup Explorer", icon: <Building2 className="h-4 w-4" />, phase: "P4" },
  { key: "referrals", label: "Referral Network", icon: <Users className="h-4 w-4" />, phase: "P4" },
  { key: "outreach", label: "Outreach Copilot", icon: <Send className="h-4 w-4" />, phase: "P5" },
  { key: "tracker", label: "Application Tracker", icon: <ClipboardList className="h-4 w-4" />, phase: "P5" },
  { key: "community", label: "IIITDMJ Community", icon: <GraduationCap className="h-4 w-4" />, phase: "P6" },
  { key: "admin", label: "Admin Panel", icon: <Activity className="h-4 w-4" />, phase: "Ops" },
];

const CITIES = ["All", "Bengaluru", "Hyderabad", "Pune", "Mumbai", "Delhi NCR", "Remote India"];
const STATUSES = ["All", "Verified", "Listed", "Unverified", "Expired"];
const PLATFORMS = ["All", "freshly_funded_radar", "workday", "greenhouse", "lever", "ashby", "smartrecruiters", "instahyre", "internshala", "unstop", "remotive", "company_careers", "curated"];
const REFERRAL_CATEGORIES = [
  "All",
  "Founder / Co-founder",
  "CTO / Engineering Head",
  "Engineering Manager",
  "Software Engineer",
  "Alumni",
  "Technical Recruiter",
  "HR / Talent Acquisition",
  "Startup ecosystem contact",
];
const PROCESS_STAGES = [
  "Saved",
  "Applied",
  "Online Assessment",
  "Technical Interview",
  "Interviewing",
  "HR / Final Round",
  "Offer",
  "Rejected",
];
const APP_STATUSES: ApplicationRecord["status"][] = ["Saved", "Applied", "Interviewing", "Offer", "Rejected"];

function verificationBadge(status: string) {
  switch (status) {
    case "Verified":
      return "bg-emerald-500/15 text-emerald-600 dark:text-emerald-400 border-emerald-500/30";
    case "Listed":
      return "bg-sky-500/15 text-sky-600 dark:text-sky-400 border-sky-500/30";
    case "Expired":
      return "bg-slate-500/15 text-slate-500 dark:text-slate-400 border-slate-500/30";
    default:
      return "bg-amber-500/15 text-amber-600 dark:text-amber-400 border-amber-500/30";
  }
}

export default function CampusHireDashboard() {
  const [activeNav, setActiveNav] = useState<NavKey>("overview");
  const [dark, setDark] = useState(true);

  const [authChecked, setAuthChecked] = useState(false);
  const [authStudent, setAuthStudent] = useState<AuthStudent | null>(null);
  const [authMode, setAuthMode] = useState<"login" | "register">("login");
  const [authEmail, setAuthEmail] = useState("");
  const [authPassword, setAuthPassword] = useState("");
  const [authName, setAuthName] = useState("");
  const [authCollege, setAuthCollege] = useState("PDPM IIITDM Jabalpur");
  const [authBranch, setAuthBranch] = useState("CSE");
  const [authGradYear, setAuthGradYear] = useState("2027");
  const [dpdpConsent, setDpdpConsent] = useState(false);
  const [authBusy, setAuthBusy] = useState(false);
  const [authError, setAuthError] = useState<string | null>(null);
  const [uploadConsent, setUploadConsent] = useState(true);

  const [health, setHealth] = useState<{ status: string; embedding_provider?: string } | null>(null);
  const [resumes, setResumes] = useState<ResumeRecord[]>([]);
  const [jobs, setJobs] = useState<JobRecord[]>([]);
  const [matches, setMatches] = useState<JobMatchRecord[]>([]);
  const [startups, setStartups] = useState<StartupRecord[]>([]);
  const [referrals, setReferrals] = useState<ReferralMatchRecord[]>([]);
  const [referralSummary, setReferralSummary] = useState<ReferralNetworkSummary | null>(null);
  const [drafts, setDrafts] = useState<OutreachDraftRecord[]>([]);
  const [applications, setApplications] = useState<ApplicationRecord[]>([]);
  const [communityPosts, setCommunityPosts] = useState<CommunityPostRecord[]>([]);
  const [communityAnalytics, setCommunityAnalytics] = useState<Record<string, unknown> | null>(null);
  const [runs, setRuns] = useState<AgentRunRecord[]>([]);

  const [selectedResumeId, setSelectedResumeId] = useState<string>("");
  const [cityFilter, setCityFilter] = useState("All");
  const [statusFilter, setStatusFilter] = useState("All");
  const [platformFilter, setPlatformFilter] = useState("All");
  const [employmentFilter, setEmploymentFilter] = useState("All");
  const [onlyWarmJobs, setOnlyWarmJobs] = useState(false);
  const [onlySalaryDisclosed, setOnlySalaryDisclosed] = useState(false);
  const [onlyOssRepo, setOnlyOssRepo] = useState(false);
  const [eqInitialPct, setEqInitialPct] = useState(0.25);
  const [eqStage, setEqStage] = useState<"Seed" | "Series A">("Seed");
  const [eqFutureRounds, setEqFutureRounds] = useState(2);
  const [eqExerciseWindow, setEqExerciseWindow] = useState<"90 days" | "7-10 years">("90 days");
  const [eqDoubleTrigger, setEqDoubleTrigger] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const [hideSuspicious, setHideSuspicious] = useState(true);
  const [liveWebSearch, setLiveWebSearch] = useState(true);

  const [refCategoryFilter, setRefCategoryFilter] = useState("All");
  const [refCompanyFilter, setRefCompanyFilter] = useState("");
  const [refSearchQuery, setRefSearchQuery] = useState("");
  const [refOnlyOpenJobs, setRefOnlyOpenJobs] = useState(false);

  const [refLinkUrl, setRefLinkUrl] = useState("");
  const [refLinkCompany, setRefLinkCompany] = useState("");
  const [refLinkRole, setRefLinkRole] = useState("");
  const [refLinkShared, setRefLinkShared] = useState(true);
  const [refLinkResult, setRefLinkResult] = useState<ReferralLinkSearchResponse | null>(null);

  const [busy, setBusy] = useState<string | null>(null);
  const [banner, setBanner] = useState<{ type: "ok" | "err"; text: string } | null>(null);
  const [copiedId, setCopiedId] = useState<string | null>(null);

  // Resume form
  const resumeInputRef = useRef<HTMLInputElement | null>(null);
  const [uploadFile, setUploadFile] = useState<File | null>(null);
  const [uploadName, setUploadName] = useState("");
  const [uploadCollege, setUploadCollege] = useState("PDPM IIITDM Jabalpur");
  const [uploadGradYear, setUploadGradYear] = useState("2027");
  const [uploadLocations, setUploadLocations] = useState("Bengaluru, Hyderabad, Pune, Remote India");

  // Deep-context ATS Resume Tailor
  const [tailorJobId, setTailorJobId] = useState("");
  const [tailorCustomRole, setTailorCustomRole] = useState("");
  const [tailorCustomComp, setTailorCustomComp] = useState("");
  const [tailorCustomJd, setTailorCustomJd] = useState("");
  const [tailorResult, setTailorResult] = useState<TailorResumeResponse | null>(null);

  // CSV / ZIP Referral upload
  const [csvFile, setCsvFile] = useState<File | null>(null);

  // Outreach custom generator & inline draft editor
  const [outreachChannel, setOutreachChannel] = useState("founder_outreach");
  const [outreachRecName, setOutreachRecName] = useState("");
  const [outreachRecComp, setOutreachRecComp] = useState("Sarvam AI");
  const [editingDraftId, setEditingDraftId] = useState<string | null>(null);
  const [editDraftRecName, setEditDraftRecName] = useState("");
  const [editDraftRecComp, setEditDraftRecComp] = useState("");
  const [editDraftSubject, setEditDraftSubject] = useState("");
  const [editDraftBody, setEditDraftBody] = useState("");

  // Community post form
  const [commTitle, setCommTitle] = useState("");
  const [commCompany, setCommCompany] = useState("");
  const [commLoc, setCommLoc] = useState("Bengaluru");
  const [commUrl, setCommUrl] = useState("");
  const [commNotes, setCommNotes] = useState("");
  const [optInShare, setOptInShare] = useState(false);

  // Admin scam audit tester
  const [testTitle, setTestTitle] = useState("Python Backend Intern");
  const [testCompany, setTestCompany] = useState("Example Labs");
  const [testUrl, setTestUrl] = useState("https://example.org/apply");
  const [testDesc, setTestDesc] = useState("Pay Rs 1000 refundable security deposit to get offer letter.");
  const [testResult, setTestResult] = useState<Record<string, unknown> | null>(null);

  // Notification Center & External Platform Tracker
  const [showNotifications, setShowNotifications] = useState(false);
  const [extAppUrl, setExtAppUrl] = useState("");
  const [extAppCompany, setExtAppCompany] = useState("");
  const [extAppRole, setExtAppRole] = useState("");
  const [extAppPlatform, setExtAppPlatform] = useState("Auto-Detect");
  const [extAppStage, setExtAppStage] = useState("Applied");
  const [extRemindDays, setExtRemindDays] = useState("5");
  const [imapConfigured, setImapConfigured] = useState(false);
  const [emailSender, setEmailSender] = useState("");
  const [emailSubject, setEmailSubject] = useState("");
  const [emailBody, setEmailBody] = useState("");
  const [privacyStatus, setPrivacyStatus] = useState<PrivacySecurityStatus | null>(null);
  const [interviewPrep, setInterviewPrep] = useState<InterviewPrepResponse | null>(null);
  const [editingProjectIdx, setEditingProjectIdx] = useState<number | null>(null);

  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
  }, [dark]);

  useEffect(() => {
    const cachedFilters = getSessionCache<{ cityFilter: string; platformFilter: string }>("filters");
    if (cachedFilters) {
      setCityFilter(cachedFilters.cityFilter);
      setPlatformFilter(cachedFilters.platformFilter);
    }
  }, []);

  useEffect(() => {
    setSessionCache("filters", { cityFilter, platformFilter });
  }, [cityFilter, platformFilter]);

  useEffect(() => {
    if (typeof window === "undefined") return;
    const sp = new URLSearchParams(window.location.search);
    const tUrl = sp.get("track_url");
    if (tUrl) {
      setExtAppUrl(tUrl);
      const tTitle = sp.get("track_title") || "";
      if (tTitle) setExtAppRole(tTitle.split("|")[0].split("-")[0].trim());
      setActiveNav("tracker");
      setBanner({
        type: "ok",
        text: "Captured external job link! Confirm platform/stage and click 'Log Applied Today + Reminder'.",
      });
    }
  }, []);

  useEffect(() => {
    const token = getAuthToken();
    if (!token) {
      setAuthChecked(true);
      return;
    }
    fetchCurrentStudent()
      .then((student) => {
        setAuthStudent(student);
        setUploadConsent(student.dpdp_consent_given);
      })
      .catch(() => {
        setAuthToken(null);
        setAuthStudent(null);
      })
      .finally(() => setAuthChecked(true));
  }, []);

  function handleSignOut() {
    setAuthToken(null);
    clearEphemeralClientCache();
    setAuthStudent(null);
    setResumes([]);
    setMatches([]);
    setReferrals([]);
    setReferralSummary(null);
    setDrafts([]);
    setApplications([]);
    setPrivacyStatus(null);
    setSelectedResumeId("");
    setBanner(null);
  }

  async function handleAuthSubmit(e: React.FormEvent) {
    e.preventDefault();
    setAuthError(null);
    if (authMode === "register" && !dpdpConsent) {
      setAuthError("Please review and accept the DPDP Act 2023 processing notice before creating an account.");
      return;
    }
    setAuthBusy(true);
    try {
      const session =
        authMode === "register"
          ? await registerAccount({
              full_name: authName.trim(),
              email: authEmail.trim(),
              password: authPassword,
              college: authCollege.trim() || "PDPM IIITDM Jabalpur",
              branch: authBranch.trim() || "CSE",
              graduation_year: Number(authGradYear) || 2027,
              dpdp_consent_given: dpdpConsent,
            })
          : await loginAccount({ email: authEmail.trim(), password: authPassword });
      setAuthToken(session.access_token);
      setAuthStudent(session.student);
      setUploadConsent(session.student.dpdp_consent_given);
    } catch (err) {
      setAuthError(err instanceof Error ? err.message : "Authentication failed");
    } finally {
      setAuthBusy(false);
    }
  }

  async function handleDemoLogin() {
    setAuthError(null);
    if (!dpdpConsent) {
      setAuthError("Please check the DPDP Act 2023 notice & consent box before starting the synthetic demo session.");
      return;
    }
    setAuthBusy(true);
    try {
      const session = await startDemoSession(dpdpConsent);
      setAuthToken(session.access_token);
      setAuthStudent(session.student);
      setUploadConsent(session.student.dpdp_consent_given);
    } catch (err) {
      setAuthError(err instanceof Error ? err.message : "Could not start demo session");
    } finally {
      setAuthBusy(false);
    }
  }

  async function refreshAll(overrideResumeId?: string) {
    if (!getAuthToken()) return;
    try {
      const rList = await listResumes();
      setResumes(rList);
      const effectiveResume =
        rList.find((x) => x.id === (overrideResumeId || selectedResumeId)) || rList[0] || null;
      if (effectiveResume && effectiveResume.id !== selectedResumeId) {
        setSelectedResumeId(effectiveResume.id);
      }
      const studentId = effectiveResume?.student_id;

      const [h, j, m, st, rf, rsum, dr, ap, cp, ca, ar, es, priv] = await Promise.all([
        fetchHealth(),
        listJobs({
          city: cityFilter,
          verification_status: statusFilter,
          hide_suspicious: hideSuspicious,
          search: searchQuery || undefined,
        }),
        listMatches(effectiveResume?.id),
        listStartups(cityFilter),
        listReferrals({
          student_id: studentId,
          category: refCategoryFilter,
          company: refCompanyFilter || undefined,
          q: refSearchQuery || undefined,
          only_matched_jobs: refOnlyOpenJobs,
          limit: 120,
        }),
        fetchReferralSummary(studentId),
        listOutreachDrafts(),
        listApplications(studentId),
        listCommunityPosts(),
        fetchCommunityAnalytics(),
        listAgentRuns(),
        fetchEmailSyncStatus().catch(() => ({ imap_configured: false, imap_host: "imap.gmail.com", read_only: true })),
        fetchPrivacyStatus().catch(() => null),
      ]);
      setHealth(h);
      setJobs(j);
      setMatches(m);
      setStartups(st);
      setReferrals(rf);
      setReferralSummary(rsum);
      setDrafts(dr);
      setApplications(ap);
      setCommunityPosts(cp);
      setCommunityAnalytics(ca);
      setRuns(ar);
      setImapConfigured(es.imap_configured);
      setPrivacyStatus(priv);
    } catch (e) {
      setBanner({
        type: "err",
        text: e instanceof Error ? e.message : "Backend API unreachable on port 8000",
      });
    }
  }

  useEffect(() => {
    if (authStudent) {
      refreshAll();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [authStudent, cityFilter, statusFilter, hideSuspicious, selectedResumeId, refCategoryFilter, refCompanyFilter, refOnlyOpenJobs]);

  const activeResume = resumes.find((r) => r.id === selectedResumeId) || resumes[0] || null;
  const matchByJobId = new Map(matches.map((m) => [m.job_id, m]));
  const appByJobId = new Map<string, ApplicationRecord>();
  for (const ap of applications) {
    if (ap.job_id) appByJobId.set(ap.job_id, ap);
  }
  const warmConnsByCompany = new Map<string, number>();
  for (const tc of referralSummary?.top_companies || []) {
    warmConnsByCompany.set(tc.company.toLowerCase(), tc.connections);
  }
  function getWarmConnectionCount(companyName: string): number {
    const low = companyName.toLowerCase();
    let best = warmConnsByCompany.get(low) || 0;
    if (best > 0) return best;
    for (const [compLow, cnt] of warmConnsByCompany.entries()) {
      if (compLow.length >= 4 && (low.includes(compLow) || compLow.includes(low))) {
        best = Math.max(best, cnt);
      }
    }
    return best;
  }

  const filteredJobs = jobs.filter((job) => {
    if (platformFilter !== "All" && job.source_platform !== platformFilter) return false;
    if (employmentFilter !== "All" && job.employment_type !== employmentFilter) return false;
    if (onlyWarmJobs && getWarmConnectionCount(job.company_name) === 0) return false;
    if (onlySalaryDisclosed && !(job.stipend_text && job.stipend_text.trim())) return false;
    if (onlyOssRepo && !job.description_text.includes("OSS Repo:") && !(job.eligibility_criteria || "").includes("OSS Repo")) return false;
    return true;
  });

  async function runAction(label: string, fn: () => Promise<string | void>) {
    setBusy(label);
    setBanner(null);
    try {
      const overrideId = await fn();
      await refreshAll(typeof overrideId === "string" ? overrideId : undefined);
    } catch (e) {
      setBanner({ type: "err", text: e instanceof Error ? e.message : "Operation failed" });
    } finally {
      setBusy(null);
    }
  }

  async function handleFullWorkflow() {
    await runAction("Running 12-Step Autonomous Discovery, Verification, Matching & Draft Pipeline...", async () => {
      let resumeId = activeResume?.id;
      if (!resumeId) {
        const seeded = await seedDemoResume();
        resumeId = seeded.id;
      }
      const res = await runFullWorkflow(resumeId);
      setBanner({
        type: "ok",
        text: `12-Step Workflow complete: ${res.jobs_discovered} jobs discovered, ${res.matches_computed} ranked matches (top alignment ${res.top_match_score}%), ${res.drafts_pending_approval} drafts queued for review.`,
      });
      setActiveNav("jobs");
    });
  }

  async function handleUploadResume(e: React.FormEvent) {
    e.preventDefault();
    if (!uploadFile) {
      setBanner({ type: "err", text: "Choose a PDF, DOCX, or TXT file first." });
      return;
    }
    if (!uploadConsent) {
      setBanner({ type: "err", text: "Accept the DPDP data processing consent checkbox before uploading your resume." });
      return;
    }
    await runAction("Uploading & parsing resume on backend...", async () => {
      const fd = new FormData();
      fd.append("file", uploadFile);
      fd.append("dpdp_consent", uploadConsent ? "true" : "false");
      if (uploadName.trim()) fd.append("student_name", uploadName.trim());
      if (uploadCollege.trim()) fd.append("college", uploadCollege.trim());
      if (uploadGradYear.trim()) fd.append("graduation_year", uploadGradYear.trim());
      if (uploadLocations.trim()) fd.append("preferred_locations", uploadLocations.trim());
      const rec = await uploadResumeFile(fd);
      setUploadFile(null);
      if (resumeInputRef.current) resumeInputRef.current.value = "";
      setSelectedResumeId(rec.id);
      const skillsCount =
        rec.structured_profile.programming_languages.length +
        rec.structured_profile.frameworks_and_tools.length;
      setBanner({
        type: "ok",
        text: `Backend parsed ${rec.filename} (${rec.file_type.toUpperCase()}) for ${rec.structured_profile.full_name || "Candidate"}: ${skillsCount} skills extracted & matches computed.`,
      });
      return rec.id;
    });
  }

  async function handleImportCsv(e: React.FormEvent) {
    e.preventDefault();
    if (!csvFile) {
      setBanner({ type: "err", text: "Select your LinkedIn Connections.csv or Data Export .zip first." });
      return;
    }
    await runAction("Importing LinkedIn network & ranking referral paths...", async () => {
      const fd = new FormData();
      fd.append("file", csvFile);
      if (csvFile.name.toLowerCase().endsWith(".zip")) {
        const res = await importUploadedLinkedInZip(fd);
        setSelectedResumeId(res.resume_id);
        setCsvFile(null);
        setBanner({
          type: "ok",
          text: `Imported ${res.full_name}: ${res.connections_imported} LinkedIn connections & ${res.applications_imported} applications.`,
        });
      } else {
        if (activeResume?.student_id) fd.append("student_id", activeResume.student_id);
        const res = await importReferralsCsv(fd);
        setCsvFile(null);
        setBanner({ type: "ok", text: `Imported & ranked ${res.length} connection referral paths.` });
      }
    });
  }

  async function handleFindReferralsByLink(overrideUrl?: string, overrideCompany?: string, overrideRole?: string) {
    const urlVal = (overrideUrl ?? refLinkUrl).trim();
    const compVal = (overrideCompany ?? refLinkCompany).trim();
    const roleVal = (overrideRole ?? refLinkRole).trim();
    if (!urlVal && !compVal) {
      setBanner({ type: "err", text: "Paste a job link (LinkedIn, Greenhouse, Lever, Instahyre, Internshala) or enter a company name." });
      return;
    }
    await runAction("Finding likely referral contacts & LinkedIn People Search links...", async () => {
      const res = await findReferralsByLink({
        job_url: urlVal,
        company_name: compVal || undefined,
        role_title: roleVal || undefined,
        student_id: activeResume?.student_id,
        include_shared_network: refLinkShared,
      });
      setRefLinkResult(res);
      setBanner({
        type: "ok",
        text: `Resolved ${res.resolved_company}${res.resolved_role ? ` (${res.resolved_role})` : ""}: found ${res.total_network_matches} network contacts + ${res.linkedin_search_links.length} targeted LinkedIn People searches.`,
      });
    });
  }

  const verifiedCount = jobs.filter((j) => j.verification_status === "Verified").length;
  const dueRemindersCount = applications.filter((a) => a.follow_up_due).length;

  if (!authChecked) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-950 text-xs text-slate-400">
        Verifying your CampusHire AI session...
      </div>
    );
  }

  if (!authStudent) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-100 p-4 dark:bg-slate-950">
        <div className="w-full max-w-md space-y-5 rounded-2xl border border-slate-200 bg-white p-6 shadow-xl dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2.5">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-600 text-white shadow">
                <Lock className="h-5 w-5" />
              </div>
              <div>
                <h1 className="text-lg font-bold tracking-tight">CampusHire AI</h1>
                <p className="text-[11px] text-slate-500">Isolated Student Vault · Zero AI Model Training</p>
              </div>
            </div>
            <button
              type="button"
              onClick={() => setDark((d) => !d)}
              aria-label="Toggle theme"
              className="rounded-lg border border-slate-300 p-1.5 hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
            >
              {dark ? <Sun className="h-4 w-4 text-amber-400" /> : <Moon className="h-4 w-4 text-slate-700" />}
            </button>
          </div>

          <div className="grid grid-cols-2 gap-2 rounded-lg bg-slate-100 p-1 text-xs font-semibold dark:bg-slate-950">
            <button
              type="button"
              onClick={() => { setAuthMode("login"); setAuthError(null); }}
              className={`rounded-md py-1.5 transition ${authMode === "login" ? "bg-indigo-600 text-white" : "text-slate-600 dark:text-slate-400"}`}
            >
              Sign In
            </button>
            <button
              type="button"
              onClick={() => { setAuthMode("register"); setAuthError(null); }}
              className={`rounded-md py-1.5 transition ${authMode === "register" ? "bg-indigo-600 text-white" : "text-slate-600 dark:text-slate-400"}`}
            >
              Create Account
            </button>
          </div>

          {authError && (
            <div className="rounded-lg border border-rose-500/40 bg-rose-500/10 px-3 py-2 text-xs text-rose-500">
              {authError}
            </div>
          )}

          <form onSubmit={handleAuthSubmit} className="space-y-3 text-xs">
            {authMode === "register" && (
              <>
                <input
                  required
                  value={authName}
                  onChange={(e) => setAuthName(e.target.value)}
                  placeholder="Full Name"
                  className="w-full rounded-lg border border-slate-300 bg-slate-50 px-3 py-2 dark:border-slate-700 dark:bg-slate-950"
                />
                <div className="grid grid-cols-3 gap-2">
                  <input
                    value={authCollege}
                    onChange={(e) => setAuthCollege(e.target.value)}
                    placeholder="Institution"
                    className="col-span-2 rounded-lg border border-slate-300 bg-slate-50 px-3 py-2 dark:border-slate-700 dark:bg-slate-950"
                  />
                  <input
                    value={authGradYear}
                    onChange={(e) => setAuthGradYear(e.target.value)}
                    placeholder="Grad Year"
                    className="rounded-lg border border-slate-300 bg-slate-50 px-3 py-2 dark:border-slate-700 dark:bg-slate-950"
                  />
                </div>
                <input
                  value={authBranch}
                  onChange={(e) => setAuthBranch(e.target.value)}
                  placeholder="Branch (e.g., CSE)"
                  className="w-full rounded-lg border border-slate-300 bg-slate-50 px-3 py-2 dark:border-slate-700 dark:bg-slate-950"
                />
              </>
            )}

            <input
              required
              type="email"
              value={authEmail}
              onChange={(e) => setAuthEmail(e.target.value)}
              placeholder="Student Email (e.g. aarav@example.edu)"
              className="w-full rounded-lg border border-slate-300 bg-slate-50 px-3 py-2 dark:border-slate-700 dark:bg-slate-950"
            />
            <input
              required
              minLength={6}
              type="password"
              value={authPassword}
              onChange={(e) => setAuthPassword(e.target.value)}
              placeholder="Password (min 6 characters)"
              className="w-full rounded-lg border border-slate-300 bg-slate-50 px-3 py-2 dark:border-slate-700 dark:bg-slate-950"
            />

            <label className="flex items-start gap-2.5 rounded-lg border border-emerald-500/30 bg-emerald-500/5 p-3 text-[11px] leading-relaxed text-slate-600 dark:text-slate-300">
              <input
                type="checkbox"
                checked={dpdpConsent}
                onChange={(e) => setDpdpConsent(e.target.checked)}
                className="mt-0.5 rounded"
              />
              <span>
                <strong>DPDP Act 2023 Processing Consent:</strong> I consent to CampusHire AI processing my resume, uploaded LinkedIn CSV/ZIP, and application records solely for personalized role matching and outreach drafting. Data is encrypted at rest, never used for AI model training, and permanently erasable anytime via <em>Delete My Data & Account</em>.
              </span>
            </label>

            <button
              type="submit"
              disabled={authBusy}
              className="w-full rounded-lg bg-indigo-600 px-4 py-2.5 text-xs font-semibold text-white shadow hover:bg-indigo-500 disabled:opacity-50"
            >
              {authBusy ? "Authenticating..." : authMode === "register" ? "Create Account & Sign In" : "Sign In"}
            </button>
          </form>

          <div className="border-t border-slate-200 pt-4 dark:border-slate-800">
            <button
              type="button"
              onClick={handleDemoLogin}
              disabled={authBusy}
              className="flex w-full items-center justify-center gap-2 rounded-lg border border-slate-300 bg-slate-50 px-4 py-2 text-xs font-semibold hover:bg-slate-100 disabled:opacity-50 dark:border-slate-700 dark:bg-slate-950 dark:hover:bg-slate-800"
            >
              <GraduationCap className="h-4 w-4 text-indigo-500" />
              Try Synthetic Demo Session (Aarav Sharma)
            </button>
            <p className="mt-2 text-center text-[10px] text-slate-400">
              Demo uses synthetic student fixtures only — zero real student PII.
            </p>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="flex min-h-screen">
      {/* Sidebar */}
      <aside className="hidden w-64 shrink-0 border-r border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900 md:flex md:flex-col">
        <div className="mb-6 flex items-center gap-2.5 px-2">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-600 text-white shadow">
            <Sparkles className="h-5 w-5" />
          </div>
          <div>
            <div className="text-sm font-bold tracking-tight">CampusHire AI</div>
            <div className="text-[11px] text-slate-500 dark:text-slate-400">IIITDM Jabalpur Platform</div>
          </div>
        </div>

        <nav className="flex-1 space-y-1">
          {NAV_ITEMS.map((item) => {
            const active = activeNav === item.key;
            return (
              <button
                key={item.key}
                onClick={() => setActiveNav(item.key)}
                className={`flex w-full items-center justify-between rounded-lg px-3 py-2 text-left text-xs font-medium transition ${
                  active
                    ? "bg-indigo-600 text-white shadow-sm"
                    : "text-slate-700 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
                }`}
              >
                <span className="flex items-center gap-2.5">
                  {item.icon}
                  <span>{item.label}</span>
                </span>
                <span
                  className={`rounded px-1.5 py-0.5 text-[10px] ${
                    active ? "bg-white/20 text-white" : "bg-emerald-500/15 text-emerald-600 dark:text-emerald-400"
                  }`}
                >
                  {item.phase}
                </span>
              </button>
            );
          })}
        </nav>

        <div className="mt-4 rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs dark:border-slate-800 dark:bg-slate-950">
          <div className="flex items-center justify-between">
            <span className="font-medium">FastAPI Backend</span>
            <span className={`font-semibold ${health?.status === "ok" ? "text-emerald-500" : "text-rose-500"}`}>
              ● {health?.status === "ok" ? "Online" : "Offline"}
            </span>
          </div>
          <div className="mt-1 truncate text-[11px] text-slate-500">{health?.embedding_provider || "Checking..."}</div>
        </div>
      </aside>

      {/* Main Content */}
      <main className="flex-1 overflow-y-auto p-4 md:p-8">
        <header className="mb-6 flex flex-wrap items-center justify-between gap-4 border-b border-slate-200 pb-4 dark:border-slate-800">
          <div>
            <h1 className="text-xl font-bold tracking-tight md:text-2xl">
              {NAV_ITEMS.find((n) => n.key === activeNav)?.label}
            </h1>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Autonomous discovery, verification, semantic matching & human-approved outreach for Indian tech hubs
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {resumes.length > 0 && (
              <select
                value={activeResume?.id || ""}
                onChange={(e) => setSelectedResumeId(e.target.value)}
                className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-semibold dark:border-slate-700 dark:bg-slate-900"
              >
                {resumes.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.structured_profile.full_name || r.filename} ({r.structured_profile.graduation_year ?? "Student"})
                  </option>
                ))}
              </select>
            )}
            <span className="hidden items-center gap-1 rounded-lg border border-slate-300 bg-slate-50 px-2.5 py-1.5 text-[11px] font-medium text-slate-700 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-300 sm:inline-flex">
              {authStudent.full_name}
            </span>
            <button
              onClick={() =>
                runAction("Loading synthetic demo profile (Aarav Sharma)...", async () => {
                  const rec = await seedDemoResume();
                  setSelectedResumeId(rec.id);
                  setBanner({ type: "ok", text: `Loaded ${rec.structured_profile.full_name} (Synthetic Demo · Class of 2027)` });
                })
              }
              disabled={Boolean(busy)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold hover:bg-slate-100 disabled:opacity-50 dark:border-slate-700 dark:bg-slate-900 dark:hover:bg-slate-800"
            >
              <GraduationCap className="h-3.5 w-3.5 text-indigo-500" />
              Seed Demo Profile
            </button>
            <button
              onClick={handleSignOut}
              title="Sign out & clear ephemeral session cache"
              className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs font-medium hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
            >
              <LogOut className="h-3.5 w-3.5" />
              Sign Out
            </button>
            <button
              onClick={handleFullWorkflow}
              disabled={Boolean(busy)}
              className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white shadow hover:bg-indigo-500 disabled:opacity-50"
            >
              <Play className="h-3.5 w-3.5" />
              Run 12-Step Pipeline
            </button>
            <button
              onClick={() => setActiveNav("admin")}
              title="Server AES/HMAC Encryption at Rest • Zero AI Model Training • Ephemeral Client Cache"
              className="hidden items-center gap-1 rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-1.5 text-[11px] font-medium text-emerald-600 hover:bg-emerald-500/20 dark:text-emerald-400 sm:inline-flex"
            >
              <ShieldCheck className="h-3.5 w-3.5" />
              Encrypted · No AI Training
            </button>
            <div className="relative">
              <button
                onClick={() => setShowNotifications((s) => !s)}
                aria-label="Follow-up Reminders"
                className="relative rounded-lg border border-slate-300 p-1.5 hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
              >
                <Bell className="h-4 w-4 text-slate-700 dark:text-slate-200" />
                {dueRemindersCount > 0 && (
                  <span className="absolute -right-1 -top-1 flex h-4 min-w-[16px] items-center justify-center rounded-full bg-amber-500 px-1 text-[10px] font-bold text-white">
                    {dueRemindersCount}
                  </span>
                )}
              </button>
              {showNotifications && (
                <div className="absolute right-0 z-50 mt-2 w-80 rounded-xl border border-slate-200 bg-white p-3 text-xs shadow-xl dark:border-slate-700 dark:bg-slate-900">
                  <div className="mb-2 flex items-center justify-between border-b border-slate-200 pb-2 font-semibold dark:border-slate-800">
                    <span>Follow-Up Reminders ({dueRemindersCount} due)</span>
                    <button onClick={() => setShowNotifications(false)} className="text-slate-400 hover:text-slate-200">
                      <X className="h-3.5 w-3.5" />
                    </button>
                  </div>
                  <div className="max-h-64 space-y-2 overflow-y-auto">
                    {applications.filter((a) => a.follow_up_date && a.status !== "Offer" && a.status !== "Rejected").slice(0, 8).map((a) => (
                      <div key={a.id} className="rounded-lg border border-slate-200 bg-slate-50 p-2 dark:border-slate-800 dark:bg-slate-950">
                        <div className="flex items-center justify-between gap-1 font-semibold">
                          <span className="truncate">{a.company_name}</span>
                          <span className={a.follow_up_due ? "text-amber-500" : "text-slate-400"}>
                            {a.days_until_follow_up !== null
                              ? a.days_until_follow_up < 0
                                ? `${Math.abs(a.days_until_follow_up)}d overdue`
                                : a.days_until_follow_up === 0
                                ? "Due today"
                                : `In ${a.days_until_follow_up}d`
                              : a.follow_up_date}
                          </span>
                        </div>
                        <div className="truncate text-[11px] text-slate-500">{a.role_title} · {a.process_stage}</div>
                        <div className="mt-1.5 flex gap-2">
                          <button
                            onClick={() => {
                              setShowNotifications(false);
                              runAction(`Drafting follow-up for ${a.company_name}...`, async () => {
                                await generateOutreachDraft({
                                  resume_id: activeResume?.id,
                                  channel: "follow_up",
                                  job_id: a.job_id || undefined,
                                  recipient_name: a.recruiter_contact || "Hiring Team",
                                  recipient_company: a.company_name,
                                });
                                setActiveNav("outreach");
                              });
                            }}
                            className="rounded bg-indigo-600 px-2 py-0.5 text-[10px] font-semibold text-white"
                          >
                            Draft Follow-Up
                          </button>
                          <button
                            onClick={() => {
                              setShowNotifications(false);
                              setActiveNav("tracker");
                            }}
                            className="text-[10px] text-indigo-500 hover:underline"
                          >
                            Open Tracker
                          </button>
                        </div>
                      </div>
                    ))}
                    {applications.filter((a) => a.follow_up_date).length === 0 && (
                      <div className="py-4 text-center text-slate-500">No reminders scheduled yet. Apply to any role to set a 5-day follow-up reminder.</div>
                    )}
                  </div>
                </div>
              )}
            </div>
            <button
              onClick={() => setDark((d) => !d)}
              aria-label="Toggle theme"
              className="rounded-lg border border-slate-300 p-1.5 hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
            >
              {dark ? <Sun className="h-4 w-4 text-amber-400" /> : <Moon className="h-4 w-4 text-slate-700" />}
            </button>
          </div>
        </header>

        {/* Mobile Nav */}
        <div className="mb-4 flex gap-1.5 overflow-x-auto pb-2 md:hidden">
          {NAV_ITEMS.map((item) => (
            <button
              key={item.key}
              onClick={() => setActiveNav(item.key)}
              className={`shrink-0 rounded-md px-2.5 py-1.5 text-xs font-medium ${
                activeNav === item.key ? "bg-indigo-600 text-white" : "bg-white dark:bg-slate-900"
              }`}
            >
              {item.label}
            </button>
          ))}
        </div>

        {busy && (
          <div className="mb-4 flex items-center gap-2 rounded-lg border border-indigo-500/30 bg-indigo-500/10 px-4 py-2.5 text-xs font-medium text-indigo-600 dark:text-indigo-300">
            <RefreshCw className="h-4 w-4 animate-spin" />
            {busy}
          </div>
        )}

        {banner && (
          <div
            className={`mb-4 flex items-center justify-between rounded-lg border px-4 py-2.5 text-xs font-medium ${
              banner.type === "ok"
                ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300"
                : "border-rose-500/30 bg-rose-500/10 text-rose-700 dark:text-rose-300"
            }`}
          >
            <span>{banner.text}</span>
            <button onClick={() => setBanner(null)} className="ml-4 opacity-70 hover:opacity-100">
              Dismiss
            </button>
          </div>
        )}

        {/* 1. OVERVIEW DASHBOARD */}
        {activeNav === "overview" && (
          <div className="space-y-6">
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <StatCard title="Verified Roles" value={verifiedCount} subtitle={`${jobs.length} total discovered`} icon={<ShieldCheck className="h-5 w-5 text-emerald-500" />} />
              <StatCard title="Ranked Matches" value={matches.length} subtitle={matches[0] ? `Top alignment: ${matches[0].total_score}%` : "Run pipeline to score"} icon={<Sparkles className="h-5 w-5 text-indigo-500" />} />
              <StatCard title="Pending Drafts" value={drafts.filter((d) => d.approval_status === "pending_review").length} subtitle="Require explicit approval" icon={<Send className="h-5 w-5 text-sky-500" />} />
              <StatCard title="Follow-Ups Due" value={dueRemindersCount} subtitle={`${applications.length} tracked apps`} icon={<ClipboardList className="h-5 w-5 text-amber-500" />} />
            </div>

            <div className="grid gap-6 lg:grid-cols-2">
              <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
                <div className="mb-3 flex items-center justify-between">
                  <h2 className="text-sm font-semibold">Top Matched Opportunities</h2>
                  <button onClick={() => setActiveNav("jobs")} className="text-xs text-indigo-500 hover:underline">
                    Explore All →
                  </button>
                </div>
                {matches.length > 0 ? (
                  <div className="space-y-2.5">
                    {matches.slice(0, 4).map((m) => (
                      <div key={m.id} className="flex items-center justify-between rounded-lg border border-slate-100 bg-slate-50 px-3 py-2 text-xs dark:border-slate-800 dark:bg-slate-950">
                        <div>
                          <div className="font-semibold">{m.job?.title || "Role"}</div>
                          <div className="text-[11px] text-slate-500">
                            {m.job?.company_name} • {m.job?.location} • Priority: {m.priority}
                          </div>
                        </div>
                        <span className="rounded-full bg-indigo-600 px-2.5 py-0.5 text-[11px] font-bold text-white">
                          {m.total_score}%
                        </span>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="py-6 text-center text-xs text-slate-500">
                    Click <strong>Run 12-Step Pipeline</strong> above to load the synthetic demo profile, discover verified roles, and compute scores.
                  </p>
                )}
              </div>

              <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
                <div className="mb-3 flex items-center justify-between">
                  <h2 className="text-sm font-semibold">Multi-Agent Audit Trail</h2>
                  <button onClick={() => setActiveNav("admin")} className="text-xs text-indigo-500 hover:underline">
                    Inspect Logs →
                  </button>
                </div>
                <div className="space-y-2">
                  {runs.slice(0, 5).map((r) => (
                    <div key={r.id} className="flex items-center justify-between rounded-lg border border-slate-100 bg-slate-50 px-3 py-2 text-xs dark:border-slate-800 dark:bg-slate-950">
                      <div>
                        <span className="font-semibold text-indigo-500">{r.agent_name}</span>
                        <div className="text-[11px] text-slate-500">{r.summary}</div>
                      </div>
                      <span className="text-[11px] text-slate-400">{r.duration_ms}ms</span>
                    </div>
                  ))}
                  {runs.length === 0 && <p className="py-6 text-center text-xs text-slate-500">No agent runs yet.</p>}
                </div>
              </div>
            </div>
          </div>
        )}

        {/* 2. MY RESUME (PHASE 1) */}
        {activeNav === "resume" && (
          <div className="grid gap-6 lg:grid-cols-3">
            <form onSubmit={handleUploadResume} className="space-y-3 rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
              <h2 className="flex items-center gap-2 text-sm font-semibold">
                <Upload className="h-4 w-4 text-indigo-500" />
                Upload Resume (PDF / DOCX)
              </h2>
              <input ref={resumeInputRef} type="file" accept=".pdf,.docx,.txt,.md" onChange={(e) => setUploadFile(e.target.files?.[0] || null)} className="w-full rounded-lg border border-slate-300 bg-slate-50 p-2 text-xs dark:border-slate-700 dark:bg-slate-950" />
              <input value={uploadName} onChange={(e) => setUploadName(e.target.value)} placeholder="Full name override (optional)" className="w-full rounded-lg border border-slate-300 bg-slate-50 px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-950" />
              <div className="grid grid-cols-2 gap-2">
                <input value={uploadCollege} onChange={(e) => setUploadCollege(e.target.value)} placeholder="Institution" className="w-full rounded-lg border border-slate-300 bg-slate-50 px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-950" />
                <input value={uploadGradYear} onChange={(e) => setUploadGradYear(e.target.value)} placeholder="Grad Year" className="w-full rounded-lg border border-slate-300 bg-slate-50 px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-950" />
              </div>
              <input value={uploadLocations} onChange={(e) => setUploadLocations(e.target.value)} placeholder="Preferred Cities" className="w-full rounded-lg border border-slate-300 bg-slate-50 px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-950" />
              <label className="flex items-start gap-2 rounded-lg border border-slate-200 bg-slate-50 p-2 text-[11px] text-slate-600 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-300">
                <input
                  type="checkbox"
                  checked={uploadConsent}
                  onChange={(e) => setUploadConsent(e.target.checked)}
                  className="mt-0.5 rounded"
                />
                <span>DPDP Consent: Encrypt resume at rest, inference-only (max 5 MB, erasable anytime).</span>
              </label>
              <button type="submit" disabled={Boolean(busy)} className="w-full rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-500 disabled:opacity-50">
                Parse & Generate Semantic Embedding
              </button>
            </form>

            <div className="lg:col-span-2">
              {activeResume ? (
                <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
                  <div className="flex flex-wrap items-start justify-between border-b border-slate-200 pb-3 dark:border-slate-800">
                    <div>
                      <h2 className="text-base font-bold">{activeResume.structured_profile.full_name}</h2>
                      <p className="text-xs text-slate-500">
                        {activeResume.structured_profile.institution} • {activeResume.structured_profile.degree} {activeResume.structured_profile.branch} • Class of {activeResume.structured_profile.graduation_year ?? "Unlisted"}
                      </p>
                    </div>
                    <div className="text-right text-[11px] text-slate-400">
                      <div>CGPA: {activeResume.structured_profile.cgpa || "Not stated (zero fabrication)"}</div>
                      <div>Vector: {activeResume.embedding_dimension}-dim ({activeResume.file_type.toUpperCase()})</div>
                      <button
                        onClick={() => setActiveNav("jobs")}
                        className="mt-1.5 inline-flex items-center gap-1 rounded-md bg-indigo-600 px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-indigo-500"
                      >
                        View Matched Jobs ({matches.length}) →
                      </button>
                    </div>
                  </div>
                  <SkillGroup title="Languages" items={activeResume.structured_profile.programming_languages} />
                  <SkillGroup title="Frameworks & Databases" items={activeResume.structured_profile.frameworks_and_tools} />
                  <SkillGroup title="Core CS & AI Concepts" items={activeResume.structured_profile.domains_and_concepts} />
                  <SkillGroup title="Preferred Cities" items={activeResume.structured_profile.preferred_locations} />
                  <SkillGroup title="Inferred Target Roles" items={activeResume.structured_profile.target_roles} />
                  <div>
                    <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-400">Extracted Projects</h3>
                    <div className="space-y-2">
                      {activeResume.structured_profile.projects.map((p, i) => (
                        <div key={i} className="rounded-lg border border-slate-200 p-3 text-xs dark:border-slate-800">
                          <div className="font-semibold">{p.title}</div>
                          <div className="mt-1 text-slate-500 dark:text-slate-400">{p.description}</div>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              ) : (
                <div className="rounded-xl border border-dashed border-slate-300 p-10 text-center text-xs text-slate-500 dark:border-slate-700">
                  Seed the synthetic demo profile or upload a PDF/DOCX resume (max 5 MB).
                </div>
              )}

              {/* Deep-Context ATS Resume Tailor */}
              <div className="mt-6 space-y-4 rounded-xl border border-indigo-500/30 bg-white p-5 dark:border-indigo-500/30 dark:bg-slate-900">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h2 className="flex items-center gap-2 text-sm font-bold">
                      <Sparkles className="h-4 w-4 text-indigo-500" />
                      Deep-Context ATS Resume Tailor (Skills + Semantic JD Alignment)
                    </h2>
                    <p className="text-[11px] text-slate-500">
                      Tailors your verified summary, skill ordering, and project bullets for a specific role—and exports a clean single-column ATS DOCX/PDF (zero fabricated skills).
                    </p>
                  </div>
                  {tailorResult && (
                    <span className="rounded-full bg-emerald-500/15 px-2.5 py-1 text-[11px] font-semibold text-emerald-500">
                      {tailorResult.compute_device.label}
                    </span>
                  )}
                </div>

                <div className="grid gap-2 md:grid-cols-3">
                  <select
                    value={tailorJobId}
                    onChange={(e) => setTailorJobId(e.target.value)}
                    className="rounded-lg border border-slate-300 bg-slate-50 px-2.5 py-2 text-xs md:col-span-2 dark:border-slate-700 dark:bg-slate-950"
                  >
                    <option value="">Select a tracked job (or paste custom JD below)...</option>
                    {jobs.slice(0, 80).map((j) => (
                      <option key={j.id} value={j.id}>
                        {j.company_name} — {j.title} ({j.location})
                      </option>
                    ))}
                  </select>
                  <button
                    type="button"
                    disabled={Boolean(busy) || !activeResume}
                    onClick={() =>
                      runAction("Tailoring ATS resume with deep JD context...", async () => {
                        const res = await tailorResumeForJob({
                          resume_id: activeResume?.id,
                          job_id: tailorJobId || undefined,
                          job_title: tailorCustomRole.trim() || undefined,
                          company_name: tailorCustomComp.trim() || undefined,
                          job_description: tailorCustomJd.trim() || undefined,
                        });
                        setTailorResult(res);
                        setBanner({
                          type: "ok",
                          text: `Tailored ATS resume for ${res.target_company} (${res.ats_score}% ATS score via ${res.compute_device.label}).`,
                        });
                      })
                    }
                    className="rounded-lg bg-indigo-600 px-3 py-2 text-xs font-semibold text-white hover:bg-indigo-500 disabled:opacity-50"
                  >
                    Tailor ATS Resume
                  </button>
                </div>

                <div className="grid gap-2 md:grid-cols-2">
                  <input
                    value={tailorCustomComp}
                    onChange={(e) => setTailorCustomComp(e.target.value)}
                    placeholder="Custom Company (optional if job selected)"
                    className="rounded-lg border border-slate-300 bg-slate-50 px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950"
                  />
                  <input
                    value={tailorCustomRole}
                    onChange={(e) => setTailorCustomRole(e.target.value)}
                    placeholder="Custom Role Title (optional if job selected)"
                    className="rounded-lg border border-slate-300 bg-slate-50 px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950"
                  />
                </div>
                <textarea
                  rows={3}
                  value={tailorCustomJd}
                  onChange={(e) => setTailorCustomJd(e.target.value)}
                  placeholder="Optional: paste any external Job Description (Workday / LinkedIn / Greenhouse) to extract exact ATS keywords..."
                  className="w-full rounded-lg border border-slate-300 bg-slate-50 px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-950"
                />

                {tailorResult && (
                  <div className="space-y-3 border-t border-slate-200 pt-3 text-xs dark:border-slate-800">
                    <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                      <div className="rounded-lg bg-indigo-500/10 p-2.5 text-center">
                        <div className="text-[10px] text-slate-400">ATS Score</div>
                        <div className="text-base font-bold text-indigo-500">{tailorResult.ats_score}%</div>
                      </div>
                      <div className="rounded-lg bg-emerald-500/10 p-2.5 text-center">
                        <div className="text-[10px] text-slate-400">Keyword Match</div>
                        <div className="text-base font-bold text-emerald-500">{tailorResult.keyword_match_score}%</div>
                      </div>
                      <div className="rounded-lg bg-sky-500/10 p-2.5 text-center">
                        <div className="text-[10px] text-slate-400">Deep Context</div>
                        <div className="text-base font-bold text-sky-500">{tailorResult.semantic_alignment_score}%</div>
                      </div>
                      <div className="rounded-lg bg-slate-500/10 p-2.5 text-center">
                        <div className="text-[10px] text-slate-400">ATS Structure</div>
                        <div className="text-base font-bold">{tailorResult.ats_format_score}%</div>
                      </div>
                    </div>

                    <div className="grid gap-3 md:grid-cols-2">
                      <div>
                        <div className="mb-1 text-[11px] font-semibold text-emerald-500">
                          Matched Verified Keywords ({tailorResult.matched_keywords.length})
                        </div>
                        <div className="flex flex-wrap gap-1">
                          {tailorResult.matched_keywords.map((kw) => (
                            <span key={kw} className="rounded bg-emerald-500/15 px-2 py-0.5 text-[10px] font-medium text-emerald-500">
                              {kw}
                            </span>
                          ))}
                        </div>
                      </div>
                      <div>
                        <div className="mb-1 text-[11px] font-semibold text-amber-500">
                          Missing JD Skills (Learn first — never fabricated)
                        </div>
                        <div className="flex flex-wrap gap-1">
                          {tailorResult.missing_keywords.length > 0 ? (
                            tailorResult.missing_keywords.map((kw) => (
                              <span key={kw} className="rounded bg-amber-500/15 px-2 py-0.5 text-[10px] text-amber-500">
                                {kw}
                              </span>
                            ))
                          ) : (
                            <span className="text-[11px] text-slate-400">All extracted JD keywords already present!</span>
                          )}
                        </div>
                      </div>
                    </div>

                    <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-slate-50 p-3 dark:bg-slate-950">
                      <span className="text-[11px] text-slate-400">{tailorResult.disclaimer}</span>
                      <div className="flex gap-2">
                        <button
                          type="button"
                          onClick={() => downloadTailoredResumeFile("docx", tailorResult.tailored_resume)}
                          className="rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-500"
                        >
                          Download ATS DOCX
                        </button>
                        <button
                          type="button"
                          onClick={() => downloadTailoredResumeFile("pdf", tailorResult.tailored_resume)}
                          className="rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-500"
                        >
                          Download ATS PDF
                        </button>
                      </div>
                    </div>

                    {/* Jake's Resume Standard Single-Column ATS Preview */}
                    <div className="space-y-3 rounded-lg border border-slate-200 bg-white p-5 text-slate-900 shadow-sm dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100">
                      <div className="border-b border-slate-300 pb-2 text-center dark:border-slate-700">
                        <div className="text-base font-bold tracking-wide uppercase">{tailorResult.tailored_resume.full_name}</div>
                        <div className="mt-0.5 text-[11px] text-slate-600 dark:text-slate-400">{tailorResult.tailored_resume.header_line}</div>
                      </div>

                      <div>
                        <div className="border-b border-slate-800 text-[11px] font-bold tracking-wider uppercase dark:border-slate-300">Education</div>
                        <p className="mt-1 text-xs">{tailorResult.tailored_resume.education}</p>
                      </div>

                      <div>
                        <div className="border-b border-slate-800 text-[11px] font-bold tracking-wider uppercase dark:border-slate-300">Summary</div>
                        <p className="mt-1 text-xs leading-relaxed">{tailorResult.tailored_resume.tailored_summary}</p>
                      </div>

                      <div>
                        <div className="border-b border-slate-800 text-[11px] font-bold tracking-wider uppercase dark:border-slate-300">Experience &amp; Projects (XYZ / KPI Impact)</div>
                        <div className="mt-2 space-y-2.5">
                          {tailorResult.tailored_resume.tailored_projects.map((rp, pIdx) => (
                            <div key={rp.title} className="text-xs">
                              <div className="flex flex-wrap items-center justify-between gap-2">
                                <div>
                                  <span className="font-bold">{rp.title}</span>
                                  {rp.technologies.length > 0 && (
                                    <span className="ml-1.5 italic text-slate-500 dark:text-slate-400">| {rp.technologies.join(", ")}</span>
                                  )}
                                </div>
                                <div className="flex flex-wrap items-center gap-1">
                                  <span className="rounded bg-indigo-500/15 px-1.5 py-0.5 text-[10px] font-semibold text-indigo-500">
                                    {rp.relevance_score}% JD Match
                                  </span>
                                  {rp.has_verified_kpi && rp.extracted_kpis && rp.extracted_kpis.length > 0 && (
                                    <span className="rounded bg-emerald-500/15 px-1.5 py-0.5 text-[10px] font-semibold text-emerald-500">
                                      KPIs: {rp.extracted_kpis.slice(0, 3).join(", ")}
                                    </span>
                                  )}
                                  <button
                                    type="button"
                                    onClick={() => setEditingProjectIdx(editingProjectIdx === pIdx ? null : pIdx)}
                                    className="rounded border border-slate-300 px-1.5 py-0.5 text-[10px] font-medium hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
                                  >
                                    {editingProjectIdx === pIdx ? "Done" : "Edit KPIs"}
                                  </button>
                                </div>
                              </div>
                              {editingProjectIdx === pIdx ? (
                                <div className="mt-1.5 space-y-1.5">
                                  {rp.bullets.map((b, bi) => (
                                    <textarea
                                      key={bi}
                                      rows={2}
                                      value={b}
                                      onChange={(e) => {
                                        const val = e.target.value;
                                        setTailorResult((prev) => {
                                          if (!prev) return prev;
                                          const nextProjs = prev.tailored_resume.tailored_projects.map((item, idx2) =>
                                            idx2 === pIdx
                                              ? {
                                                  ...item,
                                                  bullets: item.bullets.map((orig, bIdx2) => (bIdx2 === bi ? val : orig)),
                                                }
                                              : item
                                          );
                                          return {
                                            ...prev,
                                            tailored_resume: { ...prev.tailored_resume, tailored_projects: nextProjs },
                                          };
                                        });
                                      }}
                                      className="w-full rounded border border-indigo-400 bg-slate-50 px-2 py-1 text-[11px] dark:bg-slate-900"
                                    />
                                  ))}
                                </div>
                              ) : (
                                <ul className="mt-1 list-disc space-y-0.5 pl-4 text-[11.5px] leading-snug">
                                  {rp.bullets.map((b, bi) => (
                                    <li key={bi}>{b}</li>
                                  ))}
                                </ul>
                              )}
                              {rp.kpi_prompt && (
                                <div className="mt-1 text-[10.5px] text-amber-500">⚠ {rp.kpi_prompt}</div>
                              )}
                            </div>
                          ))}
                        </div>
                      </div>

                      <div>
                        <div className="border-b border-slate-800 text-[11px] font-bold tracking-wider uppercase dark:border-slate-300">Technical Skills</div>
                        <div className="mt-1 space-y-0.5 text-xs">
                          {Object.entries(tailorResult.tailored_resume.prioritized_skills).map(([grp, vals]) =>
                            vals.length > 0 ? (
                              <div key={grp}>
                                <span className="font-semibold">{grp}:</span> {vals.join(", ")}
                              </div>
                            ) : null
                          )}
                        </div>
                      </div>

                      {(tailorResult.tailored_resume.certifications.length > 0 || tailorResult.tailored_resume.achievements.length > 0) && (
                        <div>
                          <div className="border-b border-slate-800 text-[11px] font-bold tracking-wider uppercase dark:border-slate-300">Certifications &amp; Achievements</div>
                          <ul className="mt-1 list-disc space-y-0.5 pl-4 text-[11.5px]">
                            {[...tailorResult.tailored_resume.certifications, ...tailorResult.tailored_resume.achievements].map((c, ci) => (
                              <li key={ci}>{c}</li>
                            ))}
                          </ul>
                        </div>
                      )}
                    </div>
                  </div>
                )}
              </div>
            </div>
          </div>
        )}

        {/* 3. RECOMMENDED & VERIFIED JOBS (PHASE 2 & PHASE 3) */}
        {activeNav === "jobs" && (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center gap-2.5 rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
              <div className="relative flex-1 min-w-[180px]">
                <Search className="absolute left-3 top-2.5 h-3.5 w-3.5 text-slate-400" />
                <input value={searchQuery} onChange={(e) => setSearchQuery(e.target.value)} onKeyDown={(e) => e.key === "Enter" && refreshAll()} placeholder="Search title, company, skill..." className="w-full rounded-lg border border-slate-300 bg-slate-50 py-1.5 pl-8 pr-3 text-xs dark:border-slate-700 dark:bg-slate-950" />
              </div>
              <select value={cityFilter} onChange={(e) => setCityFilter(e.target.value)} className="rounded-lg border border-slate-300 bg-slate-50 px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950">
                {CITIES.map((c) => (
                  <option key={c} value={c}>City: {c}</option>
                ))}
              </select>
              <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} className="rounded-lg border border-slate-300 bg-slate-50 px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950">
                {STATUSES.map((s) => (
                  <option key={s} value={s}>Status: {s}</option>
                ))}
              </select>
              <select value={platformFilter} onChange={(e) => setPlatformFilter(e.target.value)} className="rounded-lg border border-slate-300 bg-slate-50 px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950">
                {PLATFORMS.map((p) => (
                  <option key={p} value={p}>Platform: {p}</option>
                ))}
              </select>
              <select value={employmentFilter} onChange={(e) => setEmploymentFilter(e.target.value)} className="rounded-lg border border-slate-300 bg-slate-50 px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950">
                <option value="All">Type: All</option>
                <option value="Internship">Type: Internship Only</option>
                <option value="Full-Time Entry">Type: Entry Full-Time</option>
              </select>
              <label className="flex items-center gap-1.5 text-xs">
                <input type="checkbox" checked={onlyWarmJobs} onChange={(e) => setOnlyWarmJobs(e.target.checked)} />
                Warm Network
              </label>
              <label className="flex items-center gap-1.5 text-xs">
                <input type="checkbox" checked={onlySalaryDisclosed} onChange={(e) => setOnlySalaryDisclosed(e.target.checked)} />
                Salary / Stipend Disclosed
              </label>
              <label className="flex items-center gap-1.5 text-xs">
                <input type="checkbox" checked={onlyOssRepo} onChange={(e) => setOnlyOssRepo(e.target.checked)} />
                Open-Source PR Backdoor
              </label>
              <label className="flex items-center gap-1.5 text-xs">
                <input type="checkbox" checked={hideSuspicious} onChange={(e) => setHideSuspicious(e.target.checked)} />
                Hide suspicious
              </label>
              <label className="flex items-center gap-1.5 text-xs">
                <input type="checkbox" checked={liveWebSearch} onChange={(e) => setLiveWebSearch(e.target.checked)} />
                Live web
              </label>
              <button
                onClick={() =>
                  runAction("Discovering jobs...", async () => {
                    await discoverJobs({ cities: CITIES.filter((c) => c !== "All"), include_live_web: liveWebSearch, include_curated_seeds: true });
                    if (activeResume) await computeMatches(activeResume.id);
                    setBanner({ type: "ok", text: "Jobs refreshed & re-scored." });
                  })
                }
                className="rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-500"
              >
                Discover & Match
              </button>
            </div>

            {interviewPrep && (
              <div className="rounded-xl border border-sky-500/30 bg-white p-4 text-xs shadow-sm dark:bg-slate-900">
                <div className="mb-2 flex items-center justify-between border-b border-slate-200 pb-2 dark:border-slate-800">
                  <div>
                    <div className="text-sm font-bold text-sky-500">
                      Interview &amp; Project-Defense Prep — {interviewPrep.company_name} ({interviewPrep.role_title})
                    </div>
                    <div className="text-[11px] text-slate-400">{interviewPrep.zero_training_notice}</div>
                  </div>
                  <button onClick={() => setInterviewPrep(null)} className="rounded p-1 text-slate-400 hover:bg-slate-800">
                    <X className="h-4 w-4" />
                  </button>
                </div>
                <div className="grid gap-4 md:grid-cols-2">
                  <div>
                    <div className="mb-1.5 font-semibold">Verified Project-Defense Questions</div>
                    <div className="space-y-2">
                      {interviewPrep.project_defense_questions.map((pq, i) => (
                        <div key={i} className="rounded-lg border border-slate-200 bg-slate-50 p-2.5 dark:border-slate-800 dark:bg-slate-950">
                          <div className="font-semibold text-indigo-500">{pq.project}</div>
                          <div className="mt-0.5">{pq.question}</div>
                          <div className="mt-1 text-[10.5px] text-slate-400">{pq.why_asked}</div>
                        </div>
                      ))}
                    </div>
                  </div>
                  <div className="space-y-3">
                    <div>
                      <div className="mb-1 font-semibold">Expected Interview Rounds</div>
                      <ul className="list-disc space-y-1 pl-4 text-slate-600 dark:text-slate-300">
                        {interviewPrep.round_breakdown.map((rb, i) => (
                          <li key={i}>{rb}</li>
                        ))}
                      </ul>
                    </div>
                    <div>
                      <div className="mb-1 font-semibold text-emerald-500">Matched Skills ({interviewPrep.matched_skills.length})</div>
                      <div className="flex flex-wrap gap-1">
                        {interviewPrep.matched_skills.map((s) => (
                          <span key={s} className="rounded bg-emerald-500/15 px-2 py-0.5 text-[10px] text-emerald-500">{s}</span>
                        ))}
                      </div>
                    </div>
                    {interviewPrep.missing_skill_gaps.length > 0 && (
                      <div>
                        <div className="mb-1 font-semibold text-amber-500">Study Gaps Before Interview</div>
                        <div className="flex flex-wrap gap-1">
                          {interviewPrep.missing_skill_gaps.map((s) => (
                            <span key={s} className="rounded bg-amber-500/15 px-2 py-0.5 text-[10px] text-amber-500">{s}</span>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                </div>
              </div>
            )}

            <div className="grid gap-4 md:grid-cols-2">
              {filteredJobs.map((job) => {
                const m = matchByJobId.get(job.id);
                const warmCount = getWarmConnectionCount(job.company_name);
                const trackedApp = appByJobId.get(job.id);
                const foundingMatch = job.description_text.match(/Founding Signal:\s*([^.]+)/i);
                const vcMatch = job.description_text.match(/VC Backers:\s*([^.]+)/i);
                const ossMatch = job.description_text.match(/OSS Repo:\s*(https?:\/\/\S+)/i);
                const foundingSignal = foundingMatch ? foundingMatch[1].trim() : null;
                const vcBackers = vcMatch ? vcMatch[1].trim() : null;
                const ossRepoUrl = ossMatch ? ossMatch[1].replace(/[.,;)]+$/, "") : null;
                return (
                  <div key={job.id} className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900">
                    <div>
                      <div className="mb-2 flex items-start justify-between gap-2">
                        <div>
                          <div className="text-sm font-bold">{job.title}</div>
                          <div className="text-xs font-medium text-indigo-500">{job.company_name} • {job.role_category}</div>
                        </div>
                        <div className="flex flex-wrap items-center justify-end gap-1.5">
                          <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-medium uppercase text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                            {job.source_platform}
                          </span>
                          {warmCount > 0 && (
                            <button
                              onClick={() => {
                                setRefCompanyFilter(job.company_name);
                                setActiveNav("referrals");
                              }}
                              className="rounded-full bg-emerald-500/15 px-2 py-0.5 text-[10px] font-semibold text-emerald-600 hover:bg-emerald-500/25 dark:text-emerald-400"
                            >
                              {warmCount} Network Contacts
                            </button>
                          )}
                          {m && (
                            <span className="rounded-full bg-indigo-600 px-2 py-0.5 text-[11px] font-bold text-white">
                              {m.total_score}% Match
                            </span>
                          )}
                          <span className={`rounded-full border px-2 py-0.5 text-[11px] font-semibold ${verificationBadge(job.verification_status)}`}>
                            {job.verification_status}
                          </span>
                        </div>
                      </div>

                      {(foundingSignal || vcBackers || ossRepoUrl) && (
                        <div className="mb-2 flex flex-wrap items-center gap-1.5">
                          {foundingSignal && (
                            <span className="rounded-full border border-purple-500/30 bg-purple-500/15 px-2 py-0.5 text-[10px] font-semibold text-purple-500">
                              {foundingSignal}
                            </span>
                          )}
                          {vcBackers && (
                            <span className="rounded-full border border-sky-500/30 bg-sky-500/10 px-2 py-0.5 text-[10px] font-medium text-sky-500">
                              VC: {vcBackers}
                            </span>
                          )}
                          {ossRepoUrl && (
                            <a
                              href={ossRepoUrl}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="inline-flex items-center gap-1 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2 py-0.5 text-[10px] font-semibold text-emerald-500 hover:bg-emerald-500/20"
                            >
                              OSS PR Backdoor <ExternalLink className="h-2.5 w-2.5" />
                            </a>
                          )}
                        </div>
                      )}

                      <div className="mb-2 flex flex-wrap gap-3 text-[11px] text-slate-500">
                        <span className="flex items-center gap-1"><MapPin className="h-3 w-3" /> {job.location}</span>
                        <span>Duration: {job.internship_duration || "Not published"}</span>
                        <span>Stipend: {job.stipend_text || "Not published"}</span>
                      </div>

                      {m && (
                        <div className="mb-3 space-y-1.5 rounded-lg border border-indigo-500/20 bg-indigo-500/5 p-2.5 text-[11px]">
                          <div className="grid grid-cols-5 gap-1 text-center font-medium">
                            <div>Skills<br /><strong>{m.skill_score}%</strong></div>
                            <div>Projects<br /><strong>{m.project_score}%</strong></div>
                            <div>Role<br /><strong>{m.role_score}%</strong></div>
                            <div>Elig.<br /><strong>{m.eligibility_score}%</strong></div>
                            <div>Loc.<br /><strong>{m.location_score}%</strong></div>
                          </div>
                          {m.match_reasons.length > 0 && <div className="text-emerald-600 dark:text-emerald-400">✓ {m.match_reasons[0]}</div>}
                          {m.missing_skills.length > 0 && <div className="text-amber-600 dark:text-amber-400">Missing: {m.missing_skills.slice(0, 4).join(", ")}</div>}
                          {m.eligibility_concerns.length > 0 && <div className="text-rose-500">⚠ {m.eligibility_concerns[0]}</div>}
                          <div className="text-[10px] text-slate-400">{m.disclaimer}</div>
                        </div>
                      )}

                      <p className="mb-3 line-clamp-2 text-xs text-slate-600 dark:text-slate-300">{job.description_text}</p>
                      {trackedApp && (
                        <div className="mb-2 flex flex-wrap items-center justify-between gap-2 rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-1.5 text-[11px] text-emerald-600 dark:text-emerald-400">
                          <span className="font-semibold">
                            ✓ {trackedApp.process_stage} {trackedApp.applied_date ? `on ${trackedApp.applied_date}` : ""} ({trackedApp.source_platform})
                          </span>
                          {trackedApp.follow_up_date && (
                            <span className="text-[10px]">
                              <Clock className="mr-1 inline h-3 w-3" />
                              Reminder: {trackedApp.follow_up_date}
                            </span>
                          )}
                        </div>
                      )}
                    </div>

                    <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3 text-[11px] dark:border-slate-800">
                      <div className="flex gap-1.5">
                        <button
                          onClick={() =>
                            runAction("Saving application...", async () => {
                              await createApplication({
                                student_id: activeResume?.student_id,
                                company_name: job.company_name,
                                role_title: job.title,
                                job_id: job.id,
                                source_platform: job.source_platform,
                                application_url: job.application_url,
                                status: "Saved",
                                process_stage: "Saved",
                              });
                              setBanner({ type: "ok", text: `Saved ${job.title} to Application Tracker.` });
                            })
                          }
                          className="inline-flex items-center gap-1 rounded border border-slate-300 px-2 py-1 hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
                        >
                          <BookmarkPlus className="h-3 w-3" /> Track
                        </button>
                        <button
                          onClick={() =>
                            runAction("Drafting outreach...", async () => {
                              await generateOutreachDraft({ resume_id: activeResume?.id, channel: "recruiter_email", job_id: job.id, recipient_name: "Hiring Team", recipient_company: job.company_name });
                              setBanner({ type: "ok", text: `Created outreach draft for ${job.company_name} (pending your approval).` });
                              setActiveNav("outreach");
                            })
                          }
                          className="inline-flex items-center gap-1 rounded border border-slate-300 px-2 py-1 hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
                        >
                          <Send className="h-3 w-3" /> Draft
                        </button>
                        <button
                          onClick={() => {
                            setRefLinkUrl(job.application_url);
                            setRefLinkCompany(job.company_name);
                            setRefLinkRole(job.title);
                            setActiveNav("referrals");
                            handleFindReferralsByLink(job.application_url, job.company_name, job.title);
                          }}
                          className="inline-flex items-center gap-1 rounded border border-emerald-500/40 bg-emerald-500/10 px-2 py-1 font-medium text-emerald-600 hover:bg-emerald-500/20 dark:text-emerald-400"
                        >
                          <Users className="h-3 w-3" /> Referrers
                        </button>
                        <button
                          onClick={() => {
                            setTailorJobId(job.id);
                            setActiveNav("resume");
                            runAction(`Tailoring ATS resume & drafting outreach for ${job.company_name}...`, async () => {
                              const res = await tailorResumeForJob({ resume_id: activeResume?.id, job_id: job.id });
                              setTailorResult(res);
                              await generateOutreachDraft({
                                resume_id: activeResume?.id,
                                channel: foundingSignal || job.source_platform === "freshly_funded_radar" ? "founder_outreach" : "recruiter_email",
                                job_id: job.id,
                                recipient_name: foundingSignal ? "Founder / CTO" : "Hiring Team",
                                recipient_company: job.company_name,
                              });
                              setBanner({
                                type: "ok",
                                text: `Tailored ATS resume (${res.ats_score}% ATS score) & drafted ${foundingSignal ? "founder" : "recruiter"} outreach for ${res.target_company}.`,
                              });
                            });
                          }}
                          className="inline-flex items-center gap-1 rounded border border-indigo-500/40 bg-indigo-500/10 px-2 py-1 font-medium text-indigo-500 hover:bg-indigo-500/20"
                        >
                          <FileText className="h-3 w-3" /> Tailor + Outreach
                        </button>
                        <button
                          onClick={() =>
                            runAction(`Generating Interview Prep for ${job.company_name}...`, async () => {
                              const prep = await generateInterviewPrep({ resume_id: activeResume?.id, job_id: job.id });
                              setInterviewPrep(prep);
                              setBanner({ type: "ok", text: `Interview & Project-Defense Prep ready for ${job.company_name}.` });
                            })
                          }
                          className="rounded border border-sky-500/40 bg-sky-500/10 px-2 py-1 font-medium text-sky-500 hover:bg-sky-500/20"
                        >
                          Prep
                        </button>
                        <button
                          onClick={() => runAction("Re-verifying URL...", async () => { await verifyJobLive(job.id); })}
                          className="rounded border border-slate-300 px-2 py-1 hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
                        >
                          Verify
                        </button>
                      </div>
                      <button
                        onClick={() => {
                          window.open(job.application_url, "_blank", "noopener,noreferrer");
                          runAction(`Logging application for ${job.company_name} & setting 5-day reminder...`, async () => {
                            const created = await createApplication({
                              student_id: activeResume?.student_id,
                              job_id: job.id,
                              company_name: job.company_name,
                              role_title: job.title,
                              source_platform: job.source_platform,
                              application_url: job.application_url,
                              status: "Applied",
                              process_stage: "Applied",
                              auto_remind_days: 5,
                            });
                            setBanner({
                              type: "ok",
                              text: `Tracked ${job.company_name} — Applied on ${created.applied_date} via ${created.source_platform}. Follow-up reminder set for ${created.follow_up_date}.`,
                            });
                          });
                        }}
                        className="inline-flex items-center gap-1 rounded bg-indigo-600 px-2.5 py-1 font-medium text-white hover:bg-indigo-500"
                      >
                        {trackedApp?.status === "Applied" ? "Applied ✓" : "Apply"} <ExternalLink className="h-3 w-3" />
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        )}

        {/* 4. STARTUP EXPLORER (PHASE 4) */}
        {activeNav === "startups" && (
          <div className="space-y-4">
            <div className="flex items-center justify-between rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
              <div className="text-xs text-slate-500">
                Prioritizing <strong>Bengaluru & Hyderabad</strong> AI, SaaS, FinTech, DeepTech & DevTools startups ranked by skill alignment.
              </div>
              <button
                onClick={() => runAction("Live scraping startup websites & careers pages...", async () => { await discoverStartups(["Bengaluru", "Hyderabad", "Pune", "Mumbai", "Delhi NCR"], activeResume?.id, true); setBanner({ type: "ok", text: "Live company websites & career pages refreshed." }); })}
                className="rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-500"
              >
                Live Web Scrape Companies
              </button>
            </div>

            {/* Interactive Startup Equity Red-Flag & Dilution Simulator */}
            {(() => {
              const dilutionFactor = Math.pow(0.82, eqFutureRounds);
              const dilutedPct = +(eqInitialPct * dilutionFactor).toFixed(4);
              const retentionPct = Math.round(dilutionFactor * 100);
              const redFlags: string[] = [];
              if (eqExerciseWindow === "90 days") {
                redFlags.push("90-Day Exercise Trap: Leaving or getting laid off forces cash exercise + tax bill within 90 days or you forfeit vested options.");
              }
              if (!eqDoubleTrigger) {
                redFlags.push("Missing Double-Trigger Acceleration: In an acquisition, unvested equity may be wiped or unaccelerated if you are let go.");
              }
              if (eqStage === "Seed" && eqFutureRounds >= 3) {
                redFlags.push(`Heavy Series A-C Dilution: ${eqFutureRounds} future rounds (~18% each) leave ${retentionPct}% of initial ownership.`);
              }
              return (
                <div className="rounded-xl border border-amber-500/30 bg-white p-4 dark:bg-slate-900">
                  <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <h3 className="text-sm font-bold">Startup Equity Red-Flag &amp; Dilution Simulator</h3>
                      <p className="text-[11px] text-slate-500">Model Seed/Series A–C dilution, the 90-day post-termination exercise trap, and double-trigger protection before signing.</p>
                    </div>
                    <span className={`rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${redFlags.length === 0 ? "border-emerald-500/30 bg-emerald-500/15 text-emerald-500" : "border-amber-500/30 bg-amber-500/15 text-amber-500"}`}>
                      {redFlags.length === 0 ? "Founder-Friendly Terms" : `${redFlags.length} Offer Red Flag${redFlags.length > 1 ? "s" : ""}`}
                    </span>
                  </div>
                  <div className="grid gap-3 md:grid-cols-5">
                    <label className="text-xs">
                      <span className="mb-1 block font-medium text-slate-500">Initial Grant (%)</span>
                      <input
                        type="number"
                        step="0.05"
                        min="0.01"
                        max="10"
                        value={eqInitialPct}
                        onChange={(e) => setEqInitialPct(Math.max(0.01, Number(e.target.value) || 0.01))}
                        className="w-full rounded-lg border border-slate-300 bg-slate-50 px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950"
                      />
                    </label>
                    <label className="text-xs">
                      <span className="mb-1 block font-medium text-slate-500">Current Stage</span>
                      <select value={eqStage} onChange={(e) => setEqStage(e.target.value as "Seed" | "Series A")} className="w-full rounded-lg border border-slate-300 bg-slate-50 px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950">
                        <option value="Seed">Seed</option>
                        <option value="Series A">Series A</option>
                      </select>
                    </label>
                    <label className="text-xs">
                      <span className="mb-1 block font-medium text-slate-500">Future Rounds (A–C): {eqFutureRounds}</span>
                      <input
                        type="range"
                        min={0}
                        max={4}
                        value={eqFutureRounds}
                        onChange={(e) => setEqFutureRounds(Number(e.target.value))}
                        className="mt-2 w-full accent-indigo-600"
                      />
                    </label>
                    <label className="text-xs">
                      <span className="mb-1 block font-medium text-slate-500">Exercise Window</span>
                      <select value={eqExerciseWindow} onChange={(e) => setEqExerciseWindow(e.target.value as "90 days" | "7-10 years")} className="w-full rounded-lg border border-slate-300 bg-slate-50 px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950">
                        <option value="90 days">90 days (Standard Trap)</option>
                        <option value="7-10 years">7-10 years (Extended)</option>
                      </select>
                    </label>
                    <div className="flex flex-col justify-between rounded-lg border border-slate-200 bg-slate-50 p-2.5 text-xs dark:border-slate-800 dark:bg-slate-950">
                      <span className="text-[11px] text-slate-500">Post-Dilution Equity</span>
                      <span className="text-sm font-bold text-indigo-500">{dilutedPct}% <span className="text-[11px] font-normal text-slate-500">({retentionPct}% kept)</span></span>
                      <label className="mt-1 flex items-center gap-1.5 text-[11px]">
                        <input type="checkbox" checked={eqDoubleTrigger} onChange={(e) => setEqDoubleTrigger(e.target.checked)} />
                        Double-trigger accel.
                      </label>
                    </div>
                  </div>
                  {redFlags.length > 0 && (
                    <ul className="mt-3 space-y-1 text-[11px] text-amber-600 dark:text-amber-400">
                      {redFlags.map((rf, i) => (
                        <li key={i}>• {rf}</li>
                      ))}
                    </ul>
                  )}
                </div>
              );
            })()}

            <div className="grid gap-4 md:grid-cols-2">
              {startups.map((st) => (
                <div key={st.id} className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
                  <div className="flex items-start justify-between">
                    <div>
                      <div className="text-sm font-bold">{st.name}</div>
                      <div className="text-xs text-indigo-500">{st.city} • {st.sector}</div>
                    </div>
                    <span className="rounded-full bg-emerald-500/15 px-2 py-0.5 text-[11px] font-semibold text-emerald-500">
                      {st.skill_overlap_score}% stack match
                    </span>
                  </div>
                  <p className="mt-2 text-xs text-slate-600 dark:text-slate-300">{st.product_description}</p>
                  <div className="mt-2 text-[11px] text-slate-500">
                    <div><strong>Founders:</strong> {st.founders.join(", ") || "Not listed"}</div>
                    <div><strong>Eng Leadership:</strong> {st.engineering_leadership.join(", ") || "Not listed"}</div>
                  </div>
                  <div className="mt-2 flex flex-wrap gap-1">
                    {st.tech_stack.map((t) => (
                      <span key={t} className={`rounded px-1.5 py-0.5 text-[10px] ${st.matching_skills.includes(t) ? "bg-emerald-500/20 text-emerald-500 font-semibold" : "bg-slate-100 dark:bg-slate-800"}`}>
                        {t}
                      </span>
                    ))}
                  </div>
                  <div className="mt-3 flex items-center justify-between border-t border-slate-100 pt-2.5 text-[11px] dark:border-slate-800">
                    <button
                      onClick={() =>
                        runAction(`Drafting founder note for ${st.name}...`, async () => {
                          await generateOutreachDraft({ channel: "founder_outreach", startup_id: st.id, recipient_name: st.founders[0] || "Founder", recipient_company: st.name });
                          setActiveNav("outreach");
                        })
                      }
                      className="inline-flex items-center gap-1 rounded border border-slate-300 px-2 py-1 hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
                    >
                      <Send className="h-3 w-3" /> Draft Founder Outreach
                    </button>
                    {st.careers_url && (
                      <a href={st.careers_url} target="_blank" rel="noreferrer" className="text-indigo-500 hover:underline">
                        Careers Page →
                      </a>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* 5. REFERRAL NETWORK (PHASE 4) */}
        {activeNav === "referrals" && (
          <div className="grid gap-6 lg:grid-cols-3">
            <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
              <h2 className="text-sm font-semibold">Import LinkedIn Data Export</h2>
              <p className="text-xs text-slate-500">
                Upload <code>Connections.csv</code> or your LinkedIn Data Export <code>.zip</code> (max 5 MB, safe ZIP inspection). Zero private scraping—connections are categorized across 8 tiers and matched to active startups/jobs.
              </p>
              <form onSubmit={handleImportCsv} className="space-y-3">
                <input type="file" accept=".csv,.zip" onChange={(e) => setCsvFile(e.target.files?.[0] || null)} className="w-full rounded-lg border border-slate-300 bg-slate-50 p-2 text-xs dark:border-slate-700 dark:bg-slate-950" />
                <button type="submit" className="w-full rounded-lg bg-indigo-600 px-3 py-2 text-xs font-semibold text-white hover:bg-indigo-500">
                  Import & Score Referrals
                </button>
              </form>
              <button
                onClick={() => runAction("Loading sample LinkedIn CSV...", async () => { await seedDemoReferrals(); })}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs font-semibold hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
              >
                Load Sample Connections CSV
              </button>

              {referralSummary && referralSummary.total_connections > 0 && (
                <div className="space-y-2 border-t border-slate-200 pt-3 dark:border-slate-800">
                  <div className="flex items-center justify-between text-xs font-semibold">
                    <span>Top Companies ({referralSummary.total_connections} total)</span>
                    {refCompanyFilter && (
                      <button onClick={() => setRefCompanyFilter("")} className="text-[11px] text-indigo-500 hover:underline">
                        Clear filter
                      </button>
                    )}
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {referralSummary.top_companies.slice(0, 18).map((tc) => (
                      <button
                        key={tc.company}
                        onClick={() => setRefCompanyFilter(refCompanyFilter === tc.company ? "" : tc.company)}
                        className={`rounded-full border px-2 py-0.5 text-[10px] font-medium transition ${
                          refCompanyFilter === tc.company
                            ? "border-indigo-500 bg-indigo-600 text-white"
                            : "border-slate-200 bg-slate-50 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-950"
                        }`}
                      >
                        {tc.company} ({tc.connections})
                        {tc.open_jobs_count > 0 ? ` • ${tc.open_jobs_count} jobs` : ""}
                      </button>
                    ))}
                  </div>
                </div>
              )}
            </div>

            <div className="space-y-3 lg:col-span-2">
              <div className="space-y-3 rounded-xl border border-emerald-500/30 bg-white p-4 dark:border-emerald-500/30 dark:bg-slate-900">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h2 className="text-sm font-bold">Smart Job Link → Find People Who Can Refer</h2>
                    <p className="text-[11px] text-slate-500">
                      Paste any LinkedIn, Greenhouse, Lever, Instahyre, Internshala, or company careers link to find likely referrers and launch targeted LinkedIn People searches.
                    </p>
                  </div>
                  <label className="flex items-center gap-1.5 text-[11px] text-slate-500">
                    <input type="checkbox" checked={refLinkShared} onChange={(e) => setRefLinkShared(e.target.checked)} />
                    Include IIITDMJ shared network
                  </label>
                </div>
                <div className="grid gap-2 md:grid-cols-4">
                  <input
                    value={refLinkUrl}
                    onChange={(e) => setRefLinkUrl(e.target.value)}
                    placeholder="Paste job URL (e.g. https://www.linkedin.com/jobs/view/...)"
                    className="rounded-lg border border-slate-300 bg-slate-50 px-3 py-1.5 text-xs md:col-span-2 dark:border-slate-700 dark:bg-slate-950"
                  />
                  <input
                    value={refLinkCompany}
                    onChange={(e) => setRefLinkCompany(e.target.value)}
                    placeholder="Company override (optional)"
                    className="rounded-lg border border-slate-300 bg-slate-50 px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950"
                  />
                  <button
                    onClick={() => handleFindReferralsByLink()}
                    disabled={Boolean(busy)}
                    className="rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-500 disabled:opacity-50"
                  >
                    Find Referral People
                  </button>
                </div>

                {refLinkResult && (
                  <div className="space-y-3 border-t border-slate-200 pt-3 dark:border-slate-800">
                    <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                      <div>
                        <span className="font-bold text-indigo-500">{refLinkResult.resolved_company}</span>
                        {refLinkResult.resolved_role && <span className="text-slate-500"> · {refLinkResult.resolved_role}</span>}
                        <span className="ml-2 rounded-full bg-emerald-500/15 px-2 py-0.5 text-[10px] font-semibold text-emerald-500">
                          {refLinkResult.total_network_matches} network matches
                        </span>
                      </div>
                      {refLinkResult.startup_leadership && (
                        <div className="text-[11px] text-slate-500">
                          Founders/Leadership: {(refLinkResult.startup_leadership.founders.concat(refLinkResult.startup_leadership.engineering_leadership)).slice(0, 3).join(", ") || "Listed on Careers"}
                        </div>
                      )}
                    </div>

                    <div className="grid gap-2 sm:grid-cols-2">
                      {refLinkResult.linkedin_search_links.map((lk) => (
                        <a
                          key={lk.label}
                          href={lk.url}
                          target="_blank"
                          rel="noreferrer"
                          className="flex items-center justify-between rounded-lg border border-indigo-500/30 bg-indigo-500/5 px-3 py-2 text-xs hover:bg-indigo-500/10"
                        >
                          <div>
                            <div className="font-semibold text-indigo-500">{lk.label} on LinkedIn</div>
                            <div className="text-[10px] text-slate-500">{lk.why}</div>
                          </div>
                          <ExternalLink className="h-3.5 w-3.5 shrink-0 text-indigo-500" />
                        </a>
                      ))}
                    </div>

                    {refLinkResult.network_candidates.length > 0 ? (
                      <div className="space-y-2">
                        <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                          Ranked Contacts Most Likely to Give a Referral
                        </div>
                        {refLinkResult.network_candidates.slice(0, 12).map((cand) => (
                          <div key={cand.connection_id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs dark:border-slate-800 dark:bg-slate-950">
                            <div>
                              <div className="font-bold">
                                {cand.full_name} <span className="font-normal text-slate-400">• {cand.position} at {cand.company}</span>
                              </div>
                              <div className="text-[11px] text-slate-500">{cand.why_refer}</div>
                            </div>
                            <div className="flex items-center gap-2">
                              <span className="rounded-full bg-emerald-500/15 px-2 py-0.5 text-[11px] font-bold text-emerald-500">
                                {cand.referral_likelihood}% likelihood
                              </span>
                              {cand.profile_url && (
                                <a href={cand.profile_url} target="_blank" rel="noreferrer" className="rounded border border-slate-300 px-2 py-1 text-[11px] hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800">
                                  {cand.profile_url.includes("/search/") ? "Find on LinkedIn ↗" : "LinkedIn ↗"}
                                </a>
                              )}
                              {cand.search_url && !cand.profile_url.includes("/search/") && (
                                <a
                                  href={cand.search_url}
                                  target="_blank"
                                  rel="noreferrer"
                                  title="Fallback search if profile handle changed"
                                  className="rounded border border-slate-300 px-2 py-1 text-[11px] text-slate-500 hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
                                >
                                  Search ↗
                                </a>
                              )}
                              <button
                                onClick={() =>
                                  runAction(`Drafting referral note for ${cand.full_name}...`, async () => {
                                    await generateOutreachDraft({
                                      resume_id: activeResume?.id,
                                      channel: "referral_request",
                                      connection_id: cand.connection_id,
                                      job_id: refLinkResult.matching_open_jobs[0]?.id,
                                      recipient_name: cand.full_name,
                                      recipient_role: cand.position,
                                      recipient_company: cand.company,
                                    });
                                    setActiveNav("outreach");
                                  })
                                }
                                className="rounded bg-indigo-600 px-2 py-1 text-[11px] font-semibold text-white hover:bg-indigo-500"
                              >
                                Draft Referral
                              </button>
                            </div>
                          </div>
                        ))}
                      </div>
                    ) : (
                      <div className="text-xs text-slate-500">
                        No direct CSV connection found at {refLinkResult.resolved_company} yet — use the targeted LinkedIn People search links above to locate IIITDMJ alumni & engineers directly!
                      </div>
                    )}
                  </div>
                )}
              </div>

              <div className="flex flex-wrap items-center gap-2 rounded-xl border border-slate-200 bg-white p-3 dark:border-slate-800 dark:bg-slate-900">
                <input
                  value={refSearchQuery}
                  onChange={(e) => setRefSearchQuery(e.target.value)}
                  onKeyDown={(e) => e.key === "Enter" && refreshAll()}
                  placeholder="Search people, company, title..."
                  className="min-w-[180px] flex-1 rounded-lg border border-slate-300 bg-slate-50 px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950"
                />
                <select
                  value={refCategoryFilter}
                  onChange={(e) => setRefCategoryFilter(e.target.value)}
                  className="rounded-lg border border-slate-300 bg-slate-50 px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950"
                >
                  {REFERRAL_CATEGORIES.map((c) => (
                    <option key={c} value={c}>
                      {c}
                      {referralSummary?.category_counts?.[c] ? ` (${referralSummary.category_counts[c]})` : ""}
                    </option>
                  ))}
                </select>
                <label className="flex items-center gap-1.5 text-xs">
                  <input type="checkbox" checked={refOnlyOpenJobs} onChange={(e) => setRefOnlyOpenJobs(e.target.checked)} />
                  Active Jobs Only
                </label>
                <button onClick={() => refreshAll()} className="rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white">
                  Search
                </button>
              </div>
              {referrals.map((r) => (
                <div key={r.id} className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-4 text-xs dark:border-slate-800 dark:bg-slate-900">
                  <div>
                    <div className="font-bold">{r.connection.full_name} <span className="font-normal text-slate-400">• {r.connection.position} at {r.company_name}</span></div>
                    <div className="mt-1 flex flex-wrap gap-2 text-[11px]">
                      <span className="rounded bg-indigo-500/15 px-2 py-0.5 font-medium text-indigo-500">{r.connection.category}</span>
                      {r.connection.relationship_context && <span className="text-slate-500">{r.connection.relationship_context}</span>}
                    </div>
                    <div className="mt-1 text-[11px] text-slate-400">{r.rationale}</div>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="rounded-full bg-emerald-500/15 px-2.5 py-1 font-bold text-emerald-500">{r.relevance_score}% fit</span>
                    {r.connection.profile_url && (
                      <a
                        href={r.connection.profile_url}
                        target="_blank"
                        rel="noreferrer"
                        className="rounded-lg border border-slate-300 px-2.5 py-1.5 font-medium hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
                      >
                        {r.connection.profile_url.includes("/search/") ? "Find on LinkedIn ↗" : "LinkedIn ↗"}
                      </a>
                    )}
                    {r.connection.search_url && !r.connection.profile_url.includes("/search/") && (
                      <a
                        href={r.connection.search_url}
                        target="_blank"
                        rel="noreferrer"
                        title="Fallback search if profile handle changed"
                        className="rounded-lg border border-slate-300 px-2 py-1.5 text-slate-500 hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
                      >
                        Search ↗
                      </a>
                    )}
                    <button
                      onClick={() =>
                        runAction("Drafting referral message...", async () => {
                          await generateOutreachDraft({
                            channel: "referral_request",
                            connection_id: r.connection.id,
                            job_id: r.job_id || undefined,
                            recipient_name: r.connection.full_name,
                            recipient_company: r.company_name,
                          });
                          setActiveNav("outreach");
                        })
                      }
                      className="rounded-lg bg-indigo-600 px-2.5 py-1.5 font-semibold text-white hover:bg-indigo-500"
                    >
                      Draft Referral
                    </button>
                  </div>
                </div>
              ))}
              {referrals.length === 0 && (
                <div className="rounded-xl border border-dashed border-slate-300 p-10 text-center text-xs text-slate-500 dark:border-slate-700">
                  Import your LinkedIn CSV or click <strong>Load Sample Connections CSV</strong>.
                </div>
              )}
            </div>
          </div>
        )}

        {/* 6. OUTREACH COPILOT (PHASE 5) */}
        {activeNav === "outreach" && (
          <div className="grid gap-6 lg:grid-cols-3">
            <div className="space-y-3 rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
              <h2 className="text-sm font-semibold">Generate Personalized Draft</h2>
              <p className="text-[11px] text-amber-500">Human-in-the-Loop Guarantee: Drafts are never sent automatically without your approval.</p>
              <select value={outreachChannel} onChange={(e) => setOutreachChannel(e.target.value)} className="w-full rounded-lg border border-slate-300 bg-slate-50 px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-950">
                <option value="linkedin_connection">LinkedIn Connection Request</option>
                <option value="referral_request">Referral Request</option>
                <option value="founder_outreach">Founder / CTO Outreach</option>
                <option value="recruiter_email">Recruiter Email</option>
                <option value="follow_up">Follow-Up Message</option>
                <option value="community_post">Community Opportunity Share</option>
              </select>
              <input value={outreachRecName} onChange={(e) => setOutreachRecName(e.target.value)} placeholder="Recipient Name (e.g. Pratyush)" className="w-full rounded-lg border border-slate-300 bg-slate-50 px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-950" />
              <input value={outreachRecComp} onChange={(e) => setOutreachRecComp(e.target.value)} placeholder="Company Name" className="w-full rounded-lg border border-slate-300 bg-slate-50 px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-950" />
              <button
                onClick={() =>
                  runAction("Generating personalized draft...", async () => {
                    await generateOutreachDraft({ resume_id: activeResume?.id, channel: outreachChannel, recipient_name: outreachRecName, recipient_company: outreachRecComp });
                  })
                }
                className="w-full rounded-lg bg-indigo-600 px-3 py-2 text-xs font-semibold text-white hover:bg-indigo-500"
              >
                Generate Draft
              </button>
            </div>

            <div className="space-y-3 lg:col-span-2">
              {drafts.map((d) => {
                const isEditing = editingDraftId === d.id;
                return (
                  <div key={d.id} className="rounded-xl border border-slate-200 bg-white p-4 text-xs dark:border-slate-800 dark:bg-slate-900">
                    <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <span className="font-bold uppercase tracking-wide text-indigo-500">{d.channel.replace("_", " ")}</span>
                        <span className="ml-2 text-slate-400">→ {d.recipient_name || "Recipient"} ({d.recipient_company})</span>
                      </div>
                      <span className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${d.approval_status === "approved" ? "bg-emerald-500/15 text-emerald-500" : d.approval_status === "rejected" ? "bg-rose-500/15 text-rose-500" : "bg-amber-500/15 text-amber-500"}`}>
                        {d.approval_status}
                      </span>
                    </div>

                    {isEditing ? (
                      <div className="space-y-2.5 rounded-lg border border-indigo-500/30 bg-slate-50 p-3 dark:bg-slate-950">
                        <div className="grid gap-2 sm:grid-cols-2">
                          <input
                            value={editDraftRecName}
                            onChange={(e) => setEditDraftRecName(e.target.value)}
                            placeholder="Recipient Name"
                            className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-900"
                          />
                          <input
                            value={editDraftRecComp}
                            onChange={(e) => setEditDraftRecComp(e.target.value)}
                            placeholder="Company Name"
                            className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-900"
                          />
                        </div>
                        <input
                          value={editDraftSubject}
                          onChange={(e) => setEditDraftSubject(e.target.value)}
                          placeholder="Subject line (optional for LinkedIn connection)"
                          className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium dark:border-slate-700 dark:bg-slate-900"
                        />
                        <textarea
                          rows={6}
                          value={editDraftBody}
                          onChange={(e) => setEditDraftBody(e.target.value)}
                          className="w-full rounded-lg border border-slate-300 bg-white p-2.5 font-sans text-xs dark:border-slate-700 dark:bg-slate-900"
                        />
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="text-[11px] text-slate-400">
                            {editDraftBody.length} chars{d.channel === "linkedin_connection" ? " (LinkedIn limit: 300)" : ""}
                          </span>
                          <div className="flex gap-2">
                            <button
                              type="button"
                              onClick={() => setEditingDraftId(null)}
                              className="rounded border border-slate-300 px-3 py-1 font-medium hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
                            >
                              Cancel
                            </button>
                            <button
                              type="button"
                              onClick={() =>
                                runAction("Saving edited draft...", async () => {
                                  await updateOutreachDraft(d.id, {
                                    recipient_name: editDraftRecName.trim(),
                                    recipient_company: editDraftRecComp.trim(),
                                    subject: editDraftSubject.trim() || undefined,
                                    body: editDraftBody,
                                  });
                                  setEditingDraftId(null);
                                  setBanner({ type: "ok", text: "Draft updated and saved." });
                                })
                              }
                              className="rounded bg-indigo-600 px-3 py-1 font-semibold text-white hover:bg-indigo-500"
                            >
                              Save Changes
                            </button>
                          </div>
                        </div>
                      </div>
                    ) : (
                      <>
                        {d.subject && <div className="mb-1.5 font-semibold">Subject: {d.subject}</div>}
                        <pre className="whitespace-pre-wrap rounded-lg bg-slate-50 p-3 font-sans text-xs dark:bg-slate-950">{d.body}</pre>
                      </>
                    )}

                    <div className="mt-3 flex flex-wrap gap-2">
                      {!isEditing && (
                        <button
                          onClick={() => {
                            setEditingDraftId(d.id);
                            setEditDraftRecName(d.recipient_name || "");
                            setEditDraftRecComp(d.recipient_company || "");
                            setEditDraftSubject(d.subject || "");
                            setEditDraftBody(d.body || "");
                          }}
                          className="inline-flex items-center gap-1 rounded border border-indigo-500/40 bg-indigo-500/10 px-2.5 py-1 font-medium text-indigo-500 hover:bg-indigo-500/20"
                        >
                          Edit Draft
                        </button>
                      )}
                      {d.approval_status !== "approved" && (
                        <button onClick={() => runAction("Approving...", async () => { await approveOutreachDraft(d.id); })} className="inline-flex items-center gap-1 rounded bg-emerald-600 px-2.5 py-1 font-medium text-white hover:bg-emerald-500">
                          <Check className="h-3 w-3" /> Approve Draft
                        </button>
                      )}
                      {d.approval_status === "pending_review" && (
                        <button onClick={() => runAction("Rejecting...", async () => { await rejectOutreachDraft(d.id); })} className="inline-flex items-center gap-1 rounded border border-slate-300 px-2.5 py-1 hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800">
                          <X className="h-3 w-3" /> Reject
                        </button>
                      )}
                      <button
                        onClick={() => {
                          navigator.clipboard.writeText((d.subject ? `Subject: ${d.subject}\n\n` : "") + d.body);
                          setCopiedId(d.id);
                          setTimeout(() => setCopiedId(null), 1500);
                        }}
                        className="inline-flex items-center gap-1 rounded border border-slate-300 px-2.5 py-1 hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
                      >
                        <Copy className="h-3 w-3" /> {copiedId === d.id ? "Copied!" : "Copy Text"}
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        )}

        {/* 7. APPLICATION TRACKER (PHASE 5) */}
        {activeNav === "tracker" && (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-emerald-500/30 bg-emerald-500/5 p-4 text-xs">
              <div>
                <div className="font-bold text-emerald-500">Zero-Click Automatic Tracking Ready (Chrome / Edge Extension)</div>
                <div className="mt-0.5 text-slate-600 dark:text-slate-300">
                  Load <code className="rounded bg-slate-200 px-1 py-0.5 dark:bg-slate-800">campushire-ai/browser-extension</code> via <code className="rounded bg-slate-200 px-1 py-0.5 dark:bg-slate-800">chrome://extensions</code> → Developer mode → Load unpacked. Whenever you submit an application on LinkedIn, Workday, Greenhouse, Lever, Instahyre, Internshala, Unstop, or Naukri, it auto-logs Applied Date + Stage + 5-Day Reminder here!
                </div>
              </div>
              <button
                type="button"
                onClick={() => {
                  navigator.clipboard.writeText("campushire-ai/browser-extension");
                  setBanner({ type: "ok", text: "Copied browser-extension relative path! Open your cloned campushire-ai/browser-extension folder in chrome://extensions -> Load unpacked." });
                }}
                className="inline-flex shrink-0 items-center gap-1 rounded-lg bg-emerald-600 px-3 py-1.5 font-semibold text-white hover:bg-emerald-500"
              >
                <Copy className="h-3 w-3" /> Copy Extension Path
              </button>
            </div>

            <div className="space-y-2.5 rounded-xl border border-sky-500/30 bg-white p-4 text-xs dark:border-sky-500/30 dark:bg-slate-900">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="text-sm font-bold">Read-Only Email Status Sync (Confirmation · Online Assessment · Interview · Offer)</h2>
                  <p className="text-[11px] text-slate-500">
                    Automatically advances application stage when you receive recruiter/HackerRank/ATS emails (strictly read-only; never sends mail).
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() =>
                    runAction("Scanning IMAP inbox (read-only) for application updates...", async () => {
                      const res = await syncApplicationsEmail({ student_id: activeResume?.student_id, mode: "imap", days_back: 30 });
                      setBanner({
                        type: "ok",
                        text: `Scanned ${res.scanned_emails} emails (read-only): synced ${res.matched_updates} application stage updates.`,
                      });
                    })
                  }
                  disabled={Boolean(busy) || !imapConfigured}
                  title={imapConfigured ? "Scan recent IMAP emails" : "Set IMAP_EMAIL & IMAP_APP_PASSWORD in .env first"}
                  className="rounded-lg bg-sky-600 px-3 py-1.5 font-semibold text-white hover:bg-sky-500 disabled:opacity-45"
                >
                  {imapConfigured ? "Sync Gmail/IMAP Inbox (30d)" : "IMAP Not Configured (.env)"}
                </button>
              </div>
              <div className="grid gap-2 md:grid-cols-4">
                <input
                  value={emailSender}
                  onChange={(e) => setEmailSender(e.target.value)}
                  placeholder="Sender (e.g. talent@razorpay.com)"
                  className="rounded-lg border border-slate-300 bg-slate-50 px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950"
                />
                <input
                  value={emailSubject}
                  onChange={(e) => setEmailSubject(e.target.value)}
                  placeholder="Subject (e.g. HackerRank Online Assessment from Stripe)"
                  className="rounded-lg border border-slate-300 bg-slate-50 px-3 py-1.5 text-xs md:col-span-2 dark:border-slate-700 dark:bg-slate-950"
                />
                <button
                  type="button"
                  onClick={() =>
                    runAction("Classifying recruitment email & updating tracker...", async () => {
                      const res = await syncApplicationsEmail({
                        student_id: activeResume?.student_id,
                        mode: "parse_text",
                        sender: emailSender,
                        subject: emailSubject,
                        body: emailBody,
                      });
                      setEmailSender("");
                      setEmailSubject("");
                      setEmailBody("");
                      if (res.matched_updates > 0) {
                        const u = res.updates[0];
                        setBanner({
                          type: "ok",
                          text: `Synced ${u.company_name} (${u.process_stage}) via ${u.source_platform}!`,
                        });
                      } else {
                        setBanner({ type: "err", text: "Email did not match an application confirmation, OA, interview, offer, or rejection pattern." });
                      }
                    })
                  }
                  disabled={Boolean(busy)}
                  className="rounded-lg border border-sky-500/40 bg-sky-500/10 px-3 py-1.5 font-semibold text-sky-500 hover:bg-sky-500/20 disabled:opacity-50"
                >
                  Parse Email &amp; Update Stage
                </button>
              </div>
              <textarea
                rows={2}
                value={emailBody}
                onChange={(e) => setEmailBody(e.target.value)}
                placeholder="Paste email snippet (optional if clear from subject)..."
                className="w-full rounded-lg border border-slate-300 bg-slate-50 px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950"
              />
            </div>

            <div className="space-y-3 rounded-xl border border-indigo-500/30 bg-white p-4 dark:border-indigo-500/30 dark:bg-slate-900">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="text-sm font-bold">Applied on LinkedIn, Naukri, Internshala, Instahyre, or Careers?</h2>
                  <p className="text-[11px] text-slate-500">
                    Paste any external application URL (or use the 1-click bookmarklet) to log today&apos;s applied date, track your stage in the process, and auto-schedule a follow-up reminder.
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => {
                    const bm = `javascript:void(window.open('${window.location.origin}/?track_url='+encodeURIComponent(location.href)+'&track_title='+encodeURIComponent(document.title),'_blank'))`;
                    navigator.clipboard.writeText(bm);
                    setBanner({
                      type: "ok",
                      text: "Copied 1-click Bookmarklet! Save it as a browser bookmark — click it on any LinkedIn/Naukri/Internshala/Instahyre page to log your application here.",
                    });
                  }}
                  className="inline-flex items-center gap-1 rounded-lg border border-indigo-500/40 bg-indigo-500/10 px-2.5 py-1.5 text-[11px] font-semibold text-indigo-500 hover:bg-indigo-500/20"
                >
                  <Copy className="h-3 w-3" /> Copy 1-Click Browser Bookmarklet
                </button>
              </div>
              <div className="grid gap-2 md:grid-cols-6">
                <input
                  value={extAppUrl}
                  onChange={(e) => setExtAppUrl(e.target.value)}
                  placeholder="Job URL (LinkedIn/Naukri/Instahyre...)"
                  className="rounded-lg border border-slate-300 bg-slate-50 px-3 py-1.5 text-xs md:col-span-2 dark:border-slate-700 dark:bg-slate-950"
                />
                <input
                  value={extAppCompany}
                  onChange={(e) => setExtAppCompany(e.target.value)}
                  placeholder="Company (auto from URL if empty)"
                  className="rounded-lg border border-slate-300 bg-slate-50 px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950"
                />
                <input
                  value={extAppRole}
                  onChange={(e) => setExtAppRole(e.target.value)}
                  placeholder="Role title"
                  className="rounded-lg border border-slate-300 bg-slate-50 px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950"
                />
                <select
                  value={extAppPlatform}
                  onChange={(e) => setExtAppPlatform(e.target.value)}
                  className="rounded-lg border border-slate-300 bg-slate-50 px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950"
                >
                  {["Auto-Detect", "LinkedIn", "Workday", "Unstop", "Instahyre", "Internshala", "Naukri", "Greenhouse", "Lever", "Company Careers"].map((p) => (
                    <option key={p} value={p}>{p}</option>
                  ))}
                </select>
                <div className="flex gap-1.5">
                  <select
                    value={extAppStage}
                    onChange={(e) => setExtAppStage(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 bg-slate-50 px-2 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950"
                  >
                    {PROCESS_STAGES.map((st) => <option key={st} value={st}>{st}</option>)}
                  </select>
                </div>
              </div>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2 text-xs text-slate-500">
                  <span>Auto-reminder in</span>
                  <select
                    value={extRemindDays}
                    onChange={(e) => setExtRemindDays(e.target.value)}
                    className="rounded border border-slate-300 bg-slate-50 px-2 py-1 text-xs dark:border-slate-700 dark:bg-slate-950"
                  >
                    <option value="3">3 days</option>
                    <option value="5">5 days</option>
                    <option value="7">7 days</option>
                  </select>
                </div>
                <button
                  onClick={() =>
                    runAction("Logging external application & reminder...", async () => {
                      const mappedStatus: ApplicationRecord["status"] =
                        extAppStage === "Saved"
                          ? "Saved"
                          : extAppStage === "Offer"
                          ? "Offer"
                          : extAppStage === "Rejected"
                          ? "Rejected"
                          : extAppStage.includes("Interview") || extAppStage === "Online Assessment" || extAppStage === "HR / Final Round"
                          ? "Interviewing"
                          : "Applied";
                      const created = await createApplication({
                        student_id: activeResume?.student_id,
                        company_name: extAppCompany.trim(),
                        role_title: extAppRole.trim(),
                        application_url: extAppUrl.trim() || undefined,
                        source_platform: extAppPlatform === "Auto-Detect" ? undefined : extAppPlatform,
                        status: mappedStatus,
                        process_stage: extAppStage,
                        auto_remind_days: Number(extRemindDays) || 5,
                      });
                      setExtAppUrl("");
                      setExtAppCompany("");
                      setExtAppRole("");
                      setBanner({
                        type: "ok",
                        text: `Logged ${created.company_name} (${created.source_platform}) · Stage: ${created.process_stage} · Follow-up reminder: ${created.follow_up_date || "Scheduled"}`,
                      });
                    })
                  }
                  disabled={Boolean(busy)}
                  className="rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-500 disabled:opacity-50"
                >
                  Log Applied Today + Reminder
                </button>
              </div>
            </div>

            {applications.length === 0 ? (
              <div className="rounded-xl border border-dashed border-slate-300 p-10 text-center text-xs text-slate-500 dark:border-slate-700">
                No tracked applications yet. Click <strong>Apply</strong> or <strong>Track</strong> on any role, or log an external application above.
              </div>
            ) : (
              applications.map((a) => {
                const stepperSteps = ["Saved", "Applied", "Online Assessment", "Interviewing", "Offer"];
                const activeStepIdx =
                  a.process_stage === "Offer"
                    ? 4
                    : a.process_stage === "Interviewing" || a.process_stage === "Technical Interview" || a.process_stage === "HR / Final Round"
                    ? 3
                    : a.process_stage === "Online Assessment"
                    ? 2
                    : a.status === "Applied" || a.process_stage === "Applied"
                    ? 1
                    : 0;

                return (
                  <div key={a.id} className="space-y-3 rounded-xl border border-slate-200 bg-white p-4 text-xs dark:border-slate-800 dark:bg-slate-900">
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div>
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="text-sm font-bold">{a.role_title}</span>
                          <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-semibold uppercase text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                            {a.source_platform}
                          </span>
                          {a.application_url && (
                            <a href={a.application_url} target="_blank" rel="noreferrer" className="text-[11px] text-indigo-500 hover:underline">
                              Open Link ↗
                            </a>
                          )}
                        </div>
                        <div className="mt-0.5 text-slate-500">
                          {a.company_name} · Applied: <strong>{a.applied_date || "Saved / Not yet submitted"}</strong> · Stage: <strong>{a.process_stage}</strong>
                        </div>
                        {a.follow_up_date && a.status !== "Offer" && a.status !== "Rejected" && (
                          <div className={`mt-1 inline-flex items-center gap-1 rounded px-2 py-0.5 text-[11px] font-semibold ${a.follow_up_due ? "bg-amber-500/15 text-amber-500" : "bg-sky-500/10 text-sky-500"}`}>
                            <Clock className="h-3 w-3" />
                            {a.days_until_follow_up !== null
                              ? a.days_until_follow_up < 0
                                ? `Follow-up ${Math.abs(a.days_until_follow_up)}d overdue (${a.follow_up_date})`
                                : a.days_until_follow_up === 0
                                ? `Follow-up due TODAY (${a.follow_up_date})`
                                : `Reminder in ${a.days_until_follow_up} days (${a.follow_up_date})`
                              : `Follow-up reminder: ${a.follow_up_date}`}
                          </div>
                        )}
                      </div>

                      <div className="flex flex-wrap items-center gap-2">
                        <select
                          value={a.process_stage || a.status}
                          onChange={(e) => {
                            const nextStage = e.target.value;
                            const nextStatus: ApplicationRecord["status"] =
                              nextStage === "Saved"
                                ? "Saved"
                                : nextStage === "Offer"
                                ? "Offer"
                                : nextStage === "Rejected"
                                ? "Rejected"
                                : nextStage.includes("Interview") || nextStage === "Online Assessment" || nextStage === "HR / Final Round"
                                ? "Interviewing"
                                : "Applied";
                            runAction("Updating stage...", async () => {
                              await updateApplication(a.id, { status: nextStatus, process_stage: nextStage });
                            });
                          }}
                          className="rounded-lg border border-slate-300 bg-slate-50 px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950"
                        >
                          {PROCESS_STAGES.map((s) => <option key={s} value={s}>{s}</option>)}
                        </select>
                        <input
                          type="date"
                          value={a.follow_up_date || ""}
                          onChange={(e) => runAction("Saving reminder date...", async () => { await updateApplication(a.id, { follow_up_date: e.target.value }); })}
                          className="rounded-lg border border-slate-300 bg-slate-50 px-2 py-1 text-xs dark:border-slate-700 dark:bg-slate-950"
                        />
                        <button
                          onClick={() =>
                            runAction(`Drafting follow-up for ${a.company_name}...`, async () => {
                              await generateOutreachDraft({
                                resume_id: activeResume?.id,
                                channel: "follow_up",
                                job_id: a.job_id || undefined,
                                recipient_name: a.recruiter_contact || "Hiring Team",
                                recipient_company: a.company_name,
                              });
                              setActiveNav("outreach");
                            })
                          }
                          className="rounded-lg border border-indigo-500/40 bg-indigo-500/10 px-2.5 py-1.5 font-semibold text-indigo-500 hover:bg-indigo-500/20"
                        >
                          Draft Follow-Up
                        </button>
                      </div>
                    </div>

                    {/* Visual Process Stepper */}
                    {a.status !== "Rejected" ? (
                      <div className="grid grid-cols-5 gap-1.5 pt-1">
                        {stepperSteps.map((stepName, idx) => (
                          <div key={stepName} className="space-y-1">
                            <div className={`h-1.5 rounded-full ${idx <= activeStepIdx ? "bg-indigo-600" : "bg-slate-200 dark:bg-slate-800"}`} />
                            <div className={`text-center text-[10px] ${idx === activeStepIdx ? "font-bold text-indigo-500" : "text-slate-400"}`}>
                              {stepName}
                            </div>
                          </div>
                        ))}
                      </div>
                    ) : (
                      <div className="rounded bg-rose-500/10 px-2.5 py-1 text-[11px] font-medium text-rose-500">
                        Application closed / Rejected
                      </div>
                    )}

                    {a.history && a.history.length > 0 && (
                      <div className="flex flex-wrap gap-2 border-t border-slate-100 pt-2 text-[10px] text-slate-400 dark:border-slate-800">
                        {a.history.slice(-4).map((ev, i) => (
                          <span key={i} className="rounded bg-slate-100 px-2 py-0.5 dark:bg-slate-950">
                            {ev.date}: {ev.note}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>
                );
              })
            )}
          </div>
        )}

        {/* 8. IIITDM JABALPUR COMMUNITY (PHASE 6) */}
        {activeNav === "community" && (
          <div className="grid gap-6 lg:grid-cols-3">
            <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
              <h2 className="text-sm font-semibold">Share Verified Opportunity</h2>
              <label className="flex items-center gap-2 rounded-lg border border-slate-200 p-2.5 text-xs dark:border-slate-800">
                <input
                  type="checkbox"
                  checked={optInShare}
                  onChange={(e) => {
                    const val = e.target.checked;
                    setOptInShare(val);
                    if (activeResume) updatePrivacyOptIn(activeResume.student_id, val);
                  }}
                />
                <span>Opt in to share my name (never email/resume)</span>
              </label>
              <input value={commTitle} onChange={(e) => setCommTitle(e.target.value)} placeholder="Role Title" className="w-full rounded-lg border border-slate-300 bg-slate-50 px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-950" />
              <input value={commCompany} onChange={(e) => setCommCompany(e.target.value)} placeholder="Company" className="w-full rounded-lg border border-slate-300 bg-slate-50 px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-950" />
              <input value={commLoc} onChange={(e) => setCommLoc(e.target.value)} placeholder="City" className="w-full rounded-lg border border-slate-300 bg-slate-50 px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-950" />
              <input value={commUrl} onChange={(e) => setCommUrl(e.target.value)} placeholder="Official Application URL" className="w-full rounded-lg border border-slate-300 bg-slate-50 px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-950" />
              <textarea rows={2} value={commNotes} onChange={(e) => setCommNotes(e.target.value)} placeholder="Notes for IIITDMJ peers..." className="w-full rounded-lg border border-slate-300 bg-slate-50 px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-950" />
              <button
                onClick={() =>
                  runAction("Posting verified opportunity...", async () => {
                    await createCommunityPost({ title: commTitle, company_name: commCompany, location: commLoc, application_url: commUrl, notes: commNotes });
                    setCommTitle(""); setCommCompany(""); setCommUrl(""); setCommNotes("");
                  })
                }
                className="w-full rounded-lg bg-indigo-600 px-3 py-2 text-xs font-semibold text-white hover:bg-indigo-500"
              >
                Verify & Share with IIITDMJ
              </button>
              {communityAnalytics && (
                <div className="rounded-lg bg-slate-50 p-3 text-[11px] dark:bg-slate-950">
                  <div className="font-semibold">Anonymous Campus Analytics</div>
                  <pre className="mt-1 overflow-auto text-[10px] text-slate-400">{JSON.stringify(communityAnalytics, null, 2)}</pre>
                </div>
              )}
            </div>

            <div className="space-y-3 lg:col-span-2">
              {communityPosts.map((cp) => (
                <div key={cp.id} className="flex items-center justify-between rounded-xl border border-slate-200 bg-white p-4 text-xs dark:border-slate-800 dark:bg-slate-900">
                  <div>
                    <div className="font-bold">{cp.title} — {cp.company_name}</div>
                    <div className="text-[11px] text-slate-500">Shared by {cp.author_alias} • {cp.location} • Status: {cp.verification_status}</div>
                    {cp.notes && <p className="mt-1 text-slate-400">{cp.notes}</p>}
                  </div>
                  <div className="flex items-center gap-2">
                    <button onClick={() => runAction("Upvoting...", async () => { await upvoteCommunityPost(cp.id); })} className="inline-flex items-center gap-1 rounded border border-slate-300 px-2 py-1 hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800">
                      <ThumbsUp className="h-3 w-3" /> {cp.upvotes}
                    </button>
                    <a href={cp.application_url} target="_blank" rel="noreferrer" className="rounded bg-indigo-600 px-2.5 py-1 font-medium text-white">Open</a>
                  </div>
                </div>
              ))}
              {communityPosts.length === 0 && (
                <div className="rounded-xl border border-dashed border-slate-300 p-10 text-center text-xs text-slate-500 dark:border-slate-700">
                  No community posts shared yet. Share the first verified opportunity on the left!
                </div>
              )}
            </div>
          </div>
        )}

        {/* 9. ADMIN, PRIVACY VAULT & AUDIT LOGS */}
        {activeNav === "admin" && (
          <div className="space-y-6">
            <div className="rounded-xl border border-emerald-500/30 bg-white p-5 dark:bg-slate-900">
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="flex items-center gap-2 text-sm font-semibold">
                    <ShieldCheck className="h-4 w-4 text-emerald-500" />
                    Zero-Training Privacy Vault &amp; Ephemeral Client Cache
                  </h2>
                  <p className="mt-0.5 text-xs text-slate-500">
                    Client state lives strictly in ephemeral sessionStorage (30-min TTL). User vault records are AES/HMAC encrypted at rest on the server for your private workspace only—never used to train AI models.
                  </p>
                </div>
                <span className="rounded-full border border-emerald-500/30 bg-emerald-500/15 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-500">
                  {privacyStatus?.encryption_at_rest.all_resumes_encrypted ? "100% Encrypted at Rest" : "AES/Fernet Vault Active"}
                </span>
              </div>
              {privacyStatus && (
                <div className="mb-4 grid gap-3 text-xs md:grid-cols-3">
                  <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 dark:border-slate-800 dark:bg-slate-950">
                    <div className="font-semibold text-slate-400">Server Encryption</div>
                    <div className="mt-1 font-bold text-emerald-500">{privacyStatus.encryption_at_rest.algorithm}</div>
                    <div className="mt-0.5 text-[11px] text-slate-500">
                      {privacyStatus.encryption_at_rest.resumes_encrypted}/{privacyStatus.encryption_at_rest.resumes_total} resumes encrypted
                    </div>
                  </div>
                  <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 dark:border-slate-800 dark:bg-slate-950">
                    <div className="font-semibold text-slate-400">AI Model Policy</div>
                    <div className="mt-1 font-bold text-indigo-500">
                      {privacyStatus.ai_training_policy.no_ai_training ? "Zero AI Model Training" : "Standard"}
                    </div>
                    <div className="mt-0.5 text-[11px] text-slate-500">Inference-only · Cross-user isolated</div>
                  </div>
                  <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 dark:border-slate-800 dark:bg-slate-950">
                    <div className="font-semibold text-slate-400">Client Browser Storage</div>
                    <div className="mt-1 font-bold text-sky-500">Temporary Session Cache Only</div>
                    <div className="mt-0.5 text-[11px] text-slate-500">Auto-clears on tab close or 30m TTL</div>
                  </div>
                </div>
              )}
              <div className="flex flex-wrap gap-2 text-xs">
                <button
                  onClick={() =>
                    runAction("Encrypting all user vault records at rest...", async () => {
                      const res = await encryptServerVault();
                      setBanner({
                        type: "ok",
                        text: `Encrypted vault updated (${res.records_processed.resumes} resumes, ${res.records_processed.applications} apps, ${res.records_processed.outreach_drafts} drafts).`,
                      });
                    })
                  }
                  className="rounded-lg bg-emerald-600 px-3 py-1.5 font-semibold text-white hover:bg-emerald-500"
                >
                  Encrypt All Vault Records
                </button>
                <button
                  onClick={() => {
                    const count = clearEphemeralClientCache();
                    setBanner({ type: "ok", text: `Cleared ${count} temporary client session cache item(s).` });
                  }}
                  className="rounded-lg border border-slate-300 px-3 py-1.5 font-medium hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
                >
                  Clear Ephemeral Client Cache
                </button>
                <button
                  onClick={() =>
                    runAction("Preparing your private vault export...", async () => {
                      const data = await exportPrivacyVault();
                      const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
                      const url = URL.createObjectURL(blob);
                      const a = document.createElement("a");
                      a.href = url;
                      a.download = "campushire_private_vault.json";
                      a.click();
                      URL.revokeObjectURL(url);
                      setBanner({ type: "ok", text: "Downloaded your private user-owned vault JSON." });
                    })
                  }
                  className="rounded-lg border border-indigo-500/40 bg-indigo-500/10 px-3 py-1.5 font-semibold text-indigo-500 hover:bg-indigo-500/20"
                >
                  Export My Private Vault (JSON)
                </button>
                <button
                  onClick={async () => {
                    if (
                      typeof window !== "undefined" &&
                      !window.confirm("DPDP Erasure: Permanently delete your account, resumes, outreach drafts, referral connections, and tracked applications?")
                    ) {
                      return;
                    }
                    await runAction("Permanently erasing your account and vault data...", async () => {
                      await purgeMyAccountData();
                      handleSignOut();
                    });
                  }}
                  disabled={Boolean(busy)}
                  className="inline-flex items-center gap-1 rounded-lg border border-rose-500/40 bg-rose-500/10 px-3 py-1.5 font-semibold text-rose-500 hover:bg-rose-500/20 disabled:opacity-50"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  Delete My Data & Account (DPDP)
                </button>
              </div>
            </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <div className="space-y-3 rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
              <h2 className="flex items-center gap-2 text-sm font-semibold">
                <AlertTriangle className="h-4 w-4 text-amber-500" />
                Opportunity Verification & Scam Audit Tester
              </h2>
              <input value={testTitle} onChange={(e) => setTestTitle(e.target.value)} className="w-full rounded-lg border border-slate-300 bg-slate-50 px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-950" />
              <input value={testCompany} onChange={(e) => setTestCompany(e.target.value)} className="w-full rounded-lg border border-slate-300 bg-slate-50 px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-950" />
              <input value={testUrl} onChange={(e) => setTestUrl(e.target.value)} className="w-full rounded-lg border border-slate-300 bg-slate-50 px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-950" />
              <textarea rows={3} value={testDesc} onChange={(e) => setTestDesc(e.target.value)} className="w-full rounded-lg border border-slate-300 bg-slate-50 px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-950" />
              <button
                onClick={() =>
                  runAction("Running fraud & legitimacy audit...", async () => {
                    const data = await verifyJobPayload({
                      title: testTitle,
                      company_name: testCompany,
                      application_url: testUrl,
                      source_url: testUrl,
                      description_text: testDesc,
                      source_platform: "unknown",
                    });
                    setTestResult(data);
                  })
                }
                disabled={Boolean(busy)}
                className="rounded-lg bg-amber-600 px-4 py-2 text-xs font-semibold text-white hover:bg-amber-500 disabled:opacity-50"
              >
                Run Fraud & Legitimacy Audit
              </button>
              {testResult && <pre className="overflow-auto rounded-lg bg-slate-950 p-3 text-[11px] text-emerald-400">{JSON.stringify(testResult, null, 2)}</pre>}
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
              <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold">
                <CheckCircle2 className="h-4 w-4 text-emerald-500" />
                Agent Orchestrator Logs ({runs.length})
              </h2>
              <div className="max-h-[450px] space-y-2 overflow-y-auto">
                {runs.map((r) => (
                  <div key={r.id} className="rounded-lg border border-slate-100 bg-slate-50 p-3 text-xs dark:border-slate-800 dark:bg-slate-950">
                    <div className="flex justify-between font-semibold">
                      <span className="text-indigo-500">{r.agent_name}</span>
                      <span className="text-slate-400">{r.status} • {r.duration_ms}ms</span>
                    </div>
                    <div className="mt-1 text-slate-600 dark:text-slate-300">{r.summary}</div>
                  </div>
                ))}
              </div>
            </div>
          </div>
          </div>
        )}
      </main>
    </div>
  );
}

function StatCard({ title, value, subtitle, icon }: { title: string; value: number; subtitle: string; icon: React.ReactNode }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
      <div className="flex items-center justify-between">
        <span className="text-xs font-medium text-slate-500 dark:text-slate-400">{title}</span>
        {icon}
      </div>
      <div className="mt-2 text-2xl font-bold">{value}</div>
      <div className="mt-0.5 text-[11px] text-slate-400">{subtitle}</div>
    </div>
  );
}

function SkillGroup({ title, items }: { title: string; items: string[] }) {
  return (
    <div>
      <h3 className="mb-1.5 text-xs font-semibold uppercase tracking-wider text-slate-400">{title}</h3>
      {items.length === 0 ? (
        <span className="text-xs text-slate-500">None stated</span>
      ) : (
        <div className="flex flex-wrap gap-1.5">
          {items.map((item) => (
            <span key={item} className="rounded-md border border-slate-200 bg-slate-50 px-2 py-0.5 text-xs dark:border-slate-700 dark:bg-slate-800">
              {item}
            </span>
          ))}
        </div>
      )}
    </div>
  );
}
