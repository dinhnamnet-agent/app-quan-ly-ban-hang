// Formatting, API wrapper, Toast & Confirm Dialog utilities

const fmtNumber = new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 0 });
const fmtDecimal = new Intl.NumberFormat('vi-VN', { minimumFractionDigits: 0, maximumFractionDigits: 2 });

window.Utils = {
  currency(value) {
    if (value === null || value === undefined || isNaN(Number(value))) return '0 ₫';
    return `${fmtNumber.format(Math.round(Number(value)))} ₫`;
  },

  compactCurrency(value) {
    const n = Number(value || 0);
    const abs = Math.abs(n);
    if (abs >= 1e9) return `${fmtDecimal.format(n / 1e9)} tỷ`;
    if (abs >= 1e6) return `${fmtDecimal.format(n / 1e6)} tr`;
    if (abs >= 1e3) return `${fmtNumber.format(Math.round(n / 1e3))}k`;
    return `${fmtNumber.format(Math.round(n))}`;
  },

  number(value) {
    if (value === null || value === undefined || isNaN(Number(value))) return '0';
    return fmtNumber.format(Number(value));
  },

  percent(value) {
    if (value === null || value === undefined || isNaN(Number(value))) return '0%';
    return `${fmtDecimal.format(Number(value))}%`;
  },

  dateVN(isoStr) {
    if (!isoStr) return '—';
    const parts = String(isoStr).slice(0, 10).split('-');
    if (parts.length !== 3) return isoStr;
    return `${parts[2]}/${parts[1]}/${parts[0]}`;
  },

  dateTimeVN(isoStr) {
    if (!isoStr) return '—';
    const d = this.dateVN(isoStr);
    const t = String(isoStr).slice(11, 16);
    return t ? `${d} ${t}` : d;
  },

  bytes(b) {
    const n = Number(b || 0);
    if (n < 1024) return `${n} B`;
    if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
    return `${(n / (1024 * 1024)).toFixed(2)} MB`;
  },

  esc(str) {
    if (str === null || str === undefined) return '';
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#039;');
  },

  qs(params) {
    const sp = new URLSearchParams();
    Object.entries(params || {}).forEach(([k, v]) => {
      if (v !== null && v !== undefined && v !== '' && v !== false) {
        sp.append(k, String(v));
      }
    });
    const s = sp.toString();
    return s ? `?${s}` : '';
  },

  async api(url, options = {}) {
    const opts = { ...options };
    if (opts.body && !(opts.body instanceof FormData) && typeof opts.body === 'object') {
      opts.headers = { 'Content-Type': 'application/json', ...(opts.headers || {}) };
      opts.body = JSON.stringify(opts.body);
    }
    const res = await fetch(url, opts);
    let data = null;
    const ct = res.headers.get('content-type') || '';
    if (ct.includes('application/json')) {
      data = await res.json();
    } else {
      data = await res.text();
    }
    if (!res.ok) {
      if (res.status === 401 && !url.includes('/api/auth/login') && !url.includes('/api/auth/me')) {
        if (window.App && typeof window.App.handleUnauthorized === 'function') {
          window.App.handleUnauthorized();
        }
      }
      const msg = (data && data.detail)
        ? (typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail))
        : `Lỗi máy chủ (HTTP ${res.status})`;
      throw new Error(msg);
    }
    return data;
  },

  toast(message, type = 'success') {
    const container = document.getElementById('toast-container');
    if (!container) return;
    const colors = {
      success: 'bg-emerald-600 text-white border-emerald-700',
      error: 'bg-rose-600 text-white border-rose-700',
      warning: 'bg-amber-500 text-slate-950 border-amber-600',
      info: 'bg-blue-600 text-white border-blue-700',
    };
    const el = document.createElement('div');
    el.className = `pointer-events-auto flex items-center gap-2.5 px-4 py-3 rounded-xl shadow-lg border text-sm font-medium animate-scale-in max-w-md ${colors[type] || colors.info}`;
    el.innerHTML = `<span class="flex-1">${this.esc(message)}</span>`;
    container.appendChild(el);
    setTimeout(() => {
      el.style.opacity = '0';
      el.style.transition = 'opacity 0.25s ease';
      setTimeout(() => el.remove(), 260);
    }, 3600);
  },

  confirm({ title, message, confirmText = 'Xác nhận xóa', danger = true }) {
    return new Promise((resolve) => {
      const root = document.getElementById('confirm-modal');
      document.getElementById('confirm-title').textContent = title;
      document.getElementById('confirm-message').textContent = message;
      const okBtn = document.getElementById('confirm-ok');
      const cancelBtn = document.getElementById('confirm-cancel');
      okBtn.textContent = confirmText;
      okBtn.className = danger
        ? 'px-4 py-2 rounded-lg text-sm font-semibold bg-rose-600 hover:bg-rose-700 text-white transition'
        : 'px-4 py-2 rounded-lg text-sm font-semibold bg-blue-600 hover:bg-blue-700 text-white transition';
      root.classList.remove('hidden');
      cancelBtn.focus();

      const cleanup = (result) => {
        root.classList.add('hidden');
        okBtn.onclick = null;
        cancelBtn.onclick = null;
        resolve(result);
      };
      okBtn.onclick = () => cleanup(true);
      cancelBtn.onclick = () => cleanup(false);
    });
  },

  segmentBadge(seg) {
    if (seg === 'VIP') return '<span class="inline-flex items-center whitespace-nowrap px-2.5 py-0.5 rounded-full text-xs font-semibold bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-300">VIP</span>';
    if (seg === 'Quay lại') return '<span class="inline-flex items-center whitespace-nowrap px-2.5 py-0.5 rounded-full text-xs font-semibold bg-blue-100 text-blue-800 dark:bg-blue-900/40 dark:text-blue-300">Quay lại</span>';
    return '<span class="inline-flex items-center whitespace-nowrap px-2.5 py-0.5 rounded-full text-xs font-semibold bg-slate-100 text-slate-700 dark:bg-slate-700 dark:text-slate-300">Mới</span>';
  },

  channelBadge(ch) {
    const map = {
      'Shopee': 'bg-orange-100 text-orange-800 dark:bg-orange-900/40 dark:text-orange-300',
      'TikTok Shop': 'bg-slate-900 text-white dark:bg-slate-700 dark:text-slate-100',
      'Lazada': 'bg-indigo-100 text-indigo-800 dark:bg-indigo-900/40 dark:text-indigo-300',
      'Tiki': 'bg-sky-100 text-sky-800 dark:bg-sky-900/40 dark:text-sky-300',
      'Website': 'bg-emerald-100 text-emerald-800 dark:bg-emerald-900/40 dark:text-emerald-300',
    };
    const cls = map[ch] || 'bg-slate-100 text-slate-700 dark:bg-slate-700 dark:text-slate-200';
    return `<span class="inline-flex items-center px-2 py-0.5 rounded-md text-xs font-medium ${cls}">${this.esc(ch)}</span>`;
  },

  starsHtml(rating) {
    if (rating === null || rating === undefined) {
      return '<span class="text-xs text-slate-400">Chưa đánh giá</span>';
    }
    const r = Number(rating);
    return `<span class="inline-flex items-center gap-1 text-amber-500 font-semibold tabular-nums text-xs">
      <svg class="w-3.5 h-3.5 fill-current" viewBox="0 0 20 20"><path d="M9.049 2.927c.3-.921 1.603-.921 1.902 0l1.07 3.292a1 1 0 00.95.69h3.462c.969 0 1.371 1.24.588 1.81l-2.8 2.034a1 1 0 00-.364 1.118l1.07 3.292c.3.921-.755 1.688-1.54 1.118l-2.8-2.034a1 1 0 00-1.175 0l-2.8 2.034c-.784.57-1.838-.197-1.539-1.118l1.07-3.292a1 1 0 00-.364-1.118L2.98 8.72c-.783-.57-.38-1.81.588-1.81h3.461a1 1 0 00.951-.69l1.07-3.292z"/></svg>
      ${fmtDecimal.format(r)}
    </span>`;
  }
};
