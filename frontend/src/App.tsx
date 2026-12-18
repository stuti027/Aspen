import { useEffect, useState } from "react";
import {
  ArrowLeft,
  ArrowRight,
  ArrowUpRight,
  BarChart3,
  Check,
  CircleAlert,
  Clock3,
  ExternalLink,
  FileText,
  FlaskConical,
  Globe2,
  LayoutGrid,
  LayoutDashboard,
  LoaderCircle,
  LogOut,
  Menu,
  Plus,
  ScanEye,
  ShieldCheck,
  Trash2,
  TriangleAlert,
  TrendingUp,
  X,
} from "lucide-react";
import featureIconsAsset from "./assets/footer-transparent.png";
import getStartedButtonAsset from "./assets/get_started.png";
import loginButtonAsset from "./assets/login.png";
import logoAsset from "./assets/logo.png";
import authLogoAsset from "./assets/logo-light.png";
import LandingPreview from "./components/LandingPreview";
import {
  Link,
  NavLink,
  Route,
  Routes,
  useLocation,
  useNavigate,
  useParams,
  useSearchParams,
} from "react-router-dom";
import { ApiError, aspenApi, API_BASE_URL } from "./api/aspen";
import type {
  ActionResult,
  AuthMode,
  FunctionalityCheck,
  FunctionalitySummary,
  FunctionalityTestConfig,
  OrchestrationResponse,
  RunKind,
  SavedTarget,
  SavedTestRun,
  StepAction,
  TestAgent,
  TestResponse,
  TestStep,
  UserProfile,
  WorkflowMode,
  UXFinding,
} from "./types/aspen";

const RUNS_KEY = "aspen.testRuns";
const TARGETS_KEY = "aspen.savedTargets";

function readStorage<T>(key: string, fallback: T): T {
  try {
    const stored = localStorage.getItem(key);
    return stored ? (JSON.parse(stored) as T) : fallback;
  } catch {
    return fallback;
  }
}

function saveStorage<T>(key: string, value: T) {
  localStorage.setItem(key, JSON.stringify(value));
}

function getRuns() {
  return readStorage<SavedTestRun[]>(getUserStorageKey(RUNS_KEY), []);
}

function getTargets() {
  return readStorage<SavedTarget[]>(getUserStorageKey(TARGETS_KEY), []);
}

function getUserStorageKey(key: string) {
  const email = localStorage.getItem("aspen.userEmail")?.trim().toLowerCase();
  return email ? `${key}.${encodeURIComponent(email)}` : key;
}

function clearSession() {
  localStorage.removeItem("access_token");
  localStorage.removeItem("aspen.userEmail");
}

function storeRun(kind: RunKind, url: string, response: SavedTestRun["response"]) {
  const outcome = response.status ?? "completed";
  const customResults = kind === "custom" ? (response as TestResponse).results ?? [] : [];
  const status = kind === "custom" && customResults.some((item) => item.status === "error")
    ? customResults.some((item) => item.status === "success") ? "partially_completed" : "failed"
    : outcome;
  const run: SavedTestRun = {
    id: `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
    kind,
    url,
    createdAt: new Date().toISOString(),
    status: String(status),
    response,
  };
  saveStorage(getUserStorageKey(RUNS_KEY), [run, ...getRuns()]);
  return run;
}

function Button({
  children,
  className = "",
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button className={`button ${className}`} {...props}>
      {children}
    </button>
  );
}

function Header({ minimal = false, landing = false }: { minimal?: boolean; landing?: boolean }) {
  const [menuOpen, setMenuOpen] = useState(false);
  const navigate = useNavigate();
  const token = localStorage.getItem("access_token");
  return (
    <header className="topbar">
      <Link to="/" className="brand" aria-label="Aspen home">
        {landing ? (
          <img className="landing-logo" src={logoAsset} alt="Aspen" />
        ) : (
          <img className="app-logo" src={logoAsset} alt="Aspen" />
        )}
      </Link>
      {!minimal && (
        <>
          <button
            type="button"
            className="mobile-menu"
            aria-label="Toggle navigation"
            onClick={() => setMenuOpen(!menuOpen)}
          >
            {menuOpen ? <X size={19} /> : <Menu size={19} />}
          </button>
          <nav className={`main-nav ${menuOpen ? "open" : ""}`}>
            <NavLink to="/home">Overview</NavLink>
            <NavLink to="/projects">Targets</NavLink>
            <NavLink to="/reports">Reports</NavLink>
          </nav>
          <div className="topbar-actions">
            {token ? (
              <button
                type="button"
                className="quiet-button"
                onClick={() => {
                  clearSession();
                  navigate("/");
                }}
              >
                <LogOut size={15} /> Sign out
              </button>
            ) : (
              <Link className="quiet-button" to="/login">
                Login
              </Link>
            )}
            <Link className="button button-dark topbar-cta" to="/tests/new">
              New test <ArrowUpRight size={15} />
            </Link>
          </div>
        </>
      )}
      {landing && <div className="landing-actions"><Link to="/login" className="landing-login" aria-label="Login"><img src={loginButtonAsset} alt="Login" /></Link><Link to="/signup" className="button button-dark topbar-cta">Get Started <ArrowRight size={14} /></Link></div>}
    </header>
  );
}

function PageFrame({ children }: { children: React.ReactNode }) {
  return (
    <div className="app-shell">
      <Header />
      <main className="page-content">{children}</main>
      <footer className="footer">
        <span>ASpen / Quality, considered.</span>
        <span>Built for better digital experiences.</span>
      </footer>
    </div>
  );
}

function StartPage() {
  return (
    <div className="landing-shell">
      <Header minimal landing />
      <main>
        <section className="landing-hero">
          <div className="landing-copy">
            <div className="landing-steps"><span>TEST</span><span>EXPLORE</span><span>IMPROVE</span></div>
            <h1>Smarter<br />testing for<br /><span>better</span> software</h1>
            <p>
              Aspen explores your software like a real user would. From how things
              work to how they feel, it helps you discover issues, understand the
              experience, and build with more confidence.
            </p>
            <Link to="/signup" className="landing-cta" aria-label="Get Started">
              <img src={getStartedButtonAsset} alt="" aria-hidden="true" />
            </Link>
            <div className="value-points">
              <img src={featureIconsAsset} alt="" aria-hidden="true" />
            </div>
          </div>
          <div className="landing-art">
            <span className="ambient-orb orb-yellow" />
            <span className="ambient-orb orb-blue" />
            <span className="ambient-orb orb-mint" />
            <span className="ambient-orb orb-peach" />
            <LandingPreview />
          </div>
        </section>
      </main>
    </div>
  );
}

function AuthPage({ mode }: { mode: "login" | "signup" | "forgot" }) {
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const navigate = useNavigate();
  const location = useLocation();
  const isSignup = mode === "signup";
  const isForgot = mode === "forgot";

  useEffect(() => {
    if (
      location.state
      && typeof location.state === "object"
      && "passwordReset" in location.state
      && location.state.passwordReset === true
    ) {
      setNotice("Your password has been reset. You can now sign in.");
      navigate("/login", { replace: true, state: null });
    }

    const fragment = new URLSearchParams(location.hash.slice(1));
    const accessToken = fragment.get("access_token");
    if (accessToken) {
      localStorage.setItem("access_token", accessToken);
      const email = fragment.get("email");
      if (email) localStorage.setItem("aspen.userEmail", email);
      navigate("/home", { replace: true });
      return;
    }

    const searchParams = new URLSearchParams(location.search);
    const oauthError = searchParams.get("oauth_error");
    const googleError = searchParams.get("google_error");
    const githubError = searchParams.get("github_error");
    const socialError = oauthError ?? googleError ?? githubError;
    if (socialError) {
      const messages: Record<string, string> = {
        not_configured: "This provider is not configured. Add its OAuth credentials to the backend environment.",
        cancelled: "Sign-in was cancelled.",
        state: "Sign-in expired or could not be verified. Please try again.",
        invalid_state: "Sign-in expired or could not be verified. Please try again.",
        account_conflict: "This provider account is associated with a different user. Contact support.",
        token_exchange_failed: "GitHub could not complete sign-in. Please try again.",
        no_email: "GitHub did not provide an email address for this account.",
        github_api_failed: "Could not retrieve your GitHub account details. Please try again.",
        db_error: "Your account could not be saved. Please try again.",
        failed: "Sign-in failed. Please try again.",
      };
      setError(messages[socialError] ?? messages.failed);
      navigate("/login", { replace: true });
    }
  }, [location.hash, location.search, navigate]);

  function startGitHubLogin() {
    setError("");
    setNotice("");
    window.location.assign(`${API_BASE_URL}/api/auth/github/login`);
  }

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setError("");
    setNotice("");
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
      setError("Enter a valid email address.");
      return;
    }
    if (!isForgot && password.length < 8) {
      setError("Password must be at least 8 characters.");
      return;
    }
    if (isSignup && !username.trim()) {
      setError("Enter a username.");
      return;
    }
    setBusy(true);
    try {
      if (isForgot) {
        await aspenApi.requestPasswordReset({ email });
        setNotice("If an account exists for that email, a password reset link is on its way.");
        return;
      }
      if (isSignup) await aspenApi.register({ email, password, username: username.trim() });
      const token = await aspenApi.login({ email, password });
      localStorage.setItem("access_token", token.access_token);
      localStorage.setItem("aspen.userEmail", email);
      navigate("/home");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Something went wrong. Please try again.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="auth-scene">
      <Link to="/" className="auth-back"><ArrowLeft size={18} />Back</Link>
      <main className="auth-center">
        <section className="auth-panel">
          <Link to="/" className="auth-brand" aria-label="Aspen home"><img className="auth-logo" src={authLogoAsset} alt="Aspen" /></Link>
          <form onSubmit={submit} className="auth-form">
            {isSignup && <label className="auth-field"><span className="sr-only">Username</span><input autoComplete="username" value={username} onChange={(event) => setUsername(event.target.value)} placeholder="username" required /></label>}
            <label className="auth-field"><span className="sr-only">Email address</span><input type="email" autoComplete="email" value={email} onChange={(event) => setEmail(event.target.value)} placeholder={isSignup ? "email" : "Email address"} required /></label>
            {!isForgot && <label className="auth-field"><span className="sr-only">Password</span><input type="password" autoComplete={isSignup ? "new-password" : "current-password"} value={password} onChange={(event) => setPassword(event.target.value)} placeholder="Password" minLength={8} required /></label>}
            {notice && <div role="status" className="auth-inline-notice">{notice}</div>}
            {error && <div role="alert" className="auth-inline-error"><CircleAlert size={15} />{error}</div>}
            <Button className="auth-submit" type="submit" disabled={busy}>{busy ? <><LoaderCircle className="spin" size={15} /> Please wait…</> : isForgot ? "Send reset link" : isSignup ? "Sign Up" : "Login"}</Button>
          </form>
          {!isSignup && !isForgot && <Link className="forgot-password" to="/forgot-password">Forgot password?</Link>}
          {!isForgot && <button type="button" className="github-auth-button" onClick={startGitHubLogin}>
            {isSignup ? "Sign up with GitHub" : "Login with GitHub"}
          </button>}
          <div className="auth-account-switch">
            {isForgot ? <>Remember your password? <Link to="/login">Login</Link></> : <>{isSignup ? "Already have an account?" : "Need an account?"} <Link to={isSignup ? "/login" : "/signup"}>{isSignup ? "Login" : "Sign up"}</Link></>}
          </div>
        </section>
      </main>
    </div>
  );
}

function ResetPasswordPage() {
  const [password, setPassword] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const token = searchParams.get("token") ?? "";

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setError("");
    if (password.length < 8) {
      setError("Password must be at least 8 characters.");
      return;
    }
    if (password !== confirmation) {
      setError("Passwords do not match.");
      return;
    }
    setBusy(true);
    try {
      await aspenApi.resetPassword({ token, password });
      navigate("/login", { replace: true, state: { passwordReset: true } });
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Something went wrong. Please try again.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="auth-scene">
      <Link to="/login" className="auth-back"><ArrowLeft size={18} />Back to login</Link>
      <main className="auth-center">
        <section className="auth-panel">
          <Link to="/" className="auth-brand" aria-label="Aspen home"><img className="auth-logo" src={authLogoAsset} alt="Aspen" /></Link>
          <form onSubmit={submit} className="auth-form">
            <label className="auth-field"><span className="sr-only">New password</span><input type="password" autoComplete="new-password" value={password} onChange={(event) => setPassword(event.target.value)} placeholder="New password" minLength={8} required /></label>
            <label className="auth-field"><span className="sr-only">Confirm new password</span><input type="password" autoComplete="new-password" value={confirmation} onChange={(event) => setConfirmation(event.target.value)} placeholder="Confirm new password" minLength={8} required /></label>
            {error && <div role="alert" className="auth-inline-error"><CircleAlert size={15} />{error}</div>}
            <Button className="auth-submit" type="submit" disabled={busy || !token}>{busy ? <><LoaderCircle className="spin" size={15} /> Please wait…</> : "Reset password"}</Button>
            {!token && <div role="alert" className="auth-inline-error"><CircleAlert size={15} />This reset link is invalid. Request a new one.</div>}
          </form>
          <div className="auth-account-switch"><Link to="/forgot-password">Request another reset link</Link></div>
        </section>
      </main>
    </div>
  );
}

function PageHeading({ kicker, title, description, children }: { kicker?: string; title: string; description?: string; children?: React.ReactNode }) {
  return <div className="page-heading"><div>{kicker && <div className="eyebrow">{kicker}</div>}<h1>{title}</h1>{description && <p>{description}</p>}</div>{children && <div className="heading-actions">{children}</div>}</div>;
}

function getSummary(runs: SavedTestRun[]) {
  if (!runs.length) {
    return { total: 0, passed: 0, issues: 0, successRate: 0 };
  }
  const passedRuns = runs.filter((run) => run.status === "completed");
  const issues = runs.reduce((total, run) => total + getIssueCount(run), 0);
  return {
    total: runs.length,
    passed: passedRuns.length,
    issues,
    successRate: runs.length ? Math.round((passedRuns.length / runs.length) * 100) : 100,
  };
}

function getResponse(run: SavedTestRun) {
  return run.response as TestResponse & OrchestrationResponse;
}

function getUIUXData(run: SavedTestRun) {
  const response = getResponse(run);
  if (run.kind === "uiux") return response as TestResponse;
  const orchestration = response.execution_results;
  const shared = orchestration?.shared_context?.completed_results?.uiux as TestResponse | undefined;
  if (shared) return shared;
  const entry = orchestration?.results?.find((item) => item.agent === "uiux")?.result as TestResponse | undefined;
  return entry;
}

function getFunctionalityData(run: SavedTestRun): TestResponse | undefined {
  const response = getResponse(run);
  if (run.kind === "custom" && Array.isArray(response.steps)) return response;
  const orchestration = response.execution_results;
  const shared = orchestration?.shared_context?.completed_results?.functionality as TestResponse | undefined;
  if (shared && Array.isArray(shared.steps)) return shared;
  const entry = orchestration?.results?.find((item) => item.agent === "functionality")?.result as TestResponse | undefined;
  return entry && Array.isArray(entry.steps) ? entry : undefined;
}

function getIssueCount(run: SavedTestRun) {
  const uiux = getUIUXData(run);
  const findings = uiux?.findings;
  if (findings) return findings.length;
  if (run.kind === "custom") {
    return ((getResponse(run).results as ActionResult[] | undefined) ?? []).filter((item) => item.status === "error").length;
  }
  if (run.kind === "orchestration") {
    return (getResponse(run).execution_results?.results ?? []).filter((item) => item.status === "failed").length;
  }
  return 0;
}

function HomePage() {
  const storedEmail = localStorage.getItem("aspen.userEmail");
  const [user, setUser] = useState<UserProfile | null>(null);
  const [profileError, setProfileError] = useState("");
  const [profileLoading, setProfileLoading] = useState(true);
  const navigate = useNavigate();

  useEffect(() => {
    let active = true;
    aspenApi.currentUser()
      .then((profile) => {
        if (!active) return;
        setUser(profile);
        localStorage.setItem("aspen.userEmail", profile.email);
        setProfileLoading(false);
      })
      .catch((reason: unknown) => {
        if (!active) return;
        if (reason instanceof ApiError && reason.status === 401) {
          clearSession();
          setUser(null);
          setProfileError("");
          setProfileLoading(false);
          navigate("/login", { replace: true });
          return;
        }
        setProfileError(reason instanceof Error ? reason.message : "Could not load account details.");
        setProfileLoading(false);
      });

    return () => {
      active = false;
    };
  }, [navigate]);

  const runs = user ? getRuns() : [];
  const summary = getSummary(runs);
  const displayName = user?.username?.trim() || user?.email.split("@")[0] || storedEmail?.split("@")[0] || "there";
  return (
    <div className="dashboard-shell">
      <header className="dashboard-topbar"><Link to="/" className="brand" aria-label="Aspen home"><img className="dashboard-logo" src={logoAsset} alt="Aspen" /></Link></header>
      <main className="dashboard-content">
        <div className="dashboard-welcome">
          <span>Welcome, <strong>{displayName}</strong></span>
          <h1>Let’s make better software today.</h1>
          <p>Run a new test, check your latest results, or pick up where you left off.</p>
          {user && <small className="dashboard-account-email">{user.email}</small>}
          {profileLoading && <small className="dashboard-account-email">Loading your account…</small>}
          {profileError && <p className="dashboard-profile-error" role="alert">Could not load account details: {profileError}</p>}
        </div>
        <section className="dashboard-actions">
          <Link to="/tests/new" className="dashboard-action">
            <span className="dashboard-action-icon icon-yellow"><Plus size={27} strokeWidth={1.8} /></span>
            <span className="dashboard-action-copy"><strong>New Test</strong><small>Test your application</small></span>
            <ArrowRight className="dashboard-action-arrow" size={20} />
          </Link>
          <Link to="/reports" className="dashboard-action">
            <span className="dashboard-action-icon icon-blue"><LayoutGrid size={23} strokeWidth={1.7} /></span>
            <span className="dashboard-action-copy"><strong>View Reports</strong><small>See all test reports</small></span>
            <ArrowRight className="dashboard-action-arrow" size={20} />
          </Link>
        </section>
        <section className="dashboard-metrics" aria-label="Test summary">
          <Metric label="Total Tests" value={summary.total} icon={<BarChart3 size={22} />} tone="blue" />
          <Metric label="Passed" value={summary.passed} icon={<Check size={16} strokeWidth={3} />} tone="mint" />
          <Metric label="Issues Found" value={summary.issues} icon={<TriangleAlert size={21} />} tone="orange" />
          <Metric label="Success Rate" value={`${summary.successRate}%`} icon={<TrendingUp size={21} />} tone="green" />
        </section>
      </main>
    </div>
  );
}

function Metric({ label, value, icon, tone }: { label: string; value: string | number; icon: React.ReactNode; tone: string }) {
  return <article className="dashboard-metric"><div><strong>{value}</strong><span>{label}</span></div><span className={`dashboard-metric-icon metric-${tone}`}>{icon}</span></article>;
}

function RunList({ runs, emptyText }: { runs: SavedTestRun[]; emptyText: string }) {
  if (!runs.length) return <div className="empty-state"><span className="empty-icon"><FileText size={20} /></span><strong>No runs yet</strong><p>{emptyText}</p><Link to="/tests/new" className="text-link">Run your first test <ArrowRight size={14} /></Link></div>;
  return <div className="run-list">{runs.map((run) => <Link className="run-row" key={run.id} to={`/reports/${run.id}`}><span className={`run-kind-icon ${run.status === "completed" ? "run-success" : "run-failed"}`}>{run.status === "completed" ? <Check size={16} /> : <CircleAlert size={16} />}</span><span className="run-main"><strong>{run.url}</strong><small>{kindLabel(run.kind)} · {new Date(run.createdAt).toLocaleString()}</small></span><span className={`status-tag ${run.status === "completed" ? "status-complete" : "status-failed"}`}>{run.status.replaceAll("_", " ")}</span><ArrowRight className="row-arrow" size={16} /></Link>)}</div>;
}

function kindLabel(kind: RunKind) {
  return kind === "uiux" ? "UI / UX review" : kind === "custom" ? "Functionality test" : "Orchestration";
}

function makeStep(action: StepAction, url: string): TestStep {
  if (action === "navigate") return { action, params: { url } };
  if (action === "click") return { action, params: { target: "" } };
  if (action === "fill") return { action, params: { selector: "", value: "" } };
  if (action === "assert_text") return { action, params: { text: "" } };
  if (action === "assert_url") return { action, params: { value: "" } };
  if (action === "wait") return { action, params: { milliseconds: "1000" } };
  return { action, params: { path: "static/test-evidence.png" } };
}

function TestRunnerPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const [search] = useSearchParams();
  const targets = getTargets();
  const presetId = search.get("preset");
  const selectedPreset = targets.find((target) => target.id === presetId);
  const state = location.state as { target?: string; preset?: SavedTarget["preset"] } | null;
  const preset = selectedPreset?.preset ?? state?.preset;
  const [url, setUrl] = useState(search.get("url") ?? selectedPreset?.url ?? state?.target ?? "");
  const [kind, setKind] = useState<RunKind>(preset?.kind ?? "custom");
  const [steps, setSteps] = useState<TestStep[]>(preset?.steps ?? []);
  const [workflowMode, setWorkflowMode] = useState<WorkflowMode>(
    preset?.workflowMode ?? (preset?.steps.length ? "custom" : "automated"),
  );
  const [selectedAgents, setSelectedAgents] = useState<TestAgent[]>(preset?.selectedAgents ?? ["functionality", "uiux"]);
  const [timeJumpMs, setTimeJumpMs] = useState(preset?.timeJumpMs ?? 1000);
  const [maxRetries, setMaxRetries] = useState(preset?.maxRetries ?? 1);
  const [authMode, setAuthMode] = useState<AuthMode>("none");
  const [testEmail, setTestEmail] = useState("");
  const [testPassword, setTestPassword] = useState("");
  const [testUsername, setTestUsername] = useState("");
  const [loginUrl, setLoginUrl] = useState("");
  const [signupUrl, setSignupUrl] = useState("");
  const [maxActions, setMaxActions] = useState(8);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const functionalitySelected = kind === "custom" || (kind === "orchestration" && selectedAgents.includes("functionality"));

  function updateStep(index: number, patch: Partial<TestStep>) {
    setSteps((current) => current.map((step, stepIndex) => stepIndex === index ? { ...step, ...patch, params: patch.params ?? step.params } : step));
  }

  function setStepAction(index: number, action: StepAction) {
    setSteps((current) => current.map((step, stepIndex) => stepIndex === index ? makeStep(action, url) : step));
  }

  function toggleAgent(agent: TestAgent) {
    setSelectedAgents((current) => current.includes(agent) ? current.filter((item) => item !== agent) : [...current, agent]);
  }

  async function runTest(event: React.FormEvent) {
    event.preventDefault();
    setError("");
    if (!isValidHttpUrl(url)) { setError("Enter a valid website URL beginning with http:// or https://."); return; }
    if (kind === "orchestration" && selectedAgents.length === 0) { setError("Select at least one agent for the orchestration run."); return; }
    if (functionalitySelected && workflowMode === "custom") {
      const stepError = validateCustomSteps(steps);
      if (stepError) { setError(stepError); return; }
    }
    setBusy(true);
    try {
      let response: SavedTestRun["response"];
      const functionalityConfig: FunctionalityTestConfig = {
        workflow_mode: workflowMode,
        ...(workflowMode === "custom" ? { custom_steps: steps } : {}),
        auth_mode: authMode,
        max_actions: Number(maxActions),
        ...(authMode !== "none" && testEmail.trim() ? { test_email: testEmail.trim() } : {}),
        ...(authMode !== "none" && testPassword ? { test_password: testPassword } : {}),
        ...(authMode !== "none" && testUsername.trim() ? { test_username: testUsername.trim() } : {}),
        ...(authMode !== "none" && loginUrl.trim() ? { login_url: loginUrl.trim() } : {}),
        ...(authMode === "register_and_login" && signupUrl.trim() ? { signup_url: signupUrl.trim() } : {}),
      };
      if (kind === "custom") {
        response = await aspenApi.runCustomTest({
          url,
          enable_time_simulation: false,
          time_jump_ms: 0,
          ...functionalityConfig,
        });
      } else if (kind === "uiux") {
        response = await aspenApi.runUIUXTest({ url });
      } else {
        response = await aspenApi.runOrchestrationTest({
          url,
          selected_agents: selectedAgents,
          functionality_steps: [],
          ...(selectedAgents.includes("functionality") ? { functionality_config: functionalityConfig } : {}),
          time_jump_ms: Number(timeJumpMs),
          max_retries: Number(maxRetries),
        });
      }
      const run = storeRun(kind, url, response);
      navigate(`/reports/${run.id}`);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "The test could not be completed.");
    } finally {
      setBusy(false);
    }
  }

  function saveCurrentPreset() {
    if (!isValidHttpUrl(url)) { setError("Enter a valid website URL before saving it."); return; }
    const name = window.prompt("Name this saved target:", new URL(url).hostname);
    if (!name?.trim()) return;
    const target: SavedTarget = {
      id: `${Date.now()}`,
      name: name.trim(),
      url,
      preset: { kind, steps: workflowMode === "custom" ? steps : [], workflowMode, selectedAgents, timeJumpMs: Number(timeJumpMs), maxRetries: Number(maxRetries) },
    };
    saveStorage(getUserStorageKey(TARGETS_KEY), [target, ...getTargets()]);
    setError("");
    window.alert("Target and test preset saved.");
  }

  return (
    <PageFrame>
      <PageHeading title="New test" description="Pick what you want to check, then add your website.">
        <Link to="/projects" className="button button-outline"><Globe2 size={15} /> Saved targets</Link>
      </PageHeading>
      <form className="test-layout" onSubmit={runTest}>
        <section className="test-form-panel">
          <div className="field-section"><label className="field-label" htmlFor="target-url">Website URL</label><div className="url-field"><Globe2 size={17} /><input id="target-url" type="url" required placeholder="https://example.com" value={url} onChange={(event) => setUrl(event.target.value)} /><button type="button" className="icon-button" title="Save target and preset" onClick={saveCurrentPreset}><Plus size={16} /></button></div><small>Use a public or locally accessible HTTP/HTTPS address.</small></div>
          <div className="field-section"><div className="field-label">Test type</div><div className="test-type-grid">
            <TestTypeCard active={kind === "custom"} icon={<FlaskConical size={18} />} title="Functionality" detail="Check real interactions" onClick={() => setKind("custom")} />
            <TestTypeCard active={kind === "uiux"} icon={<ScanEye size={18} />} title="UI / UX" detail="Review responsive quality" onClick={() => setKind("uiux")} />
            <TestTypeCard active={kind === "orchestration"} icon={<LayoutDashboard size={18} />} title="Orchestration" detail="Coordinate multiple agents" onClick={() => setKind("orchestration")} />
          </div></div>
          {functionalitySelected && <div className="field-section workflow-mode-selector">
            <label className="field-label" htmlFor="workflow-mode">Functionality workflow</label>
            <select id="workflow-mode" value={workflowMode} onChange={(event) => setWorkflowMode(event.target.value as WorkflowMode)}>
              <option value="automated">Automated Workflow</option>
              <option value="custom">Custom Workflow</option>
            </select>
            <small>{workflowMode === "automated"
              ? "Automatically check page rendering, safely explore interactive controls, and capture console/network errors. No manual steps are needed."
              : "Define the exact ordered actions and assertions to run on this website."}</small>
          </div>}
          {(kind === "custom" || kind === "orchestration") && <>
            {functionalitySelected && workflowMode === "custom" && <div className="field-section">
              <div className="section-title compact-title"><div><div className="field-label">Custom workflow steps</div><small>Steps run in the order shown, after opening the target URL.</small></div><Button type="button" className="button-small button-outline" onClick={() => setSteps((current) => [...current, makeStep("click", url)])}><Plus size={14} /> Add step</Button></div>
              {!steps.length && <div className="steps-placeholder">Add at least one navigation, interaction, wait, or assertion step.</div>}
              <div className="steps-list">{steps.map((step, index) => <StepEditor key={`${index}-${step.action}`} index={index} step={step} onChange={(patch) => updateStep(index, patch)} onActionChange={(action) => setStepAction(index, action)} onRemove={() => setSteps((current) => current.filter((_, stepIndex) => stepIndex !== index))} />)}</div>
            </div>}
            {kind === "orchestration" && <label className="compact-field">Time jump (milliseconds)<input type="number" min="0" step="1" value={timeJumpMs} onChange={(event) => setTimeJumpMs(Number(event.target.value))} /></label>}
            {functionalitySelected && workflowMode === "automated" && <details className="field-section functionality-options">
              <summary className="field-label">Automated crawl and authentication options</summary>
              <label className="compact-field">Maximum interactive actions
                <input type="number" min="1" max="12" value={maxActions} onChange={(event) => setMaxActions(Number(event.target.value))} />
              </label>
              <label className="compact-field">Authentication flow
                <select value={authMode} onChange={(event) => setAuthMode(event.target.value as AuthMode)}>
                  <option value="none">No authentication</option>
                  <option value="login">Login with a test account</option>
                  <option value="register_and_login">Register a test account and verify login</option>
                </select>
              </label>
              {authMode !== "none" && <>
                <label className="compact-field">Test email<input type="email" autoComplete="off" value={testEmail} onChange={(event) => setTestEmail(event.target.value)} placeholder={authMode === "register_and_login" ? "Generated if blank" : "test@example.com"} /></label>
                <label className="compact-field">Test password<input type="password" autoComplete="new-password" value={testPassword} onChange={(event) => setTestPassword(event.target.value)} placeholder={authMode === "register_and_login" ? "Generated if blank" : "Required for login"} /></label>
                {authMode === "register_and_login" && <label className="compact-field">Test username (optional)<input autoComplete="off" value={testUsername} onChange={(event) => setTestUsername(event.target.value)} placeholder="Generated if blank" /></label>}
                <label className="compact-field">Login URL (optional)<input value={loginUrl} onChange={(event) => setLoginUrl(event.target.value)} placeholder="Discovered from the target page or /login" /></label>
                {authMode === "register_and_login" && <label className="compact-field">Signup URL (optional)<input value={signupUrl} onChange={(event) => setSignupUrl(event.target.value)} placeholder="Discovered from the target page or /signup" /></label>}
                <small className="muted">Authentication and automatic interactions stay on the target origin. Only reversible, non-destructive controls are tested.</small>
              </>}
            </details>}
          </>}
          {kind === "orchestration" && <>
            <div className="field-section"><div className="field-label">Agents to run</div><div className="agent-options">{([
              ["functionality", "Functionality", "Validate the steps above"],
              ["time_simulation", "Time simulation", "Shift browser time"],
              ["uiux", "UI / UX", "Inspect three viewports"],
            ] as [TestAgent, string, string][]).map(([agent, title, detail]) => <label className="agent-option" key={agent}><input type="checkbox" checked={selectedAgents.includes(agent)} onChange={() => toggleAgent(agent)} /><span className="check-box"><Check size={12} /></span><span><strong>{title}</strong><small>{detail}</small></span></label>)}</div></div>
            <label className="compact-field">Maximum retries<input type="number" min="0" max="5" value={maxRetries} onChange={(event) => setMaxRetries(Number(event.target.value))} /></label>
          </>}
          {error && <div role="alert" className="inline-error"><CircleAlert size={16} />{error}</div>}
          <div className="run-submit"><span><ShieldCheck size={15} /> Results are saved in this browser.</span><Button type="submit" disabled={busy} className="button-dark">{busy ? <><LoaderCircle className="spin" size={16} /> Running…</> : <>Run test <ArrowRight size={16} /></>}</Button></div>
        </section>
        <aside className="runner-aside"><div className="aside-symbol"><ScanEye size={20} /></div><h3>What you’ll get</h3><p>Aspen runs the checks you choose and saves the results here for you to revisit.</p><div className="aside-list"><span><Check size={14} /> A clear result for each step</span><span><Check size={14} /> Screenshots for responsive checks</span><span><Check size={14} /> Practical notes on issues found</span></div><Link to="/reports" className="text-link">See your reports <ArrowRight size={14} /></Link></aside>
      </form>
    </PageFrame>
  );
}

function isValidHttpUrl(value: string) {
  try { const url = new URL(value); return url.protocol === "http:" || url.protocol === "https:"; } catch { return false; }
}

function validateCustomSteps(steps: TestStep[]) {
  if (!steps.length) return "Add at least one step for Custom Workflow.";
  for (const [index, step] of steps.entries()) {
    const number = index + 1;
    if (step.action === "navigate" && !isValidHttpUrl(step.params.url ?? "")) {
      return `Step ${number}: enter a valid HTTP or HTTPS URL.`;
    }
    if (step.action === "click" && !(step.params.target?.trim() || step.params.selector?.trim() || step.params.text?.trim())) {
      return `Step ${number}: enter a CSS selector or visible control text.`;
    }
    if (step.action === "fill" && !step.params.selector?.trim()) {
      return `Step ${number}: enter a CSS selector for the input.`;
    }
    if (step.action === "assert_text" && !step.params.text?.trim()) {
      return `Step ${number}: enter the text to assert.`;
    }
    if (step.action === "assert_url" && !step.params.value?.trim()) {
      return `Step ${number}: enter the expected URL text.`;
    }
    if (step.action === "wait") {
      const milliseconds = Number(step.params.milliseconds);
      if (!Number.isInteger(milliseconds) || milliseconds < 1 || milliseconds > 30000) {
        return `Step ${number}: wait must be between 1 and 30000 milliseconds.`;
      }
    }
  }
  return "";
}

function TestTypeCard({ active, icon, title, detail, onClick }: { active: boolean; icon: React.ReactNode; title: string; detail: string; onClick: () => void }) {
  return <button type="button" className={`test-type-card ${active ? "active" : ""}`} onClick={onClick}><span>{icon}</span><strong>{title}</strong><small>{detail}</small>{active && <Check size={14} className="type-check" />}</button>;
}

function StepEditor({ index, step, onChange, onActionChange, onRemove }: { index: number; step: TestStep; onChange: (patch: Partial<TestStep>) => void; onActionChange: (action: StepAction) => void; onRemove: () => void }) {
  const selector = step.params.selector ?? "";
  const setParam = (key: string, value: string) => onChange({ params: { ...step.params, [key]: value } });
  return <div className="step-editor"><span className="step-number">{String(index + 1).padStart(2, "0")}</span><div className="step-controls"><select aria-label={`Step ${index + 1} action`} value={step.action} onChange={(event) => onActionChange(event.target.value as StepAction)}><option value="navigate">Navigate</option><option value="click">Click</option><option value="fill">Fill</option><option value="assert_text">Assert text</option><option value="assert_url">Assert URL</option><option value="wait">Wait</option><option value="screenshot">Screenshot</option></select>
    {step.action === "navigate" && <input aria-label="Step URL" type="url" placeholder="https://example.com" value={step.params.url ?? ""} onChange={(event) => onChange({ params: { ...step.params, url: event.target.value } })} />}
    {step.action === "click" && <input aria-label="CSS selector or visible control text" placeholder="CSS selector or visible control text" value={step.params.target ?? step.params.text ?? selector} onChange={(event) => onChange({ params: { ...step.params, selector: "", text: "", target: event.target.value } })} />}
    {step.action === "fill" && <input aria-label="CSS selector" placeholder="CSS selector (e.g. #email)" value={selector} onChange={(event) => setParam("selector", event.target.value)} />}
    {step.action === "fill" && <input aria-label="Text value" placeholder="Text to enter" value={step.params.value ?? ""} onChange={(event) => setParam("value", event.target.value)} />}
    {step.action === "assert_text" && <input aria-label="Expected text" placeholder="Text expected on the page" value={step.params.text ?? ""} onChange={(event) => setParam("text", event.target.value)} />}
    {step.action === "assert_url" && <input aria-label="Expected URL text" placeholder="URL or path fragment" value={step.params.value ?? ""} onChange={(event) => setParam("value", event.target.value)} />}
    {step.action === "wait" && <input aria-label="Wait duration in milliseconds" type="number" min="1" max="30000" step="1" value={step.params.milliseconds ?? "1000"} onChange={(event) => setParam("milliseconds", event.target.value)} />}
    {step.action === "screenshot" && <input aria-label="Screenshot path" placeholder="Screenshot path" value={step.params.path ?? ""} onChange={(event) => onChange({ params: { ...step.params, path: event.target.value } })} />}
    </div><button type="button" className="icon-button remove-step" aria-label={`Remove step ${index + 1}`} onClick={onRemove}><Trash2 size={15} /></button></div>;
}

function ReportsPage() {
  const runs = getRuns();
  const [filter, setFilter] = useState<"all" | RunKind>("all");
  const filtered = filter === "all" ? runs : runs.filter((run) => run.kind === filter);
  return <PageFrame><PageHeading kicker="REPORTS" title="Reports" description="Choose a run to see the details, or start a new test."><Link to="/tests/new" className="button button-dark"><Plus size={16} /> New test</Link></PageHeading><div className="filter-row"><span>{runs.length} {runs.length === 1 ? "run" : "runs"}</span><div className="filter-tabs">{(["all", "custom", "uiux", "orchestration"] as const).map((value) => <button key={value} className={filter === value ? "selected" : ""} onClick={() => setFilter(value)}>{value === "all" ? "All runs" : kindLabel(value)}</button>)}</div></div><RunList runs={filtered} emptyText="No runs here yet. Try another filter or start a test." /></PageFrame>;
}

function ReportDetailPage() {
  const { runId } = useParams();
  const run = getRuns().find((item) => item.id === runId);
  if (!run) return <PageFrame><div className="not-found"><div className="eyebrow">REPORT NOT FOUND</div><h1>This run isn’t here.</h1><p>It may have been cleared from this browser.</p><Link to="/reports" className="button button-dark"><ArrowLeft size={15} /> Back to reports</Link></div></PageFrame>;

  const response = getResponse(run);
  const uiux = getUIUXData(run);
  const functionality = getFunctionalityData(run);
  const findings = uiux?.findings ?? [];
  const results = run.kind === "custom" ? response.results as ActionResult[] | undefined : response.execution_results?.results as ActionResult[] | undefined;
  const screenshot = (response as TestResponse).screenshot;
  const timestamp = (response as TestResponse).simulated_timestamp;
  const viewportList = uiux?.viewports ?? [];
  return <PageFrame>
    <div className="breadcrumbs"><Link to="/reports">Reports</Link><span>/</span><span>Run detail</span></div>
    <PageHeading kicker={kindLabel(run.kind).toUpperCase()} title="Run details" description={run.url}><Link to={run.url} target="_blank" rel="noreferrer" className="button button-outline"><ExternalLink size={15} /> Open target</Link></PageHeading>
    <section className="report-overview"><div className={`report-status-icon ${run.status === "completed" ? "run-success" : "run-failed"}`}>{run.status === "completed" ? <Check size={18} /> : <CircleAlert size={18} />}</div><div><span className={`status-tag ${run.status === "completed" ? "status-complete" : "status-failed"}`}>{run.status.replaceAll("_", " ")}</span><h2>{run.status === "completed" ? "Test run complete" : "Test run needs attention"}</h2><p>{new Date(run.createdAt).toLocaleString()} · {findings.length} UI/UX findings</p></div><div className="report-facts"><span>TEST METHOD<strong>{kindLabel(run.kind)}</strong></span><span>TARGET<strong>{new URL(run.url).hostname}</strong></span></div></section>
    {timestamp && <section className="timestamp-card"><Clock3 size={17} /><div><strong>Simulated browser time</strong><span>{timestamp} <span className="muted">· converted to UTC:</span> {formatUtc(timestamp)}</span></div></section>}
    {run.kind === "custom" && (functionality ? <FunctionalityReport response={functionality} /> : <section className="report-section"><SectionTitle title="Step results" label="FUNCTIONALITY" /><div className="result-steps">{(results ?? []).map((item, index) => <ResultStep key={`${index}-${item.action}`} item={item} index={index} />)}</div>{!results?.length && <p className="muted">No individual step results were returned.</p>}</section>)}
    {run.kind === "orchestration" && functionality && <FunctionalityReport response={functionality} />}
    {run.kind === "orchestration" && <section className="report-section"><SectionTitle title="Agent execution" label="ORCHESTRATION" /><div className="result-steps">{(results ?? []).map((item, index) => <OrchestrationStep key={`${index}-${item.agent}`} item={item} index={index} />)}</div></section>}
    {timestamp === null && run.kind === "custom" && <p className="muted time-note">No simulated timestamp was requested for this run.</p>}
    {uiux && <section className="report-section"><SectionTitle title="Responsive evidence" label="VIEWPORTS" /><div className="viewport-grid">{viewportList.map((viewport) => <article className="viewport-card" key={viewport.name}><div className="viewport-card-heading"><strong>{viewportLabel(viewport.name)}</strong><small>{viewport.width} × {viewport.height}</small></div><a href={normalizeScreenshot(viewport.screenshot)} target="_blank" rel="noreferrer" className="screenshot-frame"><img src={normalizeScreenshot(viewport.screenshot)} alt={`${viewport.name} viewport screenshot`} /><span><ExternalLink size={14} /> View full size</span></a><small className="viewport-findings">{viewport.finding_count ?? 0} findings</small></article>)}</div></section>}
    {screenshot && <section className="report-section"><SectionTitle title="Run screenshot" label="FUNCTIONALITY EVIDENCE" /><a className="single-screenshot" href={normalizeScreenshot(screenshot)} target="_blank" rel="noreferrer"><img src={normalizeScreenshot(screenshot)} alt="Screenshot captured during the test run" /></a></section>}
    {uiux && <section className="report-section"><SectionTitle title="Findings" label={`${findings.length} ITEMS`} /><FindingsBySeverity findings={findings} /></section>}
    {uiux?.llm_evaluation?.overall_summary && <section className="report-section summary-report"><SectionTitle title="Review summary" label="EXPLORATION" /><p>{uiux.llm_evaluation.overall_summary}</p>{uiux.llm_evaluation.strengths?.length ? <ul>{uiux.llm_evaluation.strengths.map((strength) => <li key={strength}>{strength}</li>)}</ul> : null}</section>}
  </PageFrame>;
}

function FunctionalityReport({ response }: { response: TestResponse }) {
  const summary = response.summary as FunctionalitySummary | undefined;
  const checks = response.steps ?? response.checks ?? [];
  return <section className="report-section">
    <SectionTitle title="Functional verification" label="FUNCTIONALITY" />
    {response.workflow_mode && <p className="muted">{response.workflow_mode === "automated" ? "Automated Workflow" : "Custom Workflow"}</p>}
    {summary && <div className="functionality-summary">
      <span><strong>{summary.passed}</strong> passed</span>
      <span><strong>{summary.failed}</strong> failed</span>
      <span><strong>{summary.skipped}</strong> skipped</span>
      <span><strong>{summary.console_error_count}</strong> console/page errors</span>
      <span><strong>{summary.network_error_count}</strong> network errors</span>
      <span>Authentication <strong>{summary.auth_status.replaceAll("_", " ")}</strong></span>
    </div>}
    {checks.length ? <div className="functionality-table-wrap"><table className="functionality-table">
      <thead><tr><th>Check</th><th>Status</th><th>Time</th><th>URLs</th><th>Errors / skip reason</th><th>Evidence</th></tr></thead>
      <tbody>{checks.map((check: FunctionalityCheck, index) => <tr key={`${index}-${check.name}`} className={`check-${check.status}`}>
        <td><strong>{check.name}</strong><small>{check.action_type} · {check.target}</small></td>
        <td><span className={`status-tag ${check.status === "failed" ? "status-failed" : check.status === "skipped" ? "status-skipped" : "status-complete"}`}>{check.status}</span></td>
        <td>{check.duration_ms} ms</td>
        <td><small>{check.url_before}</small><small>→ {check.url_after}</small></td>
        <td>{check.errors.length ? check.errors.map((error, errorIndex) => <small className="check-error" key={`${errorIndex}-${error}`}>{error}</small>) : check.reason ? <small>{check.reason}</small> : <small className="muted">None</small>}</td>
        <td>{check.screenshot ? <a href={normalizeScreenshot(check.screenshot)} target="_blank" rel="noreferrer" className="check-screenshot"><img src={normalizeScreenshot(check.screenshot)} alt={`Evidence for ${check.name}`} /></a> : <small className="muted">—</small>}</td>
      </tr>)}</tbody>
    </table></div> : <p className="muted">No functional checks were returned.</p>}
  </section>;
}

function normalizeScreenshot(value?: string) {
  if (!value) return "";
  if (/^https?:\/\//i.test(value)) return value;
  const path = value.replaceAll("\\", "/");
  const staticIndex = path.indexOf("/static/");
  if (staticIndex >= 0) return `${API_BASE_URL}${path.slice(staticIndex)}`;
  if (path.startsWith("static/")) return `${API_BASE_URL}/${path}`;
  return `${API_BASE_URL}/static/${path.split("/").pop()}`;
}

function formatUtc(value: string) {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "Unavailable" : `${date.toISOString().replace("T", " ").replace("Z", " UTC")}`;
}

function viewportLabel(name: string) {
  return name === "desktop" ? "Desktop" : name === "tablet" ? "Tablet" : name === "mobile" ? "Mobile" : name;
}

function SectionTitle({ title, label }: { title: string; label: string }) {
  return <div className="section-title report-section-title"><div><div className="eyebrow">{label}</div><h2>{title}</h2></div></div>;
}

function ResultStep({ item, index }: { item: ActionResult; index: number }) {
  const failed = item.status === "error" || item.status === "failed";
  const skipped = item.status === "skipped";
  const label = typeof item.name === "string" ? item.name : item.action ?? item.agent ?? `Agent ${index + 1}`;
  return <div className="result-step"><span className={`run-kind-icon ${failed ? "run-failed" : skipped ? "" : "run-success"}`}>{failed || skipped ? <CircleAlert size={15} /> : <Check size={15} />}</span><div><strong>{label}</strong><small>{item.message ?? item.error ?? (typeof item.url === "string" ? item.url : item.status ?? "Completed")}</small></div><span className={`status-tag ${failed ? "status-failed" : skipped ? "status-skipped" : "status-complete"}`}>{item.status ?? "completed"}</span></div>;
}

function OrchestrationStep({ item, index }: { item: ActionResult; index: number }) {
  const result = item.result as Record<string, unknown> | null;
  const steps = Array.isArray(item.result)
    ? item.result.filter(isActionResult)
    : result
      ? [
          ...(Array.isArray(result.steps) ? result.steps.filter(isActionResult) : []),
          ...(Array.isArray(result.results) ? result.results.filter(isActionResult) : []),
        ]
      : [];
  return <div className="orchestration-result"><ResultStep item={item} index={index} />{steps.length > 0 && <div className="nested-results">{steps.map((step, stepIndex) => <ResultStep key={`${stepIndex}-${step.action}`} item={step} index={stepIndex} />)}</div>}</div>;
}

function isActionResult(value: unknown): value is ActionResult {
  return typeof value === "object" && value !== null;
}

function findingViewportLabel(name: string) {
  const resolutions: Record<string, string> = {
    desktop: "Desktop · 1440 × 900",
    tablet: "Tablet · 768 × 1024",
    mobile: "Mobile · 390 × 844",
  };
  return resolutions[name] ?? name;
}

function FindingsBySeverity({ findings }: { findings: UXFinding[] }) {
  if (!findings.length) return <div className="no-findings"><Check size={17} /><span>No UI/UX findings were reported for this run.</span></div>;
  const severityOrder = ["critical", "high", "medium", "low"];
  const grouped = severityOrder.map((severity) => [severity, findings.filter((finding) => finding.severity?.toLowerCase() === severity)] as const).filter(([, items]) => items.length);
  const other = findings.filter((finding) => !severityOrder.includes((finding.severity ?? "").toLowerCase()));
  if (other.length) grouped.push(["other", other]);
  return <div className="finding-groups">{grouped.map(([severity, items]) => <div className="finding-group" key={severity}><div className={`severity-heading severity-${severity}`}><span className="severity-dot" />{severity} <small>{items.length}</small></div>{items.map((finding, index) => <article className="finding-card" key={`${finding.title}-${index}`}><div className="finding-heading"><h3>{finding.title ?? finding.category ?? "Quality finding"}</h3><span className="finding-viewports">{(finding.viewports ?? (finding.viewport ? [finding.viewport] : [])).map(findingViewportLabel).join(" · ") || "Multiple viewports"}</span></div><p>{finding.description}</p>{finding.evidence && <blockquote>{finding.evidence}</blockquote>}{finding.recommendation && <div className="recommendation"><strong>Suggested improvement</strong><span>{finding.recommendation}</span></div>}{finding.screenshot && <a className="finding-image" href={normalizeScreenshot(finding.screenshot)} target="_blank" rel="noreferrer"><img src={normalizeScreenshot(finding.screenshot)} alt={`Evidence for ${finding.title ?? "finding"}`} /><span><ExternalLink size={13} /> Evidence screenshot</span></a>}</article>)}</div>)}</div>;
}

function ProjectsPage() {
  const [targets, setTargets] = useState(getTargets());
  const [name, setName] = useState("");
  const [url, setUrl] = useState("");
  const [error, setError] = useState("");
  const navigate = useNavigate();
  function addTarget(event: React.FormEvent) {
    event.preventDefault();
    if (!isValidHttpUrl(url)) { setError("Enter a valid HTTP or HTTPS website URL."); return; }
    const target: SavedTarget = { id: `${Date.now()}`, name: name.trim() || new URL(url).hostname, url, preset: { kind: "custom", steps: [], selectedAgents: ["functionality", "uiux"], timeJumpMs: 1000, maxRetries: 1 } };
    const next = [target, ...targets];
    setTargets(next);
    saveStorage(getUserStorageKey(TARGETS_KEY), next);
    setName(""); setUrl(""); setError("");
  }
  function removeTarget(id: string) {
    const next = targets.filter((target) => target.id !== id);
    setTargets(next); saveStorage(getUserStorageKey(TARGETS_KEY), next);
  }
  return <PageFrame><PageHeading kicker="YOUR WEBSITE LIBRARY" title="Saved targets" description="Keep the websites you test close at hand." /><div className="project-layout"><section className="target-list">{targets.length ? targets.map((target) => <article key={target.id} className="target-card"><span className="target-icon"><Globe2 size={18} /></span><div className="target-info"><strong>{target.name}</strong><a href={target.url} target="_blank" rel="noreferrer">{target.url} <ExternalLink size={12} /></a><small>{target.preset.workflowMode === "custom" ? `Custom Workflow · ${target.preset.steps.length} steps` : "Automated Workflow"} preset</small></div><div className="target-actions"><button type="button" className="icon-button" aria-label={`Delete ${target.name}`} onClick={() => removeTarget(target.id)}><Trash2 size={15} /></button><Button className="button-outline button-small" onClick={() => navigate(`/tests/new?preset=${encodeURIComponent(target.id)}`)}>Launch preset <ArrowRight size={14} /></Button></div></article>) : <div className="empty-state"><span className="empty-icon"><Globe2 size={20} /></span><strong>No saved targets</strong><p>Save a website and a test preset to launch it again in one click.</p></div>}</section><aside className="save-target-card"><div className="aside-symbol"><Plus size={20} /></div><h3>Add a target</h3><p>Save a website to your library. You can build and save a detailed test preset from the test runner.</p><form className="form-stack" onSubmit={addTarget}><label>Target name<input value={name} onChange={(event) => setName(event.target.value)} placeholder="My website" /></label><label>Website URL<input type="url" required value={url} onChange={(event) => setUrl(event.target.value)} placeholder="https://example.com" /></label>{error && <div role="alert" className="inline-error"><CircleAlert size={15} />{error}</div>}<Button type="submit" className="button-dark">Save target <ArrowRight size={15} /></Button></form></aside></div></PageFrame>;
}

function NotFound() {
  return <PageFrame><div className="not-found"><div className="eyebrow">PAGE NOT FOUND</div><h1>That page isn’t here.</h1><p>Let’s get you back to your Aspen workspace.</p><Link to="/home" className="button button-dark">Go to overview <ArrowRight size={15} /></Link></div></PageFrame>;
}

export default function App() {
  return <Routes>
    <Route path="/" element={<StartPage />} />
    <Route path="/login" element={<AuthPage mode="login" />} />
    <Route path="/signup" element={<AuthPage mode="signup" />} />
    <Route path="/forgot-password" element={<AuthPage mode="forgot" />} />
    <Route path="/reset-password" element={<ResetPasswordPage />} />
    <Route path="/home" element={<HomePage />} />
    <Route path="/tests/new" element={<TestRunnerPage />} />
    <Route path="/reports" element={<ReportsPage />} />
    <Route path="/reports/:runId" element={<ReportDetailPage />} />
    <Route path="/projects" element={<ProjectsPage />} />
    <Route path="*" element={<NotFound />} />
  </Routes>;
}
