import { useState, type PropsWithChildren } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate, useSearchParams } from "react-router-dom";
import { Eye, EyeOff, FileText, Sparkles } from "lucide-react";
import { api, must } from "../lib/api";
import { Button, Card, ErrorState, Field, Input } from "../components/ui";
import { MotionProvider, MotionToggle, useLoop } from "../components/motion";
import { Logo } from "../components/brand/Logo";
import { brand } from "../components/brand/brand.config";
import { ThemeProvider, ThemeToggle } from "../components/theme";

import { useLoginParallax } from "./useLoginParallax";

const oauthErrors: Record<string, string> = {
  oauth_not_configured:
    "Institutional sign-in is not configured. Contact your administrator.",
  oauth_state:
    "Your sign-in session expired or could not be verified. Please try again.",
  oauth_denied:
    "Google sign-in was cancelled. You can try again or use your password.",
  institutional_only:
    "Use your university Google Workspace account to sign in.",
  hrmis_unavailable:
    "Employee verification is temporarily unavailable. Please try again later.",
  not_eligible:
    "An active HRMIS employee record is required for institutional sign-in.",
  account_disabled: "Your account is disabled. Contact your administrator.",
  oauth_conflict:
    "This Google identity could not be linked. Contact your administrator.",
  oauth_failed:
    "Institutional sign-in could not be completed. Please try again.",
};

function LoginScene({ children }: PropsWithChildren) {
  const { ref, active } = useLoop(true);
  useLoginParallax(ref, active);
  return (
    <main
      ref={ref}
      className="login-page"
      aria-label="Proposal Converter sign in"
      data-motion-active={active}
    >
      <div className="login-ambient-glow" aria-hidden="true" />
      <div className="login-floor" aria-hidden="true" />
      {children}
    </main>
  );
}

export function LoginBrand() {
  const { ref, active } = useLoop(true);
  return (
    <aside
      ref={ref}
      className="login-brand"
      aria-hidden="true"
      data-motion-active={active}
    >
      <div className="research-chip chip-abstract">Abstract</div>
      <div className="research-chip chip-methodology">Methodology</div>
      <div className="research-chip chip-hypothesis">H₀ rejected</div>
      <div className="login-brand-center">
        <Logo variant="full" size={400} className="login-full-logo" />
        <Logo
          variant="mark"
          artwork="mascot"
          size={56}
          className="login-mobile-logo"
        />
        <p className="brand-tagline">{brand.tagline}</p>
      </div>
      <div className="research-bars">
        <b />
        <b />
        <b />
      </div>
    </aside>
  );
}

function LoginFormBackdrop() {
  const { ref, active } = useLoop(true);
  return (
    <div
      ref={ref}
      className="login-form-backdrop"
      aria-hidden="true"
      data-motion-active={active}
    >
      <div className="login-ambient-orbit">
        <div />
      </div>
      <div className="login-ambient-document">
        <div className="login-ambient-float">
          <FileText size={26} strokeWidth={1.25} />
          <i />
          <i />
          <i />
        </div>
      </div>
      <div className="login-ambient-spark">
        <div className="login-ambient-float">
          <Sparkles size={28} strokeWidth={1.25} />
        </div>
      </div>
      <span className="login-ambient-dot dot-one" />
      <span className="login-ambient-dot dot-two" />
      <span className="login-ambient-dot dot-three" />
    </div>
  );
}

export default function Login() {
  const [search] = useSearchParams();
  const oauthErrorKey = search.get("oauth_error") || "";
  const oauthError = Object.hasOwn(oauthErrors, oauthErrorKey)
    ? oauthErrors[oauthErrorKey]
    : undefined;
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState<unknown>();
  const [busy, setBusy] = useState(false);
  const navigate = useNavigate();
  const client = useQueryClient();
  const providers = useQuery({
    queryKey: ["auth-providers"],
    queryFn: () => must(api.GET("/api/v1/auth/providers")),
    retry: false,
  });
  const google = providers.data?.providers?.find(
    (provider) => provider.id === "google",
  );
  return (
    <ThemeProvider userId="guest">
      <MotionProvider userId="guest">
        <LoginScene>
          <LoginBrand />
          <section className="login-form-panel" aria-labelledby="login-title">
            <LoginFormBackdrop />
            <Card className="login-card">
              <h1 id="login-title" className="text-2xl font-bold text-navy">
                Welcome back
              </h1>
              <p className="mb-7 mt-2 text-sm text-muted">
                Sign in to continue to your workspace.
              </p>
              <form
                className="space-y-5"
                onSubmit={async (e) => {
                  e.preventDefault();
                  setBusy(true);
                  setError(undefined);
                  try {
                    const user = await must(
                      api.POST("/api/v1/auth/login", {
                        body: { email, password },
                      }),
                    );
                    client.setQueryData(["me"], user);
                    navigate("/projects", { replace: true });
                  } catch (error) {
                    setError(error);
                  } finally {
                    setBusy(false);
                  }
                }}
              >
                {oauthError && (
                  <p
                    role="alert"
                    className="rounded-lg border border-danger-text/25 bg-danger-bg p-3 text-sm text-danger-text"
                  >
                    {oauthError}
                  </p>
                )}
                {!!error && <ErrorState error={error} />}
                <Field label="Email address" htmlFor="email">
                  <Input
                    id="email"
                    type="email"
                    autoComplete="username"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    required
                    maxLength={254}
                  />
                </Field>
                <Field label="Password" htmlFor="password">
                  <div className="password-field">
                    <Input
                      id="password"
                      type={showPassword ? "text" : "password"}
                      autoComplete="current-password"
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      required
                      maxLength={512}
                      className="pr-12"
                    />
                    <button
                      type="button"
                      className="password-toggle"
                      aria-label={
                        showPassword ? "Hide password" : "Show password"
                      }
                      aria-pressed={showPassword}
                      onClick={() => setShowPassword(!showPassword)}
                    >
                      {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
                    </button>
                  </div>
                </Field>
                <Button className="w-full" disabled={busy} aria-busy={busy}>
                  {busy ? "Signing in…" : "Sign in"}
                </Button>
              </form>
              {google && (
                <div className="oauth-options">
                  <div className="oauth-divider">Or sign in with</div>
                  <button
                    type="button"
                    className="google-signin"
                    onClick={() => location.assign(google.authorization_url)}
                  >
                    <img
                      src="/identity/google-g.png"
                      width="20"
                      height="20"
                      alt=""
                      aria-hidden="true"
                    />
                    Sign in with Google
                  </button>
                  <p className="mt-3 text-center text-xs text-muted">
                    Use your university employee account.
                  </p>
                </div>
              )}
            </Card>
            <p className="login-footer">
              From research evidence to community action.
            </p>
            <div className="login-preferences">
              <ThemeToggle compact />
              <MotionToggle compact />
            </div>
          </section>
        </LoginScene>
      </MotionProvider>
    </ThemeProvider>
  );
}
