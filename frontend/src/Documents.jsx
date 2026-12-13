import { useState, useEffect } from "react";
import { api } from "./api";

const DOCUMENT_ID = "D1";

export default function Documents({ user }) {
  const [data, setData] = useState(null);       // جواب سرور برای لیست نسخه‌ها
  const [message, setMessage] = useState(null); // پیام آخرین عملیات

  async function load() {
    setData(await api.getVersions(DOCUMENT_ID, user.userId));
  }

  // هر بار صفحه باز شد یا کاربر عوض شد، لیست دوباره خونده می‌شه
  useEffect(() => {
    setMessage(null);
    load();
  }, [user.userId]);

  // یه عملیات رو اجرا می‌کنه، پیامش رو نشون می‌ده، لیست رو تازه می‌کنه
  async function run(action) {
    const result = await action();
    setMessage(result);
    await load();
  }

  return (
    <section>
      <h2>{data && data.title ? data.title : "Document " + DOCUMENT_ID}</h2>

      {message && (
        <p className={message.result === "ok" ? "msg ok" : "msg bad"}>
          {message.result}: {message.reason}
        </p>
      )}

      {data && data.result !== "ok" && (
        <p className="msg bad">
          {data.result}: {data.reason}
        </p>
      )}

      <button onClick={() => run(() => api.submitVersion(DOCUMENT_ID, user.userId))}>
        + New version
      </button>

      {data && data.versions && data.versions.map((v) => (
        <div className="card" key={v.versionId}>
          <div className="row">
            <strong>Version {v.versionNumber}</strong>
            <span className={"badge " + v.status}>{v.status}</span>
          </div>
          <small>
            {v.versionId} · {v.versionType}
            {v.region ? " · " + v.region : ""}
            {v.language ? " · " + v.language : ""}
          </small>

          {v.status === "in_review" && user.role === "DocumentReviewer" && (
            <div className="row">
              <button onClick={() => run(() => api.approve(v.versionId, user.userId, "approved"))}>
                Approve
              </button>
              <button className="danger"
                onClick={() => run(() => api.approve(v.versionId, user.userId, "rejected"))}>
                Reject
              </button>
            </div>
          )}

          {v.status === "in_review" && user.role === "KnowledgeSteward" && (
            <button onClick={() => run(() => api.publish(v.versionId, user.userId))}>
              Publish
            </button>
          )}
        </div>
      ))}
    </section>
  );
}