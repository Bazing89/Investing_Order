export function resendSecondsRemaining(sentAt: number, now: number) {
  if (!sentAt) return 0;
  return Math.max(0, Math.min(60, Math.ceil((sentAt + 60_000 - now) / 1_000)));
}

export function authRequestFeedback(error: unknown) {
  const details =
    typeof error === "object" && error !== null
      ? (error as { code?: unknown; status?: unknown; message?: unknown })
      : {};
  // Prefer stable error codes; retain compatibility with older Auth responses.
  if (
    details.code === "over_email_send_rate_limit" ||
    (typeof details.message === "string" &&
      /email rate limit exceeded/i.test(details.message))
  ) {
    return {
      rateLimited: true,
      message:
        "Verification and reset emails are temporarily unavailable because the email sending limit was reached. Wait before trying again, or continue without an account. A short retry cooldown does not mean the email service has recovered.",
    };
  }
  if (details.code === "over_request_rate_limit" || details.status === 429) {
    return {
      rateLimited: true,
      message:
        "Too many requests. Please wait a few minutes before trying again.",
    };
  }
  if (details.code === "email_address_not_authorized") {
    return {
      rateLimited: false,
      message:
        "Email delivery is not enabled for this address yet. The app administrator needs to configure email sending. You can continue without an account.",
    };
  }
  return {
    rateLimited: false,
    message:
      typeof details.message === "string"
        ? details.message
        : "The request failed. Check your connection and retry.",
  };
}

export function passwordFeedback(password: string) {
  if (password.length < 12)
    return `Use at least 12 characters (${password.length}/12 entered).`;
  if (password.length < 16)
    return "Length requirement met. A unique passphrase of 16+ characters is a better choice.";
  return "Long-passphrase length reached. Use a unique password; length alone does not establish strength.";
}
