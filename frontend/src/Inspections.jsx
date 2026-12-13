import { useState, useEffect } from "react";
import { api, localIso } from "./api";

const INSPECTION_ID = "I1";
const ASSIGNMENT_ID = "AU1";
const newSubmissionId = () => "SUB-" + Date.now();

export default function Inspections({ user }) {
  const [info, setInfo] = useState(null);          // بازرسی و مرحله‌هاش
  const [reports, setReports] = useState(null);    // نسخه‌های گزارش
  const [download, setDownload] = useState(null);  // نتیجه‌ی دانلود آفلاین
  const [message, setMessage] = useState(null);
  const [observations, setObservations] = useState("");
  const [versionId, setVersionId] = useState("");
  const [submissionId, setSubmissionId] = useState(newSubmissionId());
  const [lastSubmitted, setLastSubmitted] = useState(null);

  const isClient = user.role === "ClientRepresentative";
  const isManager = user.role === "ProjectManager";
  const isEngineer = user.role === "Engineer";
  const mySteps = info && info.steps
    ? info.steps.filter((s) => s.completedBy === user.userId) : [];

  async function load() {
    setInfo(await api.getInspection(INSPECTION_ID, user.userId));
    setReports(await api.getReports(INSPECTION_ID, user.userId));
  }

  // با عوض شدن کاربر، همه‌چیز از نو شروع می‌شه
  useEffect(() => {
    setMessage(null);
    setDownload(null);
    load();
  }, [user.userId]);

  async function doDownload() {
    const result = await api.downloadInspection(INSPECTION_ID, user.userId);
    if (result.result === "ok") {
      setDownload(result);
      setVersionId(result.guidance[0].versionId);
      setMessage(null);
    } else {
      setDownload(null);
      setMessage(result);
    }
  }

  async function saveStep(event) {
    event.preventDefault();
    const result = await api.recordStep(INSPECTION_ID, {
      stepId: "ST-" + Date.now(),
      userId: user.userId,
      versionId,
      observations,
      completedAt: localIso(new Date()),
      downloadId: download ? download.downloadId : null,
    });
    setMessage(result);
    if (result.result === "ok") {
      setObservations("");
      setSubmissionId(newSubmissionId()); // مرحله‌ی جدید = ارسال جدید
    }
    await load();
  }

  async function submit() {
    const result = await api.submitInspection(INSPECTION_ID, {
      submissionId,
      userId: user.userId,
      downloadId: download ? download.downloadId : null,
      stepIds: mySteps.map((s) => s.stepId),
    });
    setMessage(result);
    setLastSubmitted(submissionId);
    await load();
  }

  async function sign(reportVersionId) {
    const result = await api.signReport(reportVersionId, user.userId, "SIG-" + Date.now());
    setMessage(result);
    await load();
  }

  async function setAssignment(status) {
    setMessage(await api.setAssignmentStatus(ASSIGNMENT_ID, status));
  }

  const messageClass = !message ? "" :
    message.result !== "ok" ? "msg bad" :
    message.submissionStatus === "under_review" ? "msg warn" : "msg ok";

  return (
    <section>
      <h2>Inspection {INSPECTION_ID}</h2>

      {message && (
        <div className={messageClass}>
          {message.result}: {message.reason}
          {message.submissionStatus && <small>Status: {message.submissionStatus}</small>}
          {message.issues && message.issues.map((text, i) => <small key={i}>• {text}</small>)}
        </div>
      )}

      {info && info.result !== "ok" && (
        <p className="msg bad">{info.result}: {info.reason}</p>
      )}

      {!isClient && (
        <button onClick={doDownload}>Download for offline use</button>
      )}

      {isManager && (
        <div className="card">
          <strong>Simulated message from the project system</strong>
          <div className="row">
            <button className="danger" onClick={() => setAssignment("suspended")}>
              Suspend assignment {ASSIGNMENT_ID}
            </button>
            <button onClick={() => setAssignment("active")}>Reactivate</button>
          </div>
        </div>
      )}

      {download && (
        <div className="card">
          <strong>Downloaded</strong>
          <small>
            Download {download.downloadId}<br />
            Works offline until {download.offlineValidUntil.replace("T", " ").slice(0, 16)}
          </small>
          {download.guidance.map((g) => (
            <small key={g.versionId}>
              Procedure: {g.title} (version {g.versionNumber})
            </small>
          ))}
        </div>
      )}

      {download && (
        <form className="card" onSubmit={saveStep}>
          <label>Procedure version
            <select value={versionId} onChange={(e) => setVersionId(e.target.value)}>
              {download.guidance.map((g) => (
                <option key={g.versionId} value={g.versionId}>
                  {g.title} v{g.versionNumber}
                </option>
              ))}
            </select>
          </label>
          <label>Observations
            <textarea rows="3" required value={observations}
                      onChange={(e) => setObservations(e.target.value)} />
          </label>
          <button type="submit">Save step</button>
        </form>
      )}

      {info && info.steps && info.steps.map((s) => (
        <div className="card" key={s.stepId}>
          <div className="row">
            <strong>{s.stepId}</strong>
            <span className="badge published">{s.status}</span>
          </div>
          <p>{s.observations}</p>
          <small>
            Procedure {s.versionId} · Authorisation {s.authorisationId}
            {s.siteApprovalId ? " · Site approval " + s.siteApprovalId : ""}
            {s.exceptionId ? " · Exception " + s.exceptionId : ""}
            {" · by " + s.completedBy}
          </small>
        </div>
      ))}

      {isEngineer && (
        <div className="card">
          <strong>Send to Nexus</strong>
          <small>{mySteps.length} step(s) ready · Submission {submissionId}</small>
          <div className="row">
            <button onClick={submit} disabled={mySteps.length === 0}>
              Submit inspection
            </button>
            {lastSubmitted === submissionId && (
              <button onClick={submit}>Retry same submission</button>
            )}
          </div>
        </div>
      )}

      <h2>Reports</h2>
      {reports && reports.reports && reports.reports.length === 0 && (
        <p>No report has been submitted yet.</p>
      )}
      {reports && reports.reports && reports.reports.map((r) => (
        <div className="card" key={r.reportVersionId}>
          <div className="row">
            <strong>{r.reportVersionId}</strong>
            <span className={"badge " + (r.signed ? "published" : "in_review")}>
              {r.signed ? "signed (locked)" : "not signed"}
            </span>
          </div>
          <small>
            {r.stepCount} step(s)
            {r.derivedFromId ? " · based on " + r.derivedFromId : ""}
          </small>
          {r.submissionStatus && (
            <small>Submission {r.submissionId}: {r.submissionStatus}</small>
          )}
          {r.signed && (
            <small>Signature {r.signatureReference} by {r.signedBy}</small>
          )}
          {isClient && !r.signed && (
            <button onClick={() => sign(r.reportVersionId)}>Sign this report</button>
          )}
        </div>
      ))}
    </section>
  );
}