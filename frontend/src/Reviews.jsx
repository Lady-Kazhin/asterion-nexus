import { useState, useEffect } from "react";

const API = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";
const INSPECTION_ID = "I1";

async function call(path, options = {}) {
  try {
    const response = await fetch(API + path, {
      headers: { "Content-Type": "application/json" },
      ...options,
    });
    return await response.json();
  } catch (error) {
    return { result: "error", reason: "Cannot reach the server" };
  }
}

export default function Reviews({ user, refreshKey, onDecision }) {
  const [data, setData] = useState(null);
  const [message, setMessage] = useState(null);
  const [reasons, setReasons] = useState({});   // دلیل نوشته‌شده برای هر بازبینی

  async function load() {
    setData(await call(`/inspections/${INSPECTION_ID}/sync-reviews?userId=${user.userId}`));
  }

  useEffect(() => { load(); }, [user.userId, refreshKey]);

  async function decide(reviewId, decision) {
    const result = await call(`/inspections/sync-reviews/${reviewId}/decision`, {
      method: "POST",
      body: JSON.stringify({
        reviewerId: user.userId,
        decision,
        reason: reasons[reviewId] || "",
      }),
    });
    setMessage(result);
    await load();
    onDecision();
  }

  const reviews = data && data.reviews ? data.reviews : [];
  if (reviews.length === 0) return null;
  const isSupervisor = user.role === "Supervisor";

  return (
    <div>
      <h2>Sync reviews</h2>

      {message && (
        <div className={message.result === "ok" ? "msg ok" : "msg bad"}>
          {message.result}: {message.reason}
          {message.newReportVersionId && (
            <small>New report version: {message.newReportVersionId}</small>
          )}
          {message.newSignatureRequired && (
            <small>An earlier version was signed, so a new signature is required.</small>
          )}
        </div>
      )}

      {reviews.map((r) => (
        <div className="card" key={r.reviewId}>
          <div className="row">
            <strong>{r.reviewId}</strong>
            <span className={"badge " + (r.decision ? "published" : "in_review")}>
              {r.decision ? r.decision : "waiting for review"}
            </span>
          </div>
          <small>Submission {r.submissionId}</small>
          <small>{r.reason}</small>
          {r.reviewedBy && <small>Reviewed by {r.reviewedBy}</small>}

          {!r.decision && isSupervisor && (
            <div>
              <label>Reason for your decision
                <textarea rows="2" value={reasons[r.reviewId] || ""}
                  onChange={(e) => setReasons({ ...reasons, [r.reviewId]: e.target.value })} />
              </label>
              <div className="row">
                <button onClick={() => decide(r.reviewId, "accept")}>
                  Accept as submitted
                </button>
                <button onClick={() => decide(r.reviewId, "consolidate")}>
                  Consolidate
                </button>
              </div>
            </div>
          )}
        </div>
      ))}
    </div>
  );
}