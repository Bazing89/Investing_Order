import { useEffect, useState } from "react";

export function InterviewLoading() {
  const [show, setShow] = useState(false);
  useEffect(() => {
    const timer = window.setTimeout(() => setShow(true), 180);
    return () => window.clearTimeout(timer);
  }, []);
  return <div role="status" aria-label="Loading interview" className="interview-loading">
    {show && <div className="interview-loading-card motion-fade" aria-hidden="true">
      <i /><i /><i />
    </div>}
  </div>;
}
