import { InterviewLoading } from "../components/knowledge/InterviewLoading";
import { useEffect } from "react";
import { CONTRIBUTION_STEPS, navigate, type ContributionStep } from "../routing/routes";
import { PreparationStep } from "../components/knowledge/PreparationStep";
import { SupportingDocuments } from "../components/knowledge/SupportingDocuments";
import { ProcessingStep } from "../components/knowledge/ProcessingStep";
import { ReviewStep } from "../components/knowledge/ReviewStep";
import { SharingStep } from "../components/knowledge/SharingStep";
import { InterviewPage } from "./InterviewPage";
import { Icon } from "../components/ui/Icon";
import { MAX_UPLOAD_FILES, invalidUploadFiles } from "../components/DocumentUpload";
import { useContributionDocuments } from "../workspace/ContributionDocuments";
import { interviewTitle, InterviewStateProvider, useInterview } from "../workspace/InterviewState";
import { useKnowledgeCoverage } from "../hooks/useKnowledgeCoverage";
import { KnowledgeCoverage } from "../components/knowledge/KnowledgeCoverage";


function InterviewAssessment({ interviewId, combined }: { interviewId?: string; combined: boolean }) {
  const { documents } = useContributionDocuments();
  useKnowledgeCoverage(documents, interviewId, combined);
  return null;
}

function InterviewContinuation({ interviewId }: { interviewId?: string }) {
  const { files, setFiles, upload, isUploading } = useContributionDocuments();
  const { record, canEdit } = useInterview();
  const continueToInterview = () => navigate({ id: "interview", step: "interview", interviewId });

  if (!files.length || (record && !canEdit)) {
    return <div className="interview-continuation">
      <button className="primary" disabled={isUploading} onClick={continueToInterview}>{record && !canEdit ? "View interview" : "Continue to interview"} <Icon name="arrow" /></button>
    </div>;
  }

  async function uploadAndStart() {
    const startingPage = window.location.hash;
    if (await upload(files)) {
      setFiles([]);
      if (window.location.hash === startingPage) continueToInterview();
    }
  }

  return <div className="interview-continuation">
    <button type="button" className="primary" disabled={isUploading || files.length > MAX_UPLOAD_FILES || invalidUploadFiles(files).length > 0} onClick={uploadAndStart}>
      Upload and continue <Icon name="arrow" />
    </button>
    <button type="button" className="document-text-action" disabled={isUploading} onClick={continueToInterview}>
      Continue without uploading
    </button>
  </div>;
}

function KnowledgeSteps({ step = "preparation", legacyDocuments = false, interviewId }: {
  step?: ContributionStep;
  interviewId?: string;
  legacyDocuments?: boolean;
}) {
  const activeStep = legacyDocuments ? "documents" : step;
  const { record, items, error, listError, reload, busy, unavailable, canEdit } = useInterview();
  // Only an unfinished interview (in progress, or awaiting confirmation) is resumed. With
  // every interview confirmed, the page without an id sets up a new one.
  const unfinished = items?.find(item => !item.confirmed_at);
  useEffect(() => {
    if (interviewId || legacyDocuments || !unfinished) return;
    const destination = activeStep === "preparation"
      ? (unfinished.status === "completed" ? "review" : "interview") : activeStep;
    navigate({ id: "interview", step: destination, interviewId: unfinished.interview_id }, { replace: true });
  }, [unfinished, interviewId, legacyDocuments, activeStep]);
  const failure = unavailable ? "This interview is no longer available." :
    (record === undefined ? error : "") || (!interviewId && !legacyDocuments ? listError : "");
  if (failure) return <p role="alert">{failure} <button onClick={() => void reload()}>Retry</button>
    {interviewId && <button onClick={() => navigate({ id: "interview", step: "preparation" })}>Choose another interview</button>}</p>;
  const loading = !legacyDocuments && (record === undefined || (!interviewId && (!items || !!unfinished)));
  const stages = {
    preparation: <PreparationStep interviewId={interviewId} finished={record?.status === "completed"} />,
    documents: <>
      {(!record || canEdit) && <SupportingDocuments />}
      {!legacyDocuments && <>
        {(!record || canEdit) && <p className="small-note">You can continue to the interview while your documents are assessed. Open Review later to see the results and add more documents.</p>}
        <InterviewContinuation interviewId={interviewId} />
      </>}
      {(!record || canEdit) && <KnowledgeCoverage interviewId={interviewId} contribution={!legacyDocuments} />}
    </>,
    interview: <>
      {(!record || canEdit) && <InterviewAssessment interviewId={interviewId} combined={record?.status === "completed"} />}
      <InterviewPage key={interviewId ?? "setup"} interviewId={interviewId} />
    </>,
    processing: <ProcessingStep interviewId={interviewId} />,
    review: <ReviewStep />,
    sharing: <SharingStep />,
  };
  return <main className="content-page knowledge-page">
    <div className="page-intro">
      <h1>{legacyDocuments ? "Supporting documents" : "Interview"}</h1>
    </div>
    {record && !canEdit && <p role="status">Read-only interview. Only the owner can answer, confirm, delete, or rebuild it.</p>}
    {error && record !== undefined && <p role="alert">{error} <button onClick={() => void reload()}>Retry</button></p>}
    {listError && <p role="alert">Could not load interview history. <button onClick={() => void reload()}>Retry history</button></p>}
    {!legacyDocuments && items && items.length > 0 && <div className="interview-picker"><label>Saved interviews
      <select value={interviewId ?? ""} disabled={busy} onChange={event => navigate(event.target.value
        ? { id: "interview", step: activeStep, interviewId: event.target.value } : { id: "interview", step: "preparation" })}>
        {!interviewId && <option value="">New interview</option>}
        {interviewId && !items.some(item => item.interview_id === interviewId) && <option value={interviewId}>Selected interview</option>}
        {items.map(item => <option key={item.interview_id} value={item.interview_id}>
          {interviewTitle(item)}{item.created_at && " · " + new Date(item.created_at).toLocaleDateString()} · {item.confirmed_at ? "Confirmed" : item.status === "completed" ? "Awaiting review" : "In progress"}
        </option>)}
      </select>
    </label>
    {interviewId && !unfinished && <button type="button" disabled={busy}
      onClick={() => navigate({ id: "interview", step: "preparation" })}>Start a new interview</button>}
    </div>}
    <nav className="contribution-steps" aria-label="Contribution steps">{CONTRIBUTION_STEPS.map(s => <button key={s.id} aria-current={activeStep === s.id ? "step" : undefined}
      onClick={() => navigate({ id: "interview", step: s.id, interviewId })}>
      <span>{CONTRIBUTION_STEPS.indexOf(s) + 1}</span>{s.label}</button>)}</nav>
    {loading ? <InterviewLoading /> : <div key={activeStep} className="contribution-stage">{stages[activeStep]}</div>}
  </main>;
}

export function MyKnowledgePage(props: { step?: ContributionStep; interviewId?: string; legacyDocuments?: boolean }) {
  return <InterviewStateProvider key={props.interviewId ?? "selection"} interviewId={props.interviewId}>
    <KnowledgeSteps {...props} />
  </InterviewStateProvider>;
}
