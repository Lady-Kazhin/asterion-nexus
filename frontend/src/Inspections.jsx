import { useState, useEffect } from "react";
import { api, localIso } from "./api";

const INSPECTION_ID = "I1";

export default function Inspections({ user }) {
  const [info, setInfo] = useState(null);         // بازرسی و مرحله‌هاش
  const [download, setDownload] = useState(null); // نتیجه‌ی دانلود برای آفلاین
  const [message, setMessage] = useState(null);
  const [observations, setObservations] = useState("");
  const [versionId, setVersionId] = useState("");

  async function load() {
    setInfo(await api.getInspection(INSPECTION_ID, user.userId));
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
      stepId: "ST-" + Date.now(),   // هر مرحله یه شناسه‌ی یکتا
      userId: user.userId,
      versionId,
      observations,
      completedAt: localIso(new Date()),
      downloadId: download ? download.downloadId : null,
    });
    setMessage(result);
    if (result.result === "ok") setObservations("");
    await load();
  }

  return (
    <section>
      <h2>Inspection {INSPECTION_ID}</h2>

      {message && (
        <p className={message.result === "ok" ? "msg ok" : "msg bad"}>
          {message.result}: {message.reason}
        </p>
      )}

      {info && info.result !== "ok" && (
        <p className="msg bad">{info.result}: {info.reason}</p>
      )}

      <button onClick={doDownload}>Download for offline use</button>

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
    </section>
  );
}