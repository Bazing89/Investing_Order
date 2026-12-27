import { useEffect, useMemo, useRef, useState } from "react";
import { View, ActivityIndicator } from "react-native";
import * as Clipboard from "expo-clipboard";
import { Shell } from "@/components/investing/shell";
import {
  Badge,
  Button,
  C,
  Card,
  Field,
  Notice,
  Toggle,
  Txt,
  useWide,
} from "@/components/investing/ui";
import { PdfUpload } from "@/components/lisa/upload";
import { PdfPreview } from "@/components/lisa/preview";
import { Sticky } from "@/components/lisa/sticky";
import { LisaLedger } from "@/components/lisa/ledger";
import {
  analyzeIllustration,
  designRationale,
  sections,
} from "@/lib/lisa/checklist";
import { lisaRequest, validateUpload, type UploadSource } from "@/lib/lisa/api";
import { money } from "@/domain/allocation/engine";
import type { CheckStatus, Evidence, LisaSession } from "@/lib/lisa/types";

const tones: Record<CheckStatus, { fg: string; bg: string }> = {
  PASS: { fg: "#008A04", bg: "#EBFCEB" },
  WARN: { fg: "#B45309", bg: "#FFFBEB" },
  FAIL: { fg: "#C93B00", bg: "#FFF2EC" },
  AUTOMATIC_FAIL: { fg: "#C93B00", bg: "#FFF2EC" },
  NEEDS_VERIFICATION: { fg: "#1D4ED8", bg: "#EFF6FF" },
};
function Status({ status }: { status: CheckStatus }) {
  return (
    <View
      style={{
        alignSelf: "flex-start",
        borderRadius: 5,
        paddingHorizontal: 8,
        paddingVertical: 4,
        backgroundColor: tones[status].bg,
      }}
    >
      <Txt size={10} weight="600" color={tones[status].fg}>
        {status.replaceAll("_", " ")}
      </Txt>
    </View>
  );
}
const quickPrompts = [
  "Why did this illustration pass or trigger an Automatic Fail?",
  "What are the GSP and GLP limits, and what % of the limit am I funding?",
  "When does Option B switch to Option A, and how fast does NAR drop?",
  "What is the estimated all-in annual fee drag vs. the 1.25% target?",
  "Draft a revision email to my agent for the missing items.",
];
const pct = (v: number | null) =>
  v === null ? "Needs verification" : `${v.toFixed(2)}%`;
type Message = { role: "You" | "LISA"; text: string; evidence?: Evidence[] };
export default function Lisa() {
  const wide = useWide();
  const [current, setCurrent] = useState<LisaSession | null>(null),
    [file, setFile] = useState<UploadSource | null>(null),
    [consent, setConsent] = useState(false),
    [reviewed, setReviewed] = useState(false);
  const [busy, setBusy] = useState(""),
    [error, setError] = useState(""),
    [notice, setNotice] = useState(""),
    [opened, setOpened] = useState<number[]>([0]),
    [source, setSource] = useState(1);
  const [question, setQuestion] = useState(""),
    [messages, setMessages] = useState<Message[]>([]),
    [chatBusy, setChatBusy] = useState(false);
  const revision = useRef(0),
    token = useRef(""),
    controller = useRef<AbortController | null>(null),
    selectedFile = useRef<UploadSource | null>(null),
    pending = useRef(false);
  const analysis = useMemo(
    () =>
      current ? analyzeIllustration(current.illustration, reviewed) : null,
    [current, reviewed],
  );
  useEffect(
    () => () => {
      revision.current++;
      controller.current?.abort();
      selectedFile.current?.release?.();
      if (token.current)
        void lisaRequest("session", {
          method: "DELETE",
          token: token.current,
        }).catch(() => undefined);
    },
    [],
  );
  useEffect(() => {
    if (!current) return;
    const timer = setTimeout(
      () => {
        revision.current++;
        controller.current?.abort();
        selectedFile.current?.release?.();
        selectedFile.current = null;
        token.current = "";
        pending.current = false;
        setCurrent(null);
        setFile(null);
        setMessages([]);
        setBusy("");
        setChatBusy(false);
        setError(
          "This private session expired after two hours. Upload again to start a new analysis.",
        );
      },
      Math.max(0, current.expiresAt - Date.now()),
    );
    return () => clearTimeout(timer);
  }, [current]);
  async function removeServer() {
    if (token.current) {
      await lisaRequest("session", { method: "DELETE", token: token.current });
      token.current = "";
    }
  }
  async function clear() {
    revision.current++;
    controller.current?.abort();
    pending.current = false;
    selectedFile.current?.release?.();
    selectedFile.current = null;
    setFile(null);
    setCurrent(null);
    setMessages([]);
    setReviewed(false);
    setBusy("");
    setChatBusy(false);
    setError("");
    try {
      await removeServer();
      setNotice("Uploaded document, extracted pages and chat cleared.");
    } catch {
      setError(
        "The local view was cleared, but server deletion could not be confirmed. Retry Clear when connected; the server session still expires automatically within two hours.",
      );
    }
  }
  function pick(next: UploadSource) {
    try {
      validateUpload(next);
    } catch (e) {
      next.release?.();
      setError(e instanceof Error ? e.message : "Invalid file.");
      return;
    }
    void (async () => {
      try {
        await removeServer();
        selectedFile.current?.release?.();
        selectedFile.current = next;
        setFile(next);
        setCurrent(null);
        setMessages([]);
        setReviewed(false);
        setError("");
        setNotice("PDF selected. Review the privacy notice before analyzing.");
      } catch {
        next.release?.();
        setError(
          "Clear the previous session before selecting another document.",
        );
      }
    })();
  }
  async function start(kind?: "pass" | "cvat") {
    if (pending.current || chatBusy) return;
    if (!kind && (!file || !consent)) return;
    pending.current = true;
    const request = ++revision.current;
    controller.current?.abort();
    const abort = new AbortController();
    controller.current = abort;
    setBusy(
      kind
        ? "Loading synthetic illustration…"
        : "Reading PDF pages and checking ledger columns…",
    );
    setError("");
    setNotice("");
    setReviewed(false);
    setMessages([]);
    try {
      await removeServer();
      if (request !== revision.current) return;
      let result: LisaSession;
      if (kind)
        result = await lisaRequest<LisaSession>("sample", {
          body: { kind },
          signal: abort.signal,
        });
      else {
        const created = await lisaRequest<{ token: string; expiresAt: number }>(
          "session",
          { signal: abort.signal },
        );
        if (request !== revision.current) {
          void lisaRequest("session", {
            method: "DELETE",
            token: created.token,
          }).catch(() => undefined);
          return;
        }
        token.current = created.token;
        const form = new FormData();
        form.append("file", file!.blob, "illustration.pdf");
        const parsed = await lisaRequest<Omit<LisaSession, "token">>("parse", {
          token: created.token,
          body: form,
          signal: abort.signal,
        });
        result = { ...parsed, token: created.token };
      }
      if (request !== revision.current) {
        void lisaRequest("session", {
          method: "DELETE",
          token: result.token,
        }).catch(() => undefined);
        return;
      }
      token.current = result.token;
      setCurrent(result);
      setSource(1);
      setOpened([0]);
      if (kind) {
        selectedFile.current?.release?.();
        selectedFile.current = null;
        setFile(null);
        setReviewed(true);
      }
    } catch (e) {
      if (request === revision.current)
        setError(
          e instanceof Error
            ? e.message
            : "Analysis failed. Your selected PDF remains available for retry.",
        );
    } finally {
      if (request === revision.current) {
        pending.current = false;
        setBusy("");
      }
    }
  }
  async function ask(text = question) {
    if (!current || chatBusy || !text.trim() || busy) return;
    const request = revision.current;
    const abort = new AbortController();
    controller.current = abort;
    setChatBusy(true);
    setError("");
    setQuestion("");
    setMessages((v) => [...v.slice(-10), { role: "You", text }]);
    try {
      const result = await lisaRequest<{
        answer: string;
        evidence: Evidence[];
      }>("chat", {
        token: current.token,
        body: { question: text },
        signal: abort.signal,
      });
      if (request === revision.current)
        setMessages((v) => [
          ...v,
          { role: "LISA", text: result.answer, evidence: result.evidence },
        ]);
    } catch (e) {
      if (request === revision.current) {
        setError(
          e instanceof Error
            ? e.message
            : "The question could not be answered. Retry when connected.",
        );
        setQuestion(text);
      }
    } finally {
      if (request === revision.current) setChatBusy(false);
    }
  }
  async function copyEmail() {
    if (!analysis) return;
    try {
      await Clipboard.setStringAsync(analysis.revisionEmail);
      setNotice(
        "Revision email copied. Review it before sending it to your agent.",
      );
    } catch {
      setError(
        "Clipboard access failed. Select and copy the revision email below.",
      );
    }
  }
  const p = current?.illustration,
    m = p?.metadata,
    e = analysis?.efficiency;
  const page = current?.pages.find((v) => v.pageNumber === source);
  const auto = e?.overallVerdict === "AUTOMATIC_FAIL";
  const verdict = e?.overallVerdict.replaceAll("_", " ");
  return (
    <Shell
      title="Life Insurance Sizing Analysis"
      subtitle="LISA · Read the illustration. Follow the evidence."
      action={<Badge>PRIVATE · 2-HOUR SESSION</Badge>}
    >
      <View
        style={{
          padding: 18,
          borderRadius: 12,
          backgroundColor: "#FFFBEB",
          borderWidth: 1,
          borderColor: "#FDE68A",
          gap: 8,
        }}
      >
        <Txt weight="600" color="#B45309">
          Accumulation design, not income-replacement protection.
        </Txt>
        <Txt size={12}>
          LISA reviews cash-value UL / VUL illustrations for long-term
          accumulation. It does not size family protection or recommend buying,
          replacing or surrendering a policy.
        </Txt>
      </View>
      <Card style={{ backgroundColor: C.surface }}>
        <Badge>YOUR ILLUSTRATION, EXPLAINED</Badge>
        <Txt size={25} variant="heading">
          See what the numbers say.
        </Txt>
        <Txt size={12} color={C.muted}>
          {designRationale}
        </Txt>
        <PdfUpload
          onPick={pick}
          onError={setError}
          disabled={!!busy || chatBusy}
        />
        {file && (
          <Txt size={12}>
            {file.name} · {(file.size / 1024 / 1024).toFixed(2)} MB
          </Txt>
        )}
        <Notice>
          Analyzing uploads your PDF to Cloudflare for extraction and AI
          processing. The PDF itself is processed in memory; extracted pages and
          analysis are held in an encrypted-at-rest session for up to two hours.
          Nothing is added to your saved plans. Avoid uploading identifiers you
          do not need. Clear the session at any time.
        </Notice>
        <Toggle
          label="I understand how this PDF will be processed"
          value={consent}
          onChange={setConsent}
        />
        <Button
          disabled={!file || !consent || !!busy || chatBusy}
          onPress={() => void start()}
        >
          Analyze PDF
        </Button>
        <View style={{ flexDirection: wide ? "row" : "column", gap: 10 }}>
          <Button
            secondary
            disabled={!!busy || chatBusy}
            onPress={() => void start("pass")}
          >
            Load Sample Passing VUL
          </Button>
          <Button
            secondary
            disabled={!!busy || chatBusy}
            onPress={() => void start("cvat")}
          >
            Load Sample CVAT Auto-Fail
          </Button>
        </View>
        <Txt size={11} color={C.muted}>
          Samples are synthetic arithmetic examples with fictional disclosures.
          They are not carrier illustrations or actual product outcomes.
        </Txt>
        <Button secondary onPress={() => void clear()}>
          Clear uploaded PDF & session
        </Button>
        {!!busy && (
          <View style={{ gap: 8 }}>
            <ActivityIndicator color={C.green} />
            <Txt size={12}>{busy}</Txt>
            <Txt size={11} color={C.muted}>
              Large illustrations may take several minutes. Keep this page open;
              Clear cancels the upload.
            </Txt>
          </View>
        )}
      </Card>
      {!!error && <Notice error>{error}</Notice>}
      {!!notice && <Notice>{notice}</Notice>}
      {current && p && m && e && analysis && (
        <View
          style={{
            flexDirection: wide ? "row" : "column",
            gap: 22,
            alignItems: "flex-start",
          }}
        >
          <View
            style={{
              flex: wide ? 0.65 : undefined,
              width: wide ? undefined : "100%",
              minWidth: 0,
              gap: 18,
            }}
          >
            <Card
              style={{
                backgroundColor: auto
                  ? "#FFF2EC"
                  : e.overallVerdict === "PASS"
                    ? "#EBFCEB"
                    : "#FFFBEB",
              }}
            >
              <Txt
                variant="heading"
                size={24}
                color={
                  auto
                    ? "#C93B00"
                    : e.overallVerdict === "PASS"
                      ? "#008A04"
                      : "#B45309"
                }
              >
                {!reviewed ? "PROVISIONAL · " : ""}
                {verdict}
              </Txt>
              <Txt size={12}>
                {auto
                  ? "This illustration triggers the accumulation checklist’s automatic-fail gate."
                  : e.overallVerdict === "INCOMPLETE_DATA"
                    ? "Required checks are unresolved or not met. This illustration is not a passing design."
                    : "This illustrated design meets the selected checklist checks. Returns and survival are not guarantees."}
              </Txt>
              {e.automaticFailReasons.map((reason, i) => (
                <Txt key={i} size={12} color="#C93B00">
                  • {reason}
                </Txt>
              ))}
              {p.warnings.map((warning, i) => (
                <Txt key={i} size={11} color={C.muted}>
                  • {warning}
                </Txt>
              ))}
              <Toggle
                label="I have checked the extracted values against the source pages"
                value={reviewed}
                onChange={setReviewed}
              />
              <Txt size={11} color={C.muted}>
                Review confirms your inspection; it does not override missing,
                unreadable or failed checks. Session expires{" "}
                {new Date(current.expiresAt).toLocaleTimeString()}.
              </Txt>
            </Card>
            <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 10 }}>
              {[
                [
                  "All-in annual drag",
                  pct(e.estimatedAllInDragPct),
                  "Design target ≤1.25%",
                ],
                [
                  "Guideline funding",
                  pct(m.fundingPctOfGuidelineLimit),
                  "Design target 95–99%",
                ],
                [
                  "Breakeven",
                  e.breakevenYear === null
                    ? "Not illustrated"
                    : `Year ${e.breakevenYear}`,
                  "Surrender value ≥ premiums",
                ],
                [
                  "Year-20 cash-value IRR",
                  pct(e.year20CashValueIRR),
                  "Illustrated, not guaranteed",
                ],
                [
                  "Age 90+ stress survival",
                  m.stressTests.survivesToAge90PlusAt0Pct === true
                    ? "Shown at 0%"
                    : m.stressTests.survivesToAge90PlusAt0Pct === false
                      ? "Not surviving"
                      : "Needs verification",
                  "Current and 0% ledgers required",
                ],
              ].map(([label, value, hint]) => (
                <Card
                  key={label}
                  style={{
                    flexGrow: 1,
                    flexBasis: wide ? "45%" : "100%",
                    minWidth: 0,
                    backgroundColor: C.surface,
                    padding: 16,
                  }}
                >
                  <Txt size={11} color={C.muted}>
                    {label}
                  </Txt>
                  <Txt size={20} weight="600">
                    {value}
                  </Txt>
                  <Txt size={10} color={C.muted}>
                    {hint}
                  </Txt>
                </Card>
              ))}
            </View>
            <Card>
              <Txt size={21} variant="heading">
                Extracted policy details
              </Txt>
              {[
                ["Carrier", m.carrierName, "carrierName"],
                ["Product", m.productName, "productName"],
                ["Product type", m.productType, "productType"],
                ["Issue age", m.issueAge, "issueAge"],
                ["Risk class", m.riskClass, "riskClass"],
                [
                  "Initial face",
                  m.initialFaceAmount === null
                    ? null
                    : money(m.initialFaceAmount),
                  "initialFaceAmount",
                ],
                ["Tax test", m.taxTest, "taxTest"],
                [
                  "GSP",
                  m.guidelineSinglePremium === null
                    ? null
                    : money(m.guidelineSinglePremium),
                  "guidelineSinglePremium",
                ],
                [
                  "GLP",
                  m.guidelineLevelPremium === null
                    ? null
                    : money(m.guidelineLevelPremium),
                  "guidelineLevelPremium",
                ],
                [
                  "Seven-pay limit",
                  m.sevenPayLimit === null ? null : money(m.sevenPayLimit),
                  "sevenPayLimit",
                ],
                [
                  "Death benefit option",
                  m.deathBenefitOption.replaceAll("_", " "),
                  "deathBenefitOption",
                ],
                [
                  "Written switch year",
                  m.dbSwitchYearInWriting,
                  "dbSwitchYearInWriting",
                ],
              ].map(([label, value, field]) => (
                <View
                  key={String(label)}
                  style={{
                    gap: 5,
                    paddingBottom: 8,
                    borderBottomWidth: 1,
                    borderColor: C.line,
                  }}
                >
                  <Txt size={12}>
                    <Txt weight="600">{label}: </Txt>
                    {value === null ? "Not established" : String(value)}
                  </Txt>
                  <View
                    style={{ flexDirection: "row", flexWrap: "wrap", gap: 5 }}
                  >
                    {(m.sourcePages[String(field)] ?? []).map((n) => (
                      <Button
                        small
                        secondary
                        key={n}
                        onPress={() => setSource(n)}
                      >
                        [Page {n}]
                      </Button>
                    ))}
                  </View>
                </View>
              ))}
              <Txt size={11} color={C.muted}>
                Scenario: {p.ledgerScenario} · Age basis: {p.ageBasis} · Premium
                timing: {p.premiumTiming.replaceAll("_", " ")}
              </Txt>
            </Card>
            {sections.map((section, index) => {
              const checks = analysis.checklist.filter(
                  (c) => c.section === `SECTION_${index}`,
                ),
                open = opened.includes(index);
              return (
                <Card key={section}>
                  <Button
                    secondary
                    onPress={() =>
                      setOpened((v) =>
                        open ? v.filter((x) => x !== index) : [...v, index],
                      )
                    }
                  >
                    {open ? "−" : "+"} Section {index} · {section}
                  </Button>
                  <View
                    style={{ flexDirection: "row", gap: 8, flexWrap: "wrap" }}
                  >
                    {(
                      [
                        "AUTOMATIC_FAIL",
                        "FAIL",
                        "WARN",
                        "NEEDS_VERIFICATION",
                        "PASS",
                      ] as CheckStatus[]
                    )
                      .filter((status) =>
                        checks.some((c) => c.status === status),
                      )
                      .map((status) => (
                        <Status key={status} status={status} />
                      ))}
                  </View>
                  {open &&
                    checks.map((check) => (
                      <View
                        key={check.id}
                        style={{
                          gap: 9,
                          paddingTop: 12,
                          borderTopWidth: 1,
                          borderColor: C.line,
                        }}
                      >
                        <Txt weight="600" size={14}>
                          {check.title}
                        </Txt>
                        <Status status={check.status} />
                        <Txt size={12}>{check.summary}</Txt>
                        {!!check.extractedEvidence && (
                          <Txt size={11} color={C.muted}>
                            “{check.extractedEvidence}”
                          </Txt>
                        )}
                        <View
                          style={{
                            flexDirection: "row",
                            flexWrap: "wrap",
                            gap: 6,
                          }}
                        >
                          {check.pageCitations.map((n) => (
                            <Button
                              small
                              secondary
                              key={n}
                              onPress={() => setSource(n)}
                            >
                              [Page {n}]
                            </Button>
                          ))}
                        </View>
                        {!!check.agentQuestion && (
                          <Txt size={11} color={C.muted}>
                            Ask your agent: {check.agentQuestion}
                          </Txt>
                        )}
                      </View>
                    ))}
                </Card>
              );
            })}
            <Card>
              <Txt size={21} variant="heading">
                Illustrated ledger & trajectory
              </Txt>
              <LisaLedger rows={p.ledger} onPage={setSource} />
              <Txt size={12}>
                Year-10 IRR: {pct(e.year10CashValueIRR)} · Year-30 IRR:{" "}
                {pct(e.year30CashValueIRR)}
              </Txt>
              <Txt size={12}>
                Year-10 NAR decline: {pct(e.narDeclinePctByYear10)} ·
                Post-switch decline: {pct(e.narDeclinePctAfterSwitch)}
              </Txt>
              <Txt size={11} color={C.muted}>
                Year-20 gross-to-IRR gap: {pct(e.illustratedReturnGapPct)}. This
                includes timing and policy effects; it is not a fee-only
                estimate. IRR assumes the extracted premium timing and year-end
                surrender value, with no withdrawals or loans.
              </Txt>
              {e.corridorComplianceIssues.map((issue) => (
                <Txt key={issue.policyYear} color="#C93B00" size={11}>
                  Year {issue.policyYear}, age {issue.attainedAge}:{" "}
                  {issue.actualRatioPct.toFixed(2)}% vs. {issue.statutoryMinPct}
                  % floor.
                </Txt>
              ))}
            </Card>
            <Card>
              <Txt size={21} variant="heading">
                Source inspector · [Page {source}]
              </Txt>
              <PdfPreview file={file} page={source} />
              <Txt size={11} color={C.muted}>
                {page?.method === "vision"
                  ? "Vision transcription — verify every figure against the original."
                  : page?.method === "unreadable"
                    ? "Unreadable page — no evidence can be inferred."
                    : "Extracted text — compare table columns with the original."}
              </Txt>
              <View style={{ flexDirection: "row", gap: 10 }}>
                <Button
                  small
                  secondary
                  disabled={source <= 1}
                  onPress={() => setSource((v) => v - 1)}
                >
                  Previous page
                </Button>
                <Button
                  small
                  secondary
                  disabled={source >= current.pages.length}
                  onPress={() => setSource((v) => v + 1)}
                >
                  Next page
                </Button>
              </View>
              <Txt size={11}>
                {page?.text || "No readable source text for this page."}
              </Txt>
            </Card>
            <Card>
              <Txt size={21} variant="heading">
                Questions for your agent
              </Txt>
              <Button onPress={() => void copyEmail()}>
                Copy Revision Email for Agent
              </Button>
              <Txt size={12}>{analysis.revisionEmail}</Txt>
            </Card>
          </View>
          <View
            style={{
              flex: wide ? 0.35 : undefined,
              width: wide ? undefined : "100%",
              minWidth: 0,
            }}
          >
            <Sticky>
              <Card style={{ backgroundColor: C.surface }}>
                <Badge>LISA · PDF-GROUNDED Q&A</Badge>
                <Txt size={23} variant="heading">
                  Ask your illustration.
                </Txt>
                <Txt size={11} color={C.muted}>
                  Answers use this session’s pages and calculations. Missing
                  evidence stays missing. No personalized financial, tax or
                  legal advice.
                </Txt>
                {quickPrompts.map((prompt) => (
                  <Button
                    key={prompt}
                    secondary
                    small
                    disabled={chatBusy || !!busy}
                    onPress={() => void ask(prompt)}
                  >
                    {prompt}
                  </Button>
                ))}
                {messages.map((msg, i) => (
                  <View
                    key={i}
                    style={{
                      gap: 7,
                      padding: 12,
                      borderRadius: 8,
                      backgroundColor: msg.role === "LISA" ? C.bg : "#EFF6FF",
                    }}
                  >
                    <Txt size={10} weight="600" color={C.muted}>
                      {msg.role}
                    </Txt>
                    <Txt size={12}>{msg.text}</Txt>
                    {msg.evidence?.map((ev, j) => (
                      <View key={j} style={{ gap: 4 }}>
                        <Button
                          small
                          secondary
                          onPress={() => setSource(ev.pageNumber)}
                        >
                          [Page {ev.pageNumber}]
                        </Button>
                        <Txt size={10} color={C.muted}>
                          “{ev.quote}”
                        </Txt>
                      </View>
                    ))}
                  </View>
                ))}
                {chatBusy && (
                  <ActivityIndicator
                    color={C.green}
                    accessibilityLabel="LISA is checking the source pages"
                  />
                )}
                <Field
                  label="Your question about this illustration"
                  value={question}
                  onChange={(v) => setQuestion(v.slice(0, 2000))}
                  editable={!chatBusy}
                />
                <Button
                  disabled={chatBusy || !!busy || !question.trim()}
                  onPress={() => void ask()}
                >
                  Ask LISA
                </Button>
                <Txt size={10} color={C.muted}>
                  Up to 40 questions per session. PDFs and extracted data are
                  never saved to your planning workspace.
                </Txt>
              </Card>
            </Sticky>
          </View>
        </View>
      )}
    </Shell>
  );
}
