// آدرس سرور. موقع دیپلوی از متغیر محیطی خونده می‌شه
const API = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

// زمان محلی به شکل 2026-12-14T10:30:00 (بدون Z)
export function localIso(date) {
  const shifted = new Date(date.getTime() - date.getTimezoneOffset() * 60000);
  return shifted.toISOString().slice(0, 19);
}

// یه تابع برای همه‌ی درخواست‌ها
async function request(path, options = {}) {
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

function post(path, body) {
  return request(path, { method: "POST", body: JSON.stringify(body) });
}

export const api = {
  // ----- اسناد -----
  getVersions: (documentId, userId) =>
    request(`/documents/${documentId}/versions?userId=${userId}`),
  submitVersion: (documentId, userId) =>
    post(`/documents/${documentId}/versions`, { userId }),
  approve: (versionId, reviewerId, decision) =>
    post(`/documents/versions/${versionId}/approve`, { reviewerId, decision }),
  publish: (versionId, publisherId) =>
    post(`/documents/versions/${versionId}/publish`, { publisherId }),

  // ----- رزرو متخصص -----
  findSpecialists: (userId, projectId, startTime, endTime, requiredSkills) => {
    const query = new URLSearchParams({
      userId, projectId, startTime, endTime, requiredSkills,
    });
    return request(`/booking/specialists?${query}`);
  },
  book: (userId, specialistId, projectId, startTime, endTime, requiredSkills) =>
    post("/booking/book", {
      userId, specialistId, projectId, startTime, endTime, requiredSkills,
    }),

  // ----- بازرسی -----
  getInspection: (inspectionId, userId) =>
    request(`/inspections/${inspectionId}?userId=${userId}`),
  downloadInspection: (inspectionId, engineerId) =>
    post(`/inspections/${inspectionId}/download`, { engineerId }),
  recordStep: (inspectionId, step) =>
    post(`/inspections/${inspectionId}/steps`, step),
  submitInspection: (inspectionId, body) =>
    post(`/inspections/${inspectionId}/submissions`, body),
  getReports: (inspectionId, userId) =>
    request(`/inspections/${inspectionId}/reports?userId=${userId}`),
  signReport: (reportVersionId, signerId, signatureReference) =>
    post(`/inspections/reports/${reportVersionId}/sign`, { signerId, signatureReference }),

  // ----- شبیه‌سازی پیام سیستم پروژه -----
  setAssignmentStatus: (authorisationId, status) =>
    post(`/integration/assignments/${authorisationId}/status`, { status }),
  
  // ----- گزارش تصمیم‌های دسترسی -----
  getAccessLog: (viewerId) => request(`/access/log?viewerId=${viewerId}`),
};