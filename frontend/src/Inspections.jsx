import { useState, useEffect } from "react";
import { api, localIso } from "./api";
import Reviews from "./Reviews";
import { loadOffline, saveOffline } from "./offline";

const INSPECTION_ID = "I1";
const ASSIGNMENT_ID = "AU1";
const newSubmissionId = () => "SUB-" + Date.now();
const newStepId = () => "ST-" + Date.now() + "-" + Math.floor(Math.random() * 1000);

export default function Inspections({ user }) {
  const [info, setInfo] = useState(null);          // بازرسی و مرحله‌هاش
  const [reports, setReports] = useState(null);    // نسخه‌های گزارش
  const [download, setDownload] = useState(null);  // دانلود ذخیره‌شده روی گوشی
  const [queue, setQueue] = useState([]);          // مرحله‌های منتظر ارسال
  const [online, setOnline] = useState(navigator.onLine);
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
  const expired = download ? new Date(download.offlineValidUntil) < new Date() : false;

  async function load() {
    setInfo(await api.getInspection(INSPECTION_ID, user.userId));
    setReports(await api.getReports(INSPECTION_ID, user.userId));
  }

  // وضعیت اینترنت رو دنبال می‌کنه
  useEffect(() => {
    const goOnline = () => setOnline(true);
    const goOffline = () => setOnline(false);
    window.addEventListener("online", goOnline);
    window.addEventListener("offline", goOffline);
    return () => {
      window.removeEventListener("online", goOnline);
      window.removeEventListener("offline", goOffline);
    };
  }, []);

  // با عوض شدن کاربر، اطلاعات ذخیره‌شده‌ی همون کاربر خونده می‌شه
  useEffect(() => {
    setMessage(null);
    const saved = loadOffline(user.userId);
    setDownload(saved.download);
    setQueue(saved.queue);
    if (saved.download && saved.download.guidance && saved.download.guidance.length > 0) {
      setVersionId(saved.download.guidance[0].versionId);
    }
    if (navigator.onLine) load();
  }, [user.userId]);

  // ذخیره روی حافظه‌ی گوشی
  function persist(nextDownload, nextQueue) {
    setDownload(nextDownload);
    setQueue(nextQueue);
    saveOffline(user.userId, { download: nextDownload, queue: nextQueue });
  }

  async function doDownload() {
    const result = await api.downloadInspection(INSPECTION_ID, user.userId);
    if (result.result === "ok") {
      persist(result, queue);
      setVersionId(result.guidance[0].versionId);
      setMessage(null);
    } else {
      setMessage(result);
    }
  }

  async function saveStep(event) {
    event.preventDefault();
    const step = {
      stepId: newStepId(),
      userId: user.userId,
      versionId,
      observations,
      completedAt: localIso(new Date()),
      downloadId: download.downloadId,
    };
    const savedLocally = {
      result: "ok",
      reason: "Saved on this device. It will be sent when you are back online.",
    };

    // بدون اینترنت: فقط روی گوشی ذخیره می‌شه
    if (!online) {
      persist(download, [...queue, step]);
      setMessage(savedLocally);
      setObservations("");
      return;
    }

    const result = await api.recordStep(INSPECTION_ID, step);
    if (result.result === "error") {
      // سرور در دسترس نبود: مرحله از بین نمی‌ره، توی صف می‌مونه
      persist(download, [...queue, step]);
      setMessage(savedLocally);
      setObservations("");
      return;
    }
    setMessage(result);
    if (result.result === "ok") {
      setObservations("");
      setSubmissionId(newSubmissionId());
    }
    await load();
  }

  // فرستادن مرحله‌های منتظر
  async function syncQueue() {
    const remaining = [];
    const problems = [];
    for (const step of queue) {
      const result = await api.recordStep(INSPECTION_ID, step);
      if (result.result === "ok") continue;                 // ارسال شد (یا قبلاً بوده)
      remaining.push(step);                                 // مدرک از بین نمی‌ره
      if (result.result !== "error") {
        problems.push(step.stepId + ": " + result.reason);
      }
    }
    persist(download, remaining);
    setSubmissionId(newSubmissionId());
    if (problems.length > 0) {
      setMessage({ result: "rejected", reason: "Some steps were not accepted", issues: problems });
    } else if (remaining.length > 0) {
      setMessage({ result: "rejected", reason: "No connection yet. The steps are still saved." });
    } else {
      setMessage({ result: "ok", reason: "All offline steps were sent" });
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

      {!online && (
        <p className="msg warn">
          You are offline. You can keep working; steps are saved on this device.
        </p>
      )}

      {message && (
        <div className={messageClass}>
          {message.result}: {message.reason}
          {message.submissionStatus && <small>Status: {message.submissionStatus}</small>}
          {message.issues && message.issues.map((text, i) => <small key={i}>• {text}</small>)}
        </div>
      )}

      {online && info && info.result !== "ok" && (
        <p className="msg bad">{info.result}: {info.reason}</p>
      )}

      {!isClient && (
        <button onClick={doDownload} disabled={!online}>Download for offline use</button>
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
          <strong>Downloaded on this device</strong>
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

      {download && expired && (
        <p className="msg bad">
          The offline authorisation has expired. Download again when you are online.
        </p>
      )}

      {download && !expired && (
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

      {queue.length > 0 && (
        <div className="card">
          <div className="row">
            <strong>Waiting to sync</strong>
            <span className="badge in_review">{queue.length}</span>
          </div>
          {queue.map((s) => (
            <small key={s.stepId}>
              • {s.observations} ({s.completedAt.replace("T", " ")})
            </small>
          ))}
          <button onClick={syncQueue} disabled={!online}>Sync now</button>
        </div>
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
          {queue.length > 0 && <small>Send the waiting steps first (Sync now).</small>}
          <div className="row">
            <button onClick={submit}
                    disabled={!online || mySteps.length === 0 || queue.length > 0}>
              Submit inspection
            </button>
            {lastSubmitted === submissionId && (
              <button onClick={submit} disabled={!online}>Retry same submission</button>
            )}
          </div>
        </div>
      )}

      <Reviews user={user} refreshKey={reports} onDecision={load} />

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