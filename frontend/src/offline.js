// ذخیره‌ی دانلود و مرحله‌های منتظر ارسال، جدا برای هر کاربر
const keyFor = (userId) => "nexus-offline-" + userId;

export function loadOffline(userId) {
  try {
    const saved = JSON.parse(localStorage.getItem(keyFor(userId)));
    if (saved) return saved;
  } catch (error) {
    // اگه ذخیره‌سازی خراب بود، از نو شروع می‌کنیم
  }
  return { download: null, queue: [] };
}

export function saveOffline(userId, data) {
  try {
    localStorage.setItem(keyFor(userId), JSON.stringify(data));
  } catch (error) {
    // اگه جا نبود، ذخیره نمی‌شه (برای پروژه‌ی درسی کافیه)
  }
}