export const API_BASE =
  typeof window !== "undefined"
    ? "/api/v1"
    : process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000/api/v1";

export interface ProjectItem {
  title: string;
  description: string;
  technologies: string[];
}

export interface StructuredResumeProfile {
  full_name: string | null;
  email: string | null;
  phone: string | null;
  institution: string | null;
  degree: string | null;
  branch: string | null;
  graduation_year: number | null;
  cgpa: string | null;
  programming_languages: string[];
  frameworks_and_tools: string[];
  domains_and_concepts: string[];
  projects: ProjectItem[];
  achievements: string[];
  certifications: string[];
  preferred_locations: string[];
  availability_duration: string | null;
  target_roles: string[];
}

export interface ResumeRecord {
  id: string;
  student_id: string;
  filename: string;
  file_type: string;
  structured_profile: StructuredResumeProfile;
  embedding_dimension: number;
  embedding_provider: string;
  parser_warnings: string[];
  created_at: string;
}

export interface JobRecord {
  id: string;
  title: string;
  role_category: string;
  company_name: string;
  company_domain: string | null;
  location: string;
  is_remote_india: boolean;
  employment_type: string;
  internship_duration: string | null;
  stipend_text: string | null;
  eligibility_criteria: string | null;
  eligible_grad_years: number[];
  required_skills: string[];
  description_text: string;
  application_deadline: string | null;
  application_url: string;
  source_url: string;
  source_platform: string;
  verification_status: "Verified" | "Listed" | "Unverified" | "Expired";
  verification_notes: string[];
  is_suspicious: boolean;
  discovered_at: string;
  last_verified_at: string | null;
}

export interface JobMatchRecord {
  id: string;
  resume_id: string;
  job_id: string;
  total_score: number;
  skill_score: number;
  project_score: number;
  role_score: number;
  eligibility_score: number;
  location_score: number;
  weights_used: Record<string, number>;
  match_reasons: string[];
  missing_skills: string[];
  eligibility_concerns: string[];
  recommended_prep: string[];
  priority: "High" | "Medium" | "Low";
  disclaimer: string;
  job?: JobRecord;
}

export interface StartupRecord {
  id: string;
  name: string;
  website: string;
  city: string;
  sector: string;
  product_description: string | null;
  founders: string[];
  engineering_leadership: string[];
  tech_stack: string[];
  careers_url: string | null;
  public_recruiting_contact: string | null;
  source_url: string;
  skill_overlap_score: number;
  matching_skills: string[];
  open_jobs_count: number;
}

export interface ReferralNetworkSummary {
  total_connections: number;
  category_counts: Record<string, number>;
  top_companies: {
    company: string;
    connections: number;
    open_jobs_count: number;
    categories: Record<string, number>;
  }[];
}

export interface LinkedInImportSummary {
  resume_id: string;
  student_id: string;
  full_name: string;
  graduation_year: number | null;
  connections_imported: number;
  followed_companies_count: number;
  followed_companies_sample: string[];
  applications_imported: number;
  referral_matches_count: number;
  matches_computed: number;
}

export interface ReferralMatchRecord {
  id: string;
  connection: {
    id: string;
    full_name: string;
    company: string;
    position: string;
    profile_url: string;
    search_url?: string | null;
    email: string | null;
    category: string;
    relationship_context: string | null;
  };
  company_name: string;
  job_id: string | null;
  relevance_score: number;
  score_breakdown: Record<string, number>;
  rationale: string;
}

export interface OutreachDraftRecord {
  id: string;
  channel: string;
  recipient_name: string;
  recipient_role: string;
  recipient_company: string;
  subject: string | null;
  body: string;
  approval_status: string;
  approved_at: string | null;
  created_at: string;
}

export interface ApplicationHistoryEvent {
  date: string;
  stage: string;
  platform?: string;
  note: string;
}

export interface ApplicationRecord {
  id: string;
  student_id: string;
  job_id: string | null;
  company_name: string;
  role_title: string;
  source_platform: string;
  application_url: string | null;
  status: "Saved" | "Applied" | "Interviewing" | "Offer" | "Rejected";
  process_stage: string;
  applied_date: string | null;
  recruiter_contact: string | null;
  referral_status: string;
  interview_date: string | null;
  follow_up_date: string | null;
  follow_up_due: boolean;
  days_until_follow_up: number | null;
  next_action: string | null;
  history: ApplicationHistoryEvent[];
  notes: string;
  created_at: string;
  updated_at: string;
}

export interface CommunityPostRecord {
  id: string;
  author_alias: string;
  title: string;
  company_name: string;
  location: string;
  role_category: string;
  application_url: string;
  verification_status: string;
  notes: string;
  upvotes: number;
  created_at: string;
}

export interface AgentRunRecord {
  id: string;
  agent_name: string;
  status: string;
  summary: string;
  source_references: string[];
  duration_ms: number;
  created_at: string;
}

const AUTH_TOKEN_KEY = "campushire_session_token";

export function getAuthToken(): string | null {
  if (typeof window === "undefined") return null;
  try {
    return window.sessionStorage.getItem(AUTH_TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setAuthToken(token: string | null): void {
  if (typeof window === "undefined") return;
  try {
    if (token) window.sessionStorage.setItem(AUTH_TOKEN_KEY, token);
    else window.sessionStorage.removeItem(AUTH_TOKEN_KEY);
  } catch {
    // Ignore
  }
}

export interface AuthStudent {
  id: string;
  full_name: string;
  email: string | null;
  college: string | null;
  degree: string | null;
  branch: string | null;
  graduation_year: number | null;
  role: string;
  dpdp_consent_given: boolean;
  dpdp_consent_at: string | null;
  opt_in_community_share: boolean;
}

export interface AuthSessionResponse {
  access_token: string;
  token_type: string;
  student: AuthStudent;
}

async function reqJson<T>(url: string, init?: RequestInit): Promise<T> {
  const token = getAuthToken();
  const headers = new Headers(init?.headers || {});
  if (token && !headers.has("Authorization")) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  const res = await fetch(url, { cache: "no-store", ...init, headers });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: `HTTP ${res.status}` }));
    throw new Error(err.detail || `Request failed (${res.status})`);
  }
  return res.json();
}

export const registerAccount = (payload: {
  full_name: string;
  email: string;
  password: string;
  college: string;
  branch: string;
  graduation_year: number;
  dpdp_consent_given: boolean;
}) =>
  reqJson<AuthSessionResponse>(`${API_BASE}/auth/register`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });

export const loginAccount = (payload: { email: string; password: string }) =>
  reqJson<AuthSessionResponse>(`${API_BASE}/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });

export const startDemoSession = (dpdpConsent = true) =>
  reqJson<AuthSessionResponse>(`${API_BASE}/auth/demo-session?dpdp_consent_given=${dpdpConsent ? "true" : "false"}`, {
    method: "POST",
  });

export const fetchCurrentStudent = () => reqJson<AuthStudent>(`${API_BASE}/auth/me`);

export const fetchHealth = () => reqJson<{ status: string; embedding_provider?: string; counts?: Record<string, number> }>(`${API_BASE}/health`);
export const listResumes = () => reqJson<ResumeRecord[]>(`${API_BASE}/resumes`);
export const seedDemoResume = () => reqJson<ResumeRecord>(`${API_BASE}/resumes/seed-demo`, { method: "POST" });
export const uploadResumeFile = (formData: FormData) => reqJson<ResumeRecord>(`${API_BASE}/resumes/upload`, { method: "POST", body: formData });

export interface TailorResumeResponse {
  target_company: string;
  target_role: string;
  compute_device: { device: string; nvidia_gpu_active: boolean; label: string };
  llm_provider: string;
  ats_score: number;
  keyword_match_score: number;
  semantic_alignment_score: number;
  ats_format_score: number;
  matched_keywords: string[];
  missing_keywords: string[];
  ats_recommendations: string[];
  disclaimer: string;
  tailored_resume: {
    full_name: string;
    header_line: string;
    tailored_summary: string;
    education: string;
    prioritized_skills: Record<string, string[]>;
    tailored_projects: {
      title: string;
      description: string;
      technologies: string[];
      relevance_score: number;
      bullets: string[];
      extracted_kpis?: string[];
      has_verified_kpi?: boolean;
      kpi_prompt?: string | null;
    }[];
    certifications: string[];
    achievements: string[];
    ats_plain_text: string;
  };
}

export const tailorResumeForJob = (payload: {
  resume_id?: string;
  job_id?: string;
  job_title?: string;
  company_name?: string;
  job_description?: string;
}) =>
  reqJson<TailorResumeResponse>(`${API_BASE}/resumes/tailor`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });

export async function downloadTailoredResumeFile(format: "docx" | "pdf", tailored_resume: TailorResumeResponse["tailored_resume"]) {
  const token = getAuthToken();
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  if (token) headers.Authorization = `Bearer ${token}`;
  const res = await fetch(`${API_BASE}/resumes/tailor/export`, {
    method: "POST",
    headers,
    body: JSON.stringify({ format, tailored_resume }),
  });
  if (!res.ok) throw new Error(`Export failed (${res.status})`);
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  const slug = (tailored_resume.full_name || "ats_resume").toLowerCase().replace(/[^a-z0-9]+/g, "_");
  a.href = url;
  a.download = `${slug}_ats_tailored.${format}`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export const listJobs = (params?: { city?: string; verification_status?: string; hide_suspicious?: boolean; search?: string }) => {
  const sp = new URLSearchParams();
  if (params?.city && params.city !== "All") sp.set("city", params.city);
  if (params?.verification_status && params.verification_status !== "All") sp.set("verification_status", params.verification_status);
  if (params?.hide_suspicious) sp.set("hide_suspicious", "true");
  if (params?.search) sp.set("search", params.search);
  return reqJson<JobRecord[]>(`${API_BASE}/jobs?${sp.toString()}`);
};

export const discoverJobs = (payload: { cities: string[]; include_live_web: boolean; include_curated_seeds: boolean }) =>
  reqJson<Record<string, unknown>>(`${API_BASE}/jobs/discover`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });

export const verifyJobLive = (jobId: string) => reqJson<JobRecord>(`${API_BASE}/jobs/verify/${jobId}?check_live_url=true`, { method: "POST" });

export const computeMatches = (resumeId?: string) =>
  reqJson<JobMatchRecord[]>(`${API_BASE}/matches/compute`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ resume_id: resumeId }),
  });
export const listMatches = (resumeId?: string) =>
  reqJson<JobMatchRecord[]>(`${API_BASE}/matches${resumeId ? `?resume_id=${resumeId}` : ""}`);

export const listStartups = (city?: string) =>
  reqJson<StartupRecord[]>(`${API_BASE}/startups${city && city !== "All" ? `?city=${encodeURIComponent(city)}` : ""}`);
export const discoverStartups = (cities: string[], resumeId?: string, includeLiveWeb = false) =>
  reqJson<StartupRecord[]>(`${API_BASE}/startups/discover`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ cities, resume_id: resumeId, include_live_web: includeLiveWeb }),
  });

export const listReferrals = (params?: {
  student_id?: string;
  category?: string;
  q?: string;
  company?: string;
  only_matched_jobs?: boolean;
  limit?: number;
}) => {
  const sp = new URLSearchParams();
  if (params?.student_id) sp.set("student_id", params.student_id);
  if (params?.category && params.category !== "All") sp.set("category", params.category);
  if (params?.q) sp.set("q", params.q);
  if (params?.company) sp.set("company", params.company);
  if (params?.only_matched_jobs) sp.set("only_matched_jobs", "true");
  sp.set("limit", String(params?.limit ?? 150));
  return reqJson<ReferralMatchRecord[]>(`${API_BASE}/referrals?${sp.toString()}`);
};

export const fetchReferralSummary = (studentId?: string) =>
  reqJson<ReferralNetworkSummary>(`${API_BASE}/referrals/summary${studentId ? `?student_id=${encodeURIComponent(studentId)}` : ""}`);

export const importUploadedLinkedInZip = (fd: FormData) =>
  reqJson<LinkedInImportSummary>(`${API_BASE}/linkedin/import-zip`, { method: "POST", body: fd });

export interface ReferralLinkSearchResponse {
  job_url: string;
  resolved_company: string;
  resolved_role: string | null;
  total_network_matches: number;
  network_candidates: {
    connection_id: string;
    full_name: string;
    company: string;
    position: string;
    category: string;
    profile_url: string;
    search_url?: string | null;
    email: string | null;
    is_own_connection: boolean;
    referral_likelihood: number;
    why_refer: string;
  }[];
  startup_leadership: {
    name: string;
    founders: string[];
    engineering_leadership: string[];
    careers_url: string | null;
    public_recruiting_contact: string | null;
  } | null;
  linkedin_search_links: {
    label: string;
    query: string;
    why: string;
    url: string;
  }[];
  matching_open_jobs: JobRecord[];
}

export const findReferralsByLink = (payload: {
  job_url: string;
  company_name?: string;
  role_title?: string;
  student_id?: string;
  include_shared_network?: boolean;
}) =>
  reqJson<ReferralLinkSearchResponse>(`${API_BASE}/referrals/find-by-link`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });

export const seedDemoReferrals = () => reqJson<ReferralMatchRecord[]>(`${API_BASE}/referrals/seed-demo`, { method: "POST" });
export const importReferralsCsv = (fd: FormData) => reqJson<ReferralMatchRecord[]>(`${API_BASE}/referrals/import-csv`, { method: "POST", body: fd });

export const listOutreachDrafts = () => reqJson<OutreachDraftRecord[]>(`${API_BASE}/outreach`);
export const generateOutreachDraft = (payload: {
  resume_id?: string;
  channel: string;
  job_id?: string;
  startup_id?: string;
  connection_id?: string;
  recipient_name?: string;
  recipient_role?: string;
  recipient_company?: string;
}) =>
  reqJson<OutreachDraftRecord>(`${API_BASE}/outreach/draft`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
export const approveOutreachDraft = (id: string) => reqJson<OutreachDraftRecord>(`${API_BASE}/outreach/${id}/approve`, { method: "POST" });
export const rejectOutreachDraft = (id: string) => reqJson<OutreachDraftRecord>(`${API_BASE}/outreach/${id}/reject`, { method: "POST" });
export const updateOutreachDraft = (
  id: string,
  payload: { recipient_name?: string; recipient_role?: string; recipient_company?: string; subject?: string; body?: string },
) =>
  reqJson<OutreachDraftRecord>(`${API_BASE}/outreach/${id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });

export const listApplications = (studentId?: string) =>
  reqJson<ApplicationRecord[]>(`${API_BASE}/applications${studentId ? `?student_id=${encodeURIComponent(studentId)}` : ""}`);
export const createApplication = (payload: {
  student_id?: string;
  company_name: string;
  role_title: string;
  job_id?: string;
  source_platform?: string;
  application_url?: string;
  status?: string;
  process_stage?: string;
  applied_date?: string;
  follow_up_date?: string;
  auto_remind_days?: number;
  notes?: string;
}) =>
  reqJson<ApplicationRecord>(`${API_BASE}/applications`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
export const updateApplication = (id: string, payload: Partial<ApplicationRecord>) =>
  reqJson<ApplicationRecord>(`${API_BASE}/applications/${id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });

export const fetchEmailSyncStatus = () =>
  reqJson<{ imap_configured: boolean; imap_host: string; read_only: boolean }>(`${API_BASE}/applications/email-sync/status`);

export const syncApplicationsEmail = (payload: {
  student_id?: string;
  mode: "imap" | "parse_text";
  days_back?: number;
  sender?: string;
  subject?: string;
  body?: string;
}) =>
  reqJson<{
    scanned_emails: number;
    matched_updates: number;
    updates: {
      action: string;
      application_id: string;
      company_name: string;
      role_title: string;
      status: string;
      process_stage: string;
      source_platform: string;
      event_date: string;
    }[];
  }>(`${API_BASE}/applications/sync-email`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });

export const listCommunityPosts = () => reqJson<CommunityPostRecord[]>(`${API_BASE}/community/posts`);
export const createCommunityPost = (payload: { title: string; company_name: string; location: string; application_url: string; notes: string }) =>
  reqJson<CommunityPostRecord>(`${API_BASE}/community/posts`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
export const upvoteCommunityPost = (id: string) => reqJson<CommunityPostRecord>(`${API_BASE}/community/posts/${id}/upvote`, { method: "POST" });
export const fetchCommunityAnalytics = () => reqJson<Record<string, unknown>>(`${API_BASE}/community/analytics`);
export const updatePrivacyOptIn = (studentId: string, optIn: boolean) =>
  reqJson<{ student_id: string; opt_in_community_share: boolean }>(`${API_BASE}/students/${studentId}/privacy`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ opt_in_community_share: optIn }),
  });

export const runFullWorkflow = (resumeId?: string, includeLiveWeb = false) =>
  reqJson<Record<string, unknown>>(`${API_BASE}/workflow/run`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ resume_id: resumeId, include_live_web: includeLiveWeb, generate_top_drafts: 3 }),
  });

export const listAgentRuns = () => reqJson<AgentRunRecord[]>(`${API_BASE}/agents/runs`).catch(() => []);

// Ephemeral client temporary cache (sessionStorage only with 30-min TTL — never stored persistently)
const CACHE_PREFIX = "campushire_tmp_";
const DEFAULT_TTL_MS = 30 * 60 * 1000;

export function setSessionCache<T>(key: string, data: T, ttlMs = DEFAULT_TTL_MS): void {
  if (typeof window === "undefined") return;
  try {
    window.sessionStorage.setItem(
      `${CACHE_PREFIX}${key}`,
      JSON.stringify({ expiresAt: Date.now() + ttlMs, data })
    );
  } catch {
    // Ignore storage quota issues gracefully
  }
}

export function getSessionCache<T>(key: string): T | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = window.sessionStorage.getItem(`${CACHE_PREFIX}${key}`);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as { expiresAt: number; data: T };
    if (Date.now() > parsed.expiresAt) {
      window.sessionStorage.removeItem(`${CACHE_PREFIX}${key}`);
      return null;
    }
    return parsed.data;
  } catch {
    return null;
  }
}

export function clearEphemeralClientCache(): number {
  if (typeof window === "undefined") return 0;
  let cleared = 0;
  const keysToRemove: string[] = [];
  for (let i = 0; i < window.sessionStorage.length; i++) {
    const k = window.sessionStorage.key(i);
    if (k && k.startsWith(CACHE_PREFIX)) keysToRemove.push(k);
  }
  for (const k of keysToRemove) {
    window.sessionStorage.removeItem(k);
    cleared += 1;
  }
  return cleared;
}

export interface PrivacySecurityStatus {
  encryption_at_rest: {
    enabled: boolean;
    algorithm: string;
    encrypted_fields: string[];
    resumes_encrypted: number;
    resumes_total: number;
    all_resumes_encrypted: boolean;
  };
  storage_architecture: {
    client_browser: string;
    server_cloud_db: string;
    user_data_ownership: string;
  };
  ai_training_policy: {
    no_ai_training: boolean;
    inference_only: boolean;
    cross_user_isolation: boolean;
    description: string;
  };
  vault_counts: {
    resumes: number;
    outreach_drafts: number;
    applications: number;
  };
}

export interface InterviewPrepResponse {
  company_name: string;
  role_title: string;
  matched_skills: string[];
  missing_skill_gaps: string[];
  project_defense_questions: { project: string; question: string; why_asked: string }[];
  round_breakdown: string[];
  zero_training_notice: string;
}

export const fetchPrivacyStatus = () => reqJson<PrivacySecurityStatus>(`${API_BASE}/privacy/status`);
export const encryptServerVault = () =>
  reqJson<{ status: string; algorithm: string; records_processed: Record<string, number> }>(`${API_BASE}/privacy/encrypt-vault`, {
    method: "POST",
  });
export const exportPrivacyVault = () =>
  reqJson<Record<string, unknown>>(`${API_BASE}/privacy/export-vault`);
export const purgeMyAccountData = () =>
  reqJson<{ status: string; student_id: string; deleted: Record<string, number> }>(`${API_BASE}/privacy/purge`, {
    method: "DELETE",
  });

export const verifyJobPayload = (payload: Record<string, unknown>) =>
  reqJson<Record<string, unknown>>(`${API_BASE}/jobs/verify-payload`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
export const generateInterviewPrep = (payload: { resume_id?: string; job_id?: string; company_name?: string; job_title?: string }) =>
  reqJson<InterviewPrepResponse>(`${API_BASE}/interview/prep`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
