import { useEffect, useRef, useState } from "react";
import { router, useLocalSearchParams, Link } from "expo-router";
import { View } from "react-native";
import * as Linking from "expo-linking";
import { Shell } from "@/components/investing/shell";
import {
  C,
  Txt,
  Card,
  Field,
  Button,
  Toggle,
  Notice,
  Badge,
} from "@/components/investing/ui";
import { supabase } from "@/lib/supabase";
import { usePlans } from "@/features/plan-store";
import {
  authRequestFeedback,
  passwordFeedback,
  resendSecondsRemaining,
} from "@/lib/auth-feedback";
// Share the short email retry cooldown across auth screens within this app session.
// It contains no credentials or email addresses; server rate limits remain authoritative.
let emailSentAt = 0;
export default function Auth() {
  const { mode } = useLocalSearchParams<{ mode: string }>();
  return <AuthForm key={mode} mode={mode} />;
}
function AuthForm({ mode }: { mode: string }) {
  const store = usePlans();
  const register = mode === "register",
    recovery = mode === "forgot-password",
    reset = mode === "reset-password",
    verify = mode === "verify";
  const sendsEmail = register || recovery || verify;
  const submitting = useRef(false);
  const [email, setEmail] = useState(""),
    [password, setPassword] = useState(""),
    [confirm, setConfirm] = useState(""),
    [show, setShow] = useState(false),
    [accepted, setAccepted] = useState(false),
    [error, setError] = useState(""),
    [message, setMessage] = useState(""),
    [busy, setBusy] = useState(false),
    [sentAt, setSentAt] = useState(() => emailSentAt),
    [now, setNow] = useState(Date.now);
  const cooldown = resendSecondsRemaining(sentAt, now);
  const validRecovery = !!store.session && store.recoverySession;
  const formEnabled = !!supabase && (!reset || validRecovery);
  useEffect(() => {
    if (!sentAt) return;
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [sentAt]);
  async function submit() {
    if (submitting.current) return;
    setError("");
    setMessage("");
    if (!supabase) {
      setError(
        "Account services are not available in this preview. You can continue without an account.",
      );
      return;
    }
    if (!reset && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
      setError("Enter a valid email address.");
      return;
    }
    if (
      !recovery &&
      !verify &&
      password.length < (register || reset ? 12 : 1)
    ) {
      setError(
        register || reset
          ? "Use at least 12 characters for your password."
          : "Enter your password.",
      );
      return;
    }
    if ((register || reset) && password !== confirm) {
      setError("Passwords must match.");
      return;
    }
    if (register && !accepted) {
      setError("Review and accept the educational scope and privacy terms.");
      return;
    }
    if (sendsEmail && resendSecondsRemaining(emailSentAt, Date.now()) > 0) {
      setError("Please wait before requesting another email.");
      return;
    }
    submitting.current = true;
    setBusy(true);
    try {
      const redirectTo = Linking.createURL("/auth/callback");
      if (recovery) {
        const { error } = await supabase.auth.resetPasswordForEmail(email, {
          redirectTo: `${redirectTo}?type=recovery`,
        });
        if (error) throw error;
        const sent = Date.now();
        emailSentAt = sent;
        setSentAt(sent);
        setNow(sent);
        setMessage(
          "If an account exists for that email, reset instructions are on their way. Check your inbox and spam folder.",
        );
      } else if (verify) {
        const { error } = await supabase.auth.resend({
          type: "signup",
          email,
          options: { emailRedirectTo: redirectTo },
        });
        if (error) throw error;
        const sent = Date.now();
        emailSentAt = sent;
        setSentAt(sent);
        setNow(sent);
        setMessage(
          "If verification is available for that address, a fresh link is on its way. Check your spam folder.",
        );
      } else if (reset) {
        if (!store.session || !store.recoverySession)
          throw Error("Open a valid recovery link first.");
        const { error } = await supabase.auth.updateUser({ password });
        if (error) throw error;
        await supabase.auth.signOut();
        setPassword("");
        setConfirm("");
        setMessage("Password updated. Sign in with your new password.");
      } else if (register) {
        const { data, error } = await supabase.auth.signUp({
          email,
          password,
          options: { emailRedirectTo: redirectTo },
        });
        if (error) throw error;
        setPassword("");
        setConfirm("");
        if (!data.session) {
          const sent = Date.now();
          emailSentAt = sent;
          setSentAt(sent);
          setNow(sent);
        }
        setMessage(
          data.session
            ? "Account created and signed in."
            : `Check ${email} for a confirmation link. Verification is complete only after opening a valid link.`,
        );
      } else {
        const { error } = await supabase.auth.signInWithPassword({
          email,
          password,
        });
        if (error)
          throw Error(
            "Unable to sign in. Check your details, verify your email, or reset your password.",
          );
        setPassword("");
        router.replace(store.draft ? "/plans/builder" : "/");
      }
    } catch (e) {
      const feedback = authRequestFeedback(e);
      setError(feedback.message);
      if (sendsEmail && feedback.rateLimited) {
        const sent = Date.now();
        emailSentAt = sent;
        setSentAt(sent);
        setNow(sent);
      }
    } finally {
      submitting.current = false;
      setBusy(false);
    }
  }
  const title = register
    ? "A little clarity starts here."
    : recovery
      ? "Let’s get you back in."
      : reset
        ? "A fresh start for your password."
        : verify
          ? "Your inbox is the next step."
          : "Welcome back.";
  if (
    ![
      "register",
      "sign-in",
      "forgot-password",
      "reset-password",
      "verify",
    ].includes(mode)
  )
    return (
      <Shell title="Page not found">
        <Button onPress={() => router.replace("/")}>Go home</Button>
      </Shell>
    );
  return (
    <Shell title={title} subtitle="Your finances deserve a thoughtful plan.">
      <View style={{ maxWidth: 500, width: "100%", alignSelf: "center" }}>
        <Card style={{ padding: reset ? 20 : 30, gap: reset ? 10 : 16 }}>
          <Badge>
            {register
              ? "CREATE YOUR ACCOUNT"
              : recovery
                ? "PASSWORD RECOVERY"
                : verify
                  ? "VERIFY EMAIL"
                  : "YOUR ACCOUNT"}
          </Badge>
          {!supabase && (
            <Notice compact={reset}>
              Account and cloud services are not connected in this preview. You
              can explore examples or build a session-only local plan.
            </Notice>
          )}
          {!reset && (
            <Field
              label="Email address"
              value={email}
              onChange={setEmail}
              autoComplete="email"
              editable={formEnabled}
            />
          )}
          {!recovery && !verify && (
            <>
              <Field
                compact={reset}
                label={reset ? "New password" : "Password"}
                editable={formEnabled}
                value={password}
                onChange={setPassword}
                secure={!show}
                autoComplete={
                  register || reset ? "new-password" : "current-password"
                }
                hint={
                  register
                    ? "Use at least 12 characters. A unique 16+ character passphrase is recommended."
                    : undefined
                }
              />
              {(register || reset) && (
                <Field
                  compact={reset}
                  label="Confirm password"
                  editable={formEnabled}
                  value={confirm}
                  onChange={setConfirm}
                  secure={!show}
                  autoComplete="new-password"
                />
              )}
              {(register || reset) && (
                <Txt size={12} color={C.muted}>
                  {passwordFeedback(password)}
                </Txt>
              )}
              <Toggle label="Show password" value={show} onChange={setShow} />
            </>
          )}
          {register && (
            <>
              <Toggle
                label="I accept the educational scope and privacy terms"
                value={accepted}
                onChange={setAccepted}
              />
              <Link href="/privacy">
                <Txt color={C.green} size={12}>
                  Read scope & privacy terms ↗
                </Txt>
              </Link>
            </>
          )}
          {verify && (
            <Txt size={12} color={C.muted}>
              Check your inbox and spam folder. Verification is complete only
              after opening a valid email link.
            </Txt>
          )}
          {reset && !validRecovery && (
            <Notice compact>
              This password-reset link is missing or expired. Request a new
              reset link to continue.
            </Notice>
          )}
          {reset && (
            <Link href="/auth/forgot-password">
              <Txt color={C.green}>Request a new reset link →</Txt>
            </Link>
          )}
          {sendsEmail && cooldown > 0 && (
            <Txt size={12} color={C.muted}>
              Please wait {cooldown}s before trying another email request.
            </Txt>
          )}
          {!!error && <Notice error>{error}</Notice>}
          {!!message && <Notice>{message}</Notice>}
          <Button
            disabled={
              busy ||
              !formEnabled ||
              (sendsEmail && cooldown > 0) ||
              (register && !accepted)
            }
            onPress={() => {
              void submit();
            }}
          >
            {cooldown > 0 && sendsEmail
              ? `Try again in ${cooldown}s`
              : busy
                ? "Working…"
                : recovery
                  ? "Send reset link"
                  : verify
                    ? "Resend verification email"
                    : reset
                      ? "Update password"
                      : register
                        ? "Create account"
                        : "Sign in"}
          </Button>
          <View
            style={{
              gap: reset ? 8 : 12,
              flexDirection: reset ? "row" : "column",
              flexWrap: "wrap",
            }}
          >
            {!reset &&
              (register ? (
                <Link href="/auth/sign-in">
                  <Txt size={12} color={C.green}>
                    Already have an account? Sign in →
                  </Txt>
                </Link>
              ) : (
                <Link href="/auth/register">
                  <Txt size={12} color={C.green}>
                    Create an account →
                  </Txt>
                </Link>
              ))}
            {!reset && (
              <Link href="/auth/forgot-password">
                <Txt size={12} color={C.muted}>
                  Forgot password?
                </Txt>
              </Link>
            )}
            {!reset && (
              <Link href="/auth/verify">
                <Txt size={12} color={C.muted}>
                  Need a fresh verification link?
                </Txt>
              </Link>
            )}
            <Link href="/plans">
              <Txt size={12} color={C.muted}>
                Continue without an account →
              </Txt>
            </Link>
          </View>
        </Card>
      </View>
    </Shell>
  );
}
