// SalesCore Local — Main 6-Screen SPA Controller

window.App = {
  state: {
    currentUser: null,
    currentView: 'dashboard',
    meta: null,
    dashboardData: null,
    productChartMode: 'sku',
    ordersPage: 1,
    ordersSortBy: 'order_date',
    ordersSortDir: 'desc',
    customersPage: 1,
    customersSortBy: 'customer_code',
    customersSortDir: 'asc',
    allProducts: [],
    allCustomers: [],
    allCampaigns: [],
    allUsers: [],
    orderFormItems: [],
    orderDiscountPct: 0,
    orderSelectedCustomerCode: null,
    editingOrderId: null,
    editingOrderSnapshot: null,
    currentPreview: null,
  },

  metaHeaders: {
    dashboard: ['Tổng quan Kinh doanh', 'Phân tích doanh thu, lợi nhuận, khách hàng và hiệu quả chiến dịch thời gian thực'],
    orders: ['Quản lý Đơn hàng', 'Tìm kiếm, lọc đa tiêu chí, thêm/sửa đơn đa SKU và phát hiện đơn lỗ gộp'],
    products: ['Danh mục Sản phẩm & Tồn kho', 'Quản lý SKU, giá bán/giá vốn, biên lợi nhuận và nhật ký nhập xuất tồn kho'],
    customers: ['Hồ sơ & Hiệu suất Khách hàng (CRM)', '5 chỉ số KPI tổng quan, phân khúc khách hàng và Hồ sơ 360°'],
    campaigns: ['Chiến dịch Marketing, Voucher & Traffic', 'Quản lý cặp Chiến dịch ↔ Mã voucher và đo lường hiệu quả chi phí giảm giá'],
    system: ['Dữ liệu & Quản trị CSDL SQLite', 'Import 1 chạm từ Google Sheets / .xlsx (Dry-Run Preview), Export & Backup .db'],
    users: ['Nhân viên & Tài khoản người dùng', 'Tạo tài khoản nhân viên, phân quyền Quản trị viên / Nhân viên và quản lý trạng thái đăng nhập'],
  },

  timers: {},

  async init() {
    this.setupDropzone();
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape') {
        this.closeModal();
        this.closeDrawer();
      }
    });
    document.addEventListener('click', (e) => {
      const dd = document.getElementById('of-cust-dropdown');
      const inp = document.getElementById('of-cust-search');
      if (dd && !dd.classList.contains('hidden') && !dd.contains(e.target) && e.target !== inp) {
        dd.classList.add('hidden');
      }
    });

    try {
      const me = await Utils.api('/api/auth/me');
      if (me.authenticated && me.user) {
        await this.enterApp(me.user);
      } else {
        this.showLoginScreen();
      }
    } catch (_) {
      this.showLoginScreen();
    }
  },

  showLoginScreen() {
    this.state.currentUser = null;
    document.getElementById('app-shell').classList.add('hidden');
    document.getElementById('login-screen').classList.remove('hidden');
    const errEl = document.getElementById('login-error');
    if (errEl) errEl.classList.add('hidden');
    const u = document.getElementById('login-username');
    if (u) setTimeout(() => u.focus(), 50);
  },

  handleUnauthorized() {
    if (this.state.currentUser) {
      Utils.toast('Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.', 'warning');
    }
    this.showLoginScreen();
  },

  fillDemoLogin(username, password) {
    document.getElementById('login-username').value = username;
    document.getElementById('login-password').value = password;
    document.getElementById('login-error').classList.add('hidden');
  },

  toggleLoginPassword() {
    const inp = document.getElementById('login-password');
    if (inp) inp.type = inp.type === 'password' ? 'text' : 'password';
  },

  async submitLogin(e) {
    e.preventDefault();
    const errEl = document.getElementById('login-error');
    const btn = document.getElementById('login-submit-btn');
    errEl.classList.add('hidden');
    btn.disabled = true;
    btn.textContent = 'Đang đăng nhập...';
    try {
      const res = await Utils.api('/api/auth/login', {
        method: 'POST',
        body: {
          username: document.getElementById('login-username').value.trim(),
          password: document.getElementById('login-password').value,
        },
      });
      document.getElementById('login-password').value = '';
      Utils.toast(`Xin chào, ${res.user.full_name}!`);
      await this.enterApp(res.user);
    } catch (err) {
      errEl.textContent = err.message;
      errEl.classList.remove('hidden');
    } finally {
      btn.disabled = false;
      btn.textContent = 'Đăng nhập';
    }
  },

  async enterApp(user) {
    this.state.currentUser = user;
    document.getElementById('login-screen').classList.add('hidden');
    document.getElementById('app-shell').classList.remove('hidden');

    document.getElementById('current-user-name').textContent = user.full_name;
    document.getElementById('current-user-username').textContent = `@${user.username}`;
    document.getElementById('current-user-role-badge').innerHTML = user.role === 'admin'
      ? '<span class="px-2 py-0.5 rounded-full text-[10px] font-bold whitespace-nowrap bg-blue-100 text-blue-700 dark:bg-blue-900/40 dark:text-blue-300">Admin</span>'
      : '<span class="px-2 py-0.5 rounded-full text-[10px] font-bold whitespace-nowrap bg-emerald-100 text-emerald-700 dark:bg-emerald-900/40 dark:text-emerald-300">Nhân viên</span>';

    const isAdmin = user.role === 'admin';
    const navUsers = document.getElementById('nav-users-btn');
    const navSystem = document.getElementById('nav-system-btn');
    const dbStatus = document.getElementById('sidebar-db-status');
    if (navUsers) navUsers.classList.toggle('hidden', !isAdmin);
    if (navSystem) navSystem.classList.toggle('hidden', !isAdmin);
    if (dbStatus) dbStatus.classList.toggle('hidden', !isAdmin);

    await this.refreshMetaAndHealth();
    await this.navigate('dashboard');
  },

  async logout() {
    try {
      await Utils.api('/api/auth/logout', { method: 'POST' });
    } catch (_) {}
    Utils.toast('Đã đăng xuất thành công.', 'info');
    this.showLoginScreen();
  },

  openChangePasswordModal() {
    this.openModal(`
      <form onsubmit="App.submitChangePassword(event)" class="p-6 space-y-4 bg-white dark:bg-slate-900">
        <div class="flex items-center justify-between border-b border-slate-200 dark:border-slate-800 pb-3">
          <h3 class="text-base font-bold">Đổi mật khẩu tài khoản</h3>
          <button type="button" onclick="App.closeModal()" class="p-1.5 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800">
            <svg class="w-5 h-5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M6 18L18 6M6 6l12 12"/></svg>
          </button>
        </div>
        <div class="space-y-3 text-xs">
          <div>
            <label for="cp-current" class="block font-semibold mb-1">Mật khẩu hiện tại *</label>
            <input id="cp-current" type="password" required class="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800" />
          </div>
          <div>
            <label for="cp-new" class="block font-semibold mb-1">Mật khẩu mới (tối thiểu 6 ký tự) *</label>
            <input id="cp-new" type="password" minlength="6" required class="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800" />
          </div>
          <div>
            <label for="cp-confirm" class="block font-semibold mb-1">Nhập lại mật khẩu mới *</label>
            <input id="cp-confirm" type="password" minlength="6" required class="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800" />
          </div>
        </div>
        <div class="flex justify-end gap-2 pt-2 border-t border-slate-200 dark:border-slate-800">
          <button type="button" onclick="App.closeModal()" class="px-4 py-2 rounded-xl border border-slate-200 dark:border-slate-700 text-xs font-semibold">Hủy</button>
          <button type="submit" class="px-5 py-2 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold">Cập nhật mật khẩu</button>
        </div>
      </form>
    `, 'max-w-md');
  },

  async submitChangePassword(e) {
    e.preventDefault();
    const cur = document.getElementById('cp-current').value;
    const nw = document.getElementById('cp-new').value;
    const cf = document.getElementById('cp-confirm').value;
    if (nw !== cf) return Utils.toast('Mật khẩu nhập lại không khớp.', 'warning');
    try {
      await Utils.api('/api/auth/change-password', {
        method: 'POST',
        body: { current_password: cur, new_password: nw },
      });
      Utils.toast('Đã đổi mật khẩu thành công.');
      this.closeModal();
    } catch (err) {
      Utils.toast(err.message, 'error');
    }
  },

  toggleMobileSidebar(open) {
    const sb = document.getElementById('sidebar');
    const bd = document.getElementById('sidebar-backdrop');
    if (open) {
      sb.classList.remove('-translate-x-full');
      bd.classList.remove('hidden');
    } else {
      sb.classList.add('-translate-x-full');
      bd.classList.add('hidden');
    }
  },

  toggleTheme() {
    const isDark = document.documentElement.classList.toggle('dark');
    localStorage.setItem('theme', isDark ? 'dark' : 'light');
    if (this.state.currentView === 'dashboard' && this.state.dashboardData) {
      this.renderDashboardCharts();
    }
  },

  async navigate(view) {
    if ((view === 'system' || view === 'users') && this.state.currentUser?.role !== 'admin') {
      Utils.toast('Chỉ Quản trị viên mới có quyền truy cập mục này.', 'warning');
      view = 'dashboard';
    }
    this.state.currentView = view;
    this.toggleMobileSidebar(false);

    document.querySelectorAll('.view-section').forEach(el => el.classList.add('hidden'));
    const target = document.getElementById(`view-${view}`);
    if (target) target.classList.remove('hidden');

    document.querySelectorAll('[data-nav]').forEach(btn => {
      btn.classList.toggle('active', btn.dataset.nav === view);
    });

    const [title, subtitle] = this.metaHeaders[view] || ['SalesCore Local', ''];
    document.getElementById('page-title').textContent = title;
    document.getElementById('page-subtitle').textContent = subtitle;

    if (view === 'dashboard') await this.loadDashboard();
    else if (view === 'orders') await this.loadOrders(this.state.ordersPage);
    else if (view === 'products') await this.loadProducts();
    else if (view === 'customers') await this.loadCustomers(this.state.customersPage);
    else if (view === 'campaigns') await this.loadCampaigns();
    else if (view === 'system') await this.loadSystemView();
    else if (view === 'users') await this.loadUsers();
  },

  async refreshMetaAndHealth() {
    try {
      const [meta, health] = await Promise.all([
        Utils.api('/api/system/meta'),
        Utils.api('/api/system/health'),
      ]);
      this.state.meta = meta;
      const c = health.counts;
      document.getElementById('sidebar-db-counts').textContent =
        `${Utils.number(c.orders)} đơn · ${Utils.number(c.customers)} KH · ${Utils.number(c.products)} SKU`;
      const urlInput = document.getElementById('sys-gsheet-url');
      if (urlInput && !urlInput.value) urlInput.value = meta.default_gsheet_url || '';
      const autoToggle = document.getElementById('toggle-auto-deduct');
      if (autoToggle) autoToggle.checked = !!meta.auto_deduct_stock;
    } catch (err) {
      console.error(err);
    }
  },

  async ensureFormCatalogs() {
    const [pRes, cRes, campRes] = await Promise.all([
      Utils.api('/api/products'),
      Utils.api('/api/customers?page=1&page_size=500'),
      Utils.api('/api/campaigns?include_inactive=true'),
    ]);
    this.state.allProducts = pRes.items || [];
    this.state.allCustomers = cRes.items || [];
    this.state.allCampaigns = campRes.items || [];
  },

  populateSelect(elId, options, placeholder = 'Tất cả', preserveValue = true) {
    const el = document.getElementById(elId);
    if (!el) return;
    const prev = preserveValue ? el.value : '';
    const html = [`<option value="">${Utils.esc(placeholder)}</option>`]
      .concat(options.map(o => {
        const val = typeof o === 'string' ? o : o.value;
        const label = typeof o === 'string' ? o : o.label;
        return `<option value="${Utils.esc(val)}">${Utils.esc(label)}</option>`;
      }))
      .join('');
    el.innerHTML = html;
    if (prev && options.some(o => (typeof o === 'string' ? o : o.value) === prev)) {
      el.value = prev;
    }
  },

  // SCREEN 1: DASHBOARD
  async loadDashboard() {
    try {
      const qs = Utils.qs({
        month: document.getElementById('dash-month')?.value,
        date_from: document.getElementById('dash-date-from')?.value,
        date_to: document.getElementById('dash-date-to')?.value,
        channel: document.getElementById('dash-channel')?.value,
        region: document.getElementById('dash-region')?.value,
        category: document.getElementById('dash-category')?.value,
        segment: document.getElementById('dash-segment')?.value,
      });
      const data = await Utils.api(`/api/dashboard${qs}`);
      this.state.dashboardData = data;

      const f = data.filters;
      this.populateSelect('dash-month', f.months, 'Tất cả tháng');
      this.populateSelect('dash-channel', f.channels, 'Tất cả kênh');
      this.populateSelect('dash-category', f.categories, 'Tất cả ngành');
      this.populateSelect('ord-month', f.months, 'Mọi tháng');
      this.populateSelect('ord-channel', f.channels, 'Mọi kênh');
      this.populateSelect('prod-category', f.categories, 'Mọi ngành hàng');
      this.populateSelect('camp-month', f.months, 'Mọi tháng');
      this.populateSelect('camp-channel', f.channels, 'Mọi kênh');

      if (this.state.meta) {
        this.populateSelect('ord-traffic', this.state.meta.traffic_sources, 'Mọi nguồn traffic');
      }

      this.renderDashboardKPIs(data.kpi);
      this.renderDashboardCharts();
      this.renderDashboardAlerts(data.alerts);
      this.refreshMetaAndHealth();
    } catch (err) {
      Utils.toast(err.message, 'error');
    }
  },

  resetDashboardFilters() {
    ['dash-month', 'dash-date-from', 'dash-date-to', 'dash-channel', 'dash-region', 'dash-category', 'dash-segment'].forEach(id => {
      const el = document.getElementById(id);
      if (el) el.value = '';
    });
    this.loadDashboard();
  },

  renderDashboardKPIs(k) {
    const cards = [
      { label: 'Tổng Doanh thu', value: Utils.currency(k.total_revenue), sub: `SL bán: ${Utils.number(k.total_quantity)} · GG: ${Utils.compactCurrency(k.total_discount)}`, accent: 'text-blue-600 dark:text-blue-400' },
      { label: 'Lợi nhuận gộp', value: Utils.currency(k.total_gross_profit), sub: `Biên lợi nhuận: ${Utils.percent(k.profit_margin_pct)}`, accent: k.total_gross_profit >= 0 ? 'text-emerald-600 dark:text-emerald-400' : 'text-rose-600' },
      { label: 'Tổng số Đơn hàng', value: Utils.number(k.order_count), sub: `KH phát sinh đơn: ${Utils.number(k.active_customers)}`, accent: 'text-indigo-600 dark:text-indigo-400' },
      { label: 'Giá trị TB / Đơn (AOV)', value: Utils.currency(k.aov), sub: 'Doanh thu bình quân mỗi đơn', accent: 'text-violet-600 dark:text-violet-400' },
      { label: 'Tổng Khách hàng', value: Utils.number(k.total_customers), sub: `VIP ${Utils.percent(k.vip_pct)} · Quay lại ${Utils.percent(k.returning_pct)}`, accent: 'text-amber-600 dark:text-amber-400' },
      { label: 'Đánh giá sao TB', value: k.avg_rating !== null ? `${k.avg_rating.toFixed(2)} / 5` : '—', sub: `${Utils.number(k.rated_count)} đơn có đánh giá`, accent: 'text-orange-500 dark:text-orange-400' },
    ];

    document.getElementById('dash-kpi-grid').innerHTML = cards.map(c => `
      <div class="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-4 shadow-xs flex flex-col justify-between">
        <div class="text-xs font-semibold text-slate-500 dark:text-slate-400">${c.label}</div>
        <div class="mt-2 text-lg xl:text-xl font-extrabold tabular-nums tracking-tight ${c.accent}">${c.value}</div>
        <div class="mt-1.5 text-[11px] text-slate-500 dark:text-slate-400 tabular-nums">${c.sub}</div>
      </div>
    `).join('');
  },

  switchProductChart(mode) {
    this.state.productChartMode = mode;
    const activeCls = 'px-2.5 py-1 rounded-md font-semibold bg-white dark:bg-slate-700 text-blue-600 dark:text-blue-300 shadow-xs';
    const idleCls = 'px-2.5 py-1 rounded-md font-medium text-slate-600 dark:text-slate-300';
    document.getElementById('tab-chart-sku').className = mode === 'sku' ? activeCls : idleCls;
    document.getElementById('tab-chart-cat').className = mode === 'category' ? activeCls : idleCls;
    if (this.state.dashboardData) {
      DashboardCharts.renderProductsOrCategories(mode, this.state.dashboardData.charts.top_products, this.state.dashboardData.charts.by_category);
    }
  },

  renderDashboardCharts() {
    const ch = this.state.dashboardData.charts;
    DashboardCharts.renderMonthly(ch.monthly);
    DashboardCharts.renderChannel(ch.by_channel);
    DashboardCharts.renderProductsOrCategories(this.state.productChartMode, ch.top_products, ch.by_category);
    DashboardCharts.renderRegionSegment(ch.by_region, ch.by_segment);
  },

  renderDashboardAlerts(alerts) {
    const lossEl = document.getElementById('dash-loss-orders');
    if (!alerts.loss_orders.length) {
      lossEl.innerHTML = '<div class="py-6 text-center text-xs text-slate-500">Không có đơn hàng lợi nhuận âm trong bộ lọc hiện tại.</div>';
    } else {
      lossEl.innerHTML = `
        <table class="w-full text-xs">
          <thead class="text-slate-500 border-b border-slate-100 dark:border-slate-800">
            <tr>
              <th class="py-2 text-left">Mã đơn</th>
              <th class="py-2 text-left">Ngày</th>
              <th class="py-2 text-left">Khách hàng</th>
              <th class="py-2 text-right">Doanh thu</th>
              <th class="py-2 text-right">Lợi nhuận gộp</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-100 dark:divide-slate-800">
            ${alerts.loss_orders.map(o => `
              <tr class="hover:bg-rose-50/50 dark:hover:bg-rose-950/20 cursor-pointer" onclick="App.openOrderDetail(${o.id})">
                <td class="py-2 font-mono font-semibold text-blue-600 dark:text-blue-400">${Utils.esc(o.order_code)}</td>
                <td class="py-2 tabular-nums">${Utils.dateVN(o.order_date)}</td>
                <td class="py-2">${Utils.esc(o.customer_name)}</td>
                <td class="py-2 text-right tabular-nums">${Utils.currency(o.revenue)}</td>
                <td class="py-2 text-right tabular-nums font-bold text-rose-600 dark:text-rose-400">${Utils.currency(o.gross_profit)}</td>
              </tr>
            `).join('')}
          </tbody>
        </table>`;
    }

    const lowEl = document.getElementById('dash-low-stock');
    if (!alerts.low_stock_products.length) {
      lowEl.innerHTML = '<div class="py-6 text-center text-xs text-slate-500">Tất cả sản phẩm đang kinh doanh đều đủ tồn kho an toàn.</div>';
    } else {
      lowEl.innerHTML = `
        <table class="w-full text-xs">
          <thead class="text-slate-500 border-b border-slate-100 dark:border-slate-800">
            <tr>
              <th class="py-2 text-left">SKU</th>
              <th class="py-2 text-left">Sản phẩm</th>
              <th class="py-2 text-right">Tồn kho</th>
              <th class="py-2 text-right">Thao tác</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-100 dark:divide-slate-800">
            ${alerts.low_stock_products.slice(0, 8).map(p => `
              <tr class="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                <td class="py-2 font-mono font-semibold">${Utils.esc(p.sku)}</td>
                <td class="py-2 truncate max-w-[200px]">${Utils.esc(p.name)}</td>
                <td class="py-2 text-right tabular-nums font-bold ${p.stock_qty <= 0 ? 'text-rose-600' : 'text-amber-600'}">${Utils.number(p.stock_qty)} ${Utils.esc(p.unit)}</td>
                <td class="py-2 text-right">
                  <button type="button" onclick="App.openStockModal('${Utils.esc(p.sku)}')" class="text-blue-600 dark:text-blue-400 font-semibold hover:underline">Nhập kho</button>
                </td>
              </tr>
            `).join('')}
          </tbody>
        </table>`;
    }
  },

  openLossOrders() {
    document.getElementById('ord-loss-only').checked = true;
    this.navigate('orders');
  },

  // SCREEN 2: ORDERS
  debouncedLoadOrders() {
    clearTimeout(this.timers.orders);
    this.timers.orders = setTimeout(() => this.loadOrders(1), 250);
  },

  sortOrders(col) {
    if (this.state.ordersSortBy === col) {
      this.state.ordersSortDir = this.state.ordersSortDir === 'asc' ? 'desc' : 'asc';
    } else {
      this.state.ordersSortBy = col;
      this.state.ordersSortDir = 'desc';
    }
    this.loadOrders(1);
  },

  resetOrderFilters() {
    ['ord-search', 'ord-month', 'ord-channel', 'ord-campaign', 'ord-traffic', 'ord-region', 'ord-rating'].forEach(id => {
      const el = document.getElementById(id);
      if (el) el.value = '';
    });
    document.getElementById('ord-loss-only').checked = false;
    this.loadOrders(1);
  },

  async loadOrders(page = 1) {
    this.state.ordersPage = page;
    try {
      if (!this.state.allCampaigns.length) {
        const cRes = await Utils.api('/api/campaigns?include_inactive=true');
        this.state.allCampaigns = cRes.items || [];
      }
      this.populateSelect('ord-campaign', this.state.allCampaigns.map(c => c.campaign_name), 'Mọi chiến dịch');

      const qs = Utils.qs({
        search: document.getElementById('ord-search')?.value,
        month: document.getElementById('ord-month')?.value,
        channel: document.getElementById('ord-channel')?.value,
        campaign_name: document.getElementById('ord-campaign')?.value,
        traffic_source: document.getElementById('ord-traffic')?.value,
        region: document.getElementById('ord-region')?.value,
        rating: document.getElementById('ord-rating')?.value,
        loss_only: document.getElementById('ord-loss-only')?.checked ? 'true' : '',
        sort_by: this.state.ordersSortBy,
        sort_dir: this.state.ordersSortDir,
        page,
        page_size: 25,
      });
      const data = await Utils.api(`/api/orders${qs}`);
      const s = data.summary;
      document.getElementById('ord-summary-bar').innerHTML = `
        <span>Tổng: <strong>${Utils.number(data.total)}</strong> đơn</span>
        <span>Doanh thu: <strong class="text-blue-600 dark:text-blue-400">${Utils.currency(s.total_revenue)}</strong></span>
        <span>Lợi nhuận gộp: <strong class="${s.total_gross_profit < 0 ? 'text-rose-600 dark:text-rose-400' : 'text-emerald-600 dark:text-emerald-400'}">${Utils.currency(s.total_gross_profit)}</strong></span>
        ${s.loss_count > 0 ? `<span class="text-rose-600 font-semibold">Đơn lỗ gộp: ${s.loss_count}</span>` : ''}
      `;

      const tbody = document.getElementById('orders-tbody');
      if (!data.items.length) {
        tbody.innerHTML = '<tr><td colspan="11" class="px-4 py-12 text-center text-slate-500">Chưa có đơn hàng phù hợp bộ lọc.</td></tr>';
      } else {
        tbody.innerHTML = data.items.map(o => `
          <tr class="hover:bg-slate-50 dark:hover:bg-slate-800/40 transition">
            <td class="px-4 py-3 font-mono text-xs font-bold">
              <button type="button" onclick="App.openOrderDetail(${o.id})" class="text-blue-600 dark:text-blue-400 hover:underline">${Utils.esc(o.order_code)}</button>
              ${o.is_loss ? '<div class="mt-0.5"><span class="inline-flex items-center px-1.5 py-0.5 rounded text-[10px] font-bold bg-rose-100 text-rose-700 dark:bg-rose-900/50 dark:text-rose-300">Lỗ gộp</span></div>' : ''}
            </td>
            <td class="px-4 py-3 text-xs tabular-nums">${Utils.dateVN(o.order_date)}</td>
            <td class="px-4 py-3">
              <button type="button" onclick="App.openCustomer360('${Utils.esc(o.customer_code)}')" class="text-left hover:text-blue-600 dark:hover:text-blue-400">
                <div class="font-semibold text-xs">${Utils.esc(o.customer_name)}</div>
                <div class="text-[11px] text-slate-500 flex items-center gap-1.5 mt-0.5">
                  <span class="font-mono">${Utils.esc(o.customer_code)}</span>
                  ${Utils.segmentBadge(o.customer_segment_snapshot)}
                </div>
              </button>
            </td>
            <td class="px-4 py-3 max-w-[240px]">
              <div class="text-xs font-medium truncate" title="${Utils.esc(o.product_summary)}">${Utils.esc(o.product_summary || '—')}</div>
              <div class="text-[11px] text-slate-500 font-mono">${Utils.esc(o.sku_summary || '')}${o.item_count > 1 ? ` (${o.item_count} dòng)` : ''}</div>
            </td>
            <td class="px-4 py-3 text-right tabular-nums text-xs font-semibold">${Utils.number(o.total_quantity)}</td>
            <td class="px-4 py-3 text-right tabular-nums text-xs font-bold">${Utils.currency(o.total_revenue)}</td>
            <td class="px-4 py-3 text-right tabular-nums text-xs font-bold ${o.is_loss ? 'text-rose-600 dark:text-rose-400' : 'text-emerald-600 dark:text-emerald-400'}">${Utils.currency(o.total_gross_profit)}</td>
            <td class="px-4 py-3">
              <div>${Utils.channelBadge(o.channel)}</div>
              <div class="text-[11px] text-slate-500 mt-0.5">${Utils.esc(o.campaign_name)}${o.voucher_code ? ` · <span class="font-mono font-semibold text-indigo-600 dark:text-indigo-400">${Utils.esc(o.voucher_code)}</span>` : ''}</div>
            </td>
            <td class="px-4 py-3 text-xs">
              <div>${Utils.esc(o.shipping_city)}</div>
              <div class="text-[11px] text-slate-500">Miền ${Utils.esc(o.shipping_region)}</div>
            </td>
            <td class="px-4 py-3 text-right">${Utils.starsHtml(o.rating)}</td>
            <td class="px-4 py-3 text-right whitespace-nowrap space-x-1">
              <button type="button" onclick="App.openOrderDetail(${o.id})" class="px-2 py-1 rounded-lg text-xs font-medium text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800">Xem</button>
              <button type="button" onclick="App.openOrderModal(${o.id})" class="px-2 py-1 rounded-lg text-xs font-medium text-blue-600 dark:text-blue-400 hover:bg-blue-50 dark:hover:bg-blue-950/40">Sửa</button>
              <button type="button" onclick="App.deleteOrder(${o.id}, '${Utils.esc(o.order_code)}')" class="px-2 py-1 rounded-lg text-xs font-medium text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950/40">Xóa</button>
            </td>
          </tr>
        `).join('');
      }

      this.renderPagination('orders-pagination', data.page, data.total_pages, data.total, data.page_size, (p) => this.loadOrders(p));
    } catch (err) {
      Utils.toast(err.message, 'error');
    }
  },

  async openOrderDetail(orderId) {
    try {
      const o = await Utils.api(`/api/orders/${orderId}`);
      this.openModal(`
        <div class="p-6 space-y-5">
          <div class="flex items-start justify-between gap-4 border-b border-slate-200 dark:border-slate-800 pb-4">
            <div>
              <div class="flex items-center gap-2">
                <h3 class="text-lg font-bold font-mono text-slate-900 dark:text-white">${Utils.esc(o.order_code)}</h3>
                ${Utils.channelBadge(o.channel)}
                ${o.is_loss ? '<span class="px-2 py-0.5 rounded-full text-xs font-bold bg-rose-100 text-rose-700">Lỗ gộp</span>' : ''}
              </div>
              <p class="text-xs text-slate-500 mt-1">Ngày đặt: ${Utils.dateVN(o.order_date)} (Tháng ${Utils.esc(o.order_month)}) · Nguồn: ${Utils.esc(o.traffic_source)}</p>
            </div>
            <button type="button" onclick="App.closeModal()" class="p-1.5 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800">
              <svg class="w-5 h-5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M6 18L18 6M6 6l12 12"/></svg>
            </button>
          </div>

          <div class="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
            <div class="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-800/60 space-y-1">
              <div class="font-bold text-slate-500 uppercase text-[11px]">Khách hàng</div>
              <div class="font-bold text-sm">${Utils.esc(o.customer_name)} <span class="font-mono text-xs text-slate-500">(${Utils.esc(o.customer_code)})</span></div>
              <div>SĐT: ${Utils.esc(o.customer_phone || '—')} · Phân khúc lúc mua: ${Utils.segmentBadge(o.customer_segment_snapshot)}</div>
              <div>Giao đến: <strong>${Utils.esc(o.shipping_city)}</strong> (Miền ${Utils.esc(o.shipping_region)})</div>
            </div>
            <div class="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-800/60 space-y-1">
              <div class="font-bold text-slate-500 uppercase text-[11px]">Marketing &amp; Vận chuyển</div>
              <div>Chiến dịch: <strong>${Utils.esc(o.campaign_name)}</strong> ${o.voucher_code ? `(Voucher: <span class="font-mono font-bold text-indigo-600">${Utils.esc(o.voucher_code)}</span>)` : ''}</div>
              <div>Phí vận chuyển: <strong class="tabular-nums">${Utils.currency(o.shipping_fee)}</strong></div>
              <div>Đánh giá: ${Utils.starsHtml(o.rating)}</div>
              ${o.note ? `<div class="text-amber-600 dark:text-amber-400">Ghi chú: ${Utils.esc(o.note)}</div>` : ''}
            </div>
          </div>

          <div class="border border-slate-200 dark:border-slate-800 rounded-xl overflow-hidden">
            <table class="w-full text-xs">
              <thead class="bg-slate-50 dark:bg-slate-800/80 text-slate-500">
                <tr>
                  <th class="px-3 py-2 text-left">SKU / Sản phẩm</th>
                  <th class="px-3 py-2 text-right">SL</th>
                  <th class="px-3 py-2 text-right">Giá bán</th>
                  <th class="px-3 py-2 text-right">Giá vốn</th>
                  <th class="px-3 py-2 text-right">Giảm giá</th>
                  <th class="px-3 py-2 text-right">Doanh thu</th>
                  <th class="px-3 py-2 text-right">LN gộp</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-slate-100 dark:divide-slate-800">
                ${o.items.map(it => `
                  <tr>
                    <td class="px-3 py-2">
                      <div class="font-semibold">${Utils.esc(it.product_name_snapshot)}</div>
                      <div class="text-[11px] text-slate-500 font-mono">${Utils.esc(it.sku)} · ${Utils.esc(it.category_snapshot)}</div>
                    </td>
                    <td class="px-3 py-2 text-right tabular-nums">${Utils.number(it.quantity)}</td>
                    <td class="px-3 py-2 text-right tabular-nums">${Utils.currency(it.unit_sale_price)}</td>
                    <td class="px-3 py-2 text-right tabular-nums">${Utils.currency(it.unit_cost_price)}</td>
                    <td class="px-3 py-2 text-right tabular-nums text-amber-600">${Utils.currency(it.discount_amount)}</td>
                    <td class="px-3 py-2 text-right tabular-nums font-bold">${Utils.currency(it.revenue)}</td>
                    <td class="px-3 py-2 text-right tabular-nums font-bold ${it.gross_profit < 0 ? 'text-rose-600' : 'text-emerald-600'}">${Utils.currency(it.gross_profit)}</td>
                  </tr>
                `).join('')}
              </tbody>
            </table>
          </div>

          <div class="flex flex-wrap items-center justify-between gap-4 pt-2 border-t border-slate-200 dark:border-slate-800">
            <div class="flex items-center gap-5 text-sm tabular-nums">
              <div>Tổng doanh thu: <strong class="text-blue-600 dark:text-blue-400">${Utils.currency(o.total_revenue)}</strong></div>
              <div>Tổng lợi nhuận gộp: <strong class="${o.is_loss ? 'text-rose-600' : 'text-emerald-600'}">${Utils.currency(o.total_gross_profit)}</strong></div>
            </div>
            <div class="flex gap-2">
              <button type="button" onclick="App.openOrderModal(${o.id})" class="px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold">Sửa đơn</button>
              <button type="button" onclick="App.closeModal()" class="px-4 py-2 rounded-xl border border-slate-200 dark:border-slate-700 text-xs font-semibold">Đóng</button>
            </div>
          </div>
        </div>
      `);
    } catch (err) {
      Utils.toast(err.message, 'error');
    }
  },

  async openOrderModal(orderId = null) {
    try {
      await this.ensureFormCatalogs();
      let existing = null;
      const today = new Date().toISOString().slice(0, 10);
      if (orderId) existing = await Utils.api(`/api/orders/${orderId}`);
      this.state.editingOrderId = orderId;
      this.state.editingOrderSnapshot = existing;

      // Prepare product items (locked to catalog sale_price on create)
      this.state.orderFormItems = existing
        ? existing.items.map(it => ({
            sku: it.sku,
            quantity: it.quantity,
            unit_sale_price: it.unit_sale_price,
            unit_cost_price: it.unit_cost_price,
          }))
        : [{
            sku: this.state.allProducts[0]?.sku || '',
            quantity: 1,
            unit_sale_price: this.state.allProducts[0]?.sale_price || 0,
            unit_cost_price: this.state.allProducts[0]?.cost_price || 0,
          }];

      // Derive initial discount %
      if (existing) {
        const gross = existing.items.reduce((s, it) => s + Number(it.quantity) * Number(it.unit_sale_price), 0);
        const disc = existing.items.reduce((s, it) => s + Number(it.discount_amount || 0), 0);
        this.state.orderDiscountPct = gross > 0 ? Math.round((disc / gross) * 10000) / 100 : 0;
        this.state.orderSelectedCustomerCode = existing.customer_code;
      } else {
        this.state.orderDiscountPct = 0;
        this.state.orderSelectedCustomerCode = null;
      }

      const m = this.state.meta;
      const cityList = Object.keys(m.city_region_map || {});
      if (existing?.shipping_city && !cityList.includes(existing.shipping_city)) {
        cityList.unshift(existing.shipping_city);
      }
      const existingCust = existing
        ? this.state.allCustomers.find(c => c.customer_code === existing.customer_code)
        : null;

      this.openModal(`
        <form id="order-form" onsubmit="App.submitOrderForm(event)" class="p-6 space-y-5 bg-white dark:bg-slate-900">
          <!-- Header -->
          <div class="flex items-center justify-between border-b border-slate-200 dark:border-slate-800 pb-3.5">
            <div class="flex items-center gap-2.5">
              <h3 class="text-base font-bold text-slate-900 dark:text-white">${existing ? 'Chỉnh sửa đơn hàng' : 'Tạo đơn hàng mới'}</h3>
              <span class="inline-flex items-center px-2.5 py-0.5 rounded-full text-[11px] font-semibold font-mono bg-blue-50 text-blue-700 dark:bg-blue-900/40 dark:text-blue-300">
                ${existing ? Utils.esc(existing.order_code) : 'Mã đơn: Tự động tạo'}
              </span>
            </div>
            <button type="button" onclick="App.closeModal()" class="p-1.5 rounded-lg text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800">
              <svg class="w-5 h-5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M6 18L18 6M6 6l12 12"/></svg>
            </button>
          </div>

          <!-- Section 1: Tìm khách hàng cũ -->
          <div class="space-y-2">
            <div class="flex items-center justify-between">
              <label for="of-cust-search" class="text-xs font-bold text-slate-700 dark:text-slate-200">Tìm khách hàng cũ (chọn để tự điền)</label>
              <span id="of-cust-mode-badge"></span>
            </div>
            <div class="relative">
              <svg class="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M21 21l-5.197-5.197m0 0A7.5 7.5 0 105.196 5.196a7.5 7.5 0 0010.607 10.607z"/></svg>
              <input id="of-cust-search" type="search" autocomplete="off"
                placeholder="Gõ tên, số điện thoại hoặc mã KH để tìm khách hàng cũ..."
                onfocus="App.searchExistingCustomers(this.value)"
                oninput="App.searchExistingCustomers(this.value)"
                class="w-full pl-9 pr-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-xs focus:outline-none focus:ring-2 focus:ring-blue-500" />
              <div id="of-cust-dropdown" class="hidden absolute z-30 left-0 right-0 mt-1 max-h-52 overflow-y-auto rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 shadow-xl divide-y divide-slate-100 dark:divide-slate-700"></div>
            </div>
          </div>

          <!-- Section 2: Thông tin khách hàng (Tạo mới hoặc tự điền từ khách cũ) -->
          <div class="p-4 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700/80 space-y-3 text-xs">
            <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label for="of-cust-name" class="block font-semibold text-slate-700 dark:text-slate-200 mb-1">Tên khách hàng *</label>
                <input id="of-cust-name" type="text" required value="${Utils.esc(existingCust?.full_name || existing?.customer_name || '')}"
                  placeholder="Nhập họ và tên khách hàng..."
                  class="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900" />
              </div>
              <div>
                <label for="of-cust-phone" class="block font-semibold text-slate-700 dark:text-slate-200 mb-1">Số điện thoại</label>
                <input id="of-cust-phone" type="tel" value="${Utils.esc(existingCust?.phone || existing?.customer_phone || '')}"
                  placeholder="VD: 0901234567"
                  class="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900" />
              </div>
              <div>
                <label for="of-city" class="block font-semibold text-slate-700 dark:text-slate-200 mb-1">Thành phố *</label>
                <select id="of-city" required class="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900">
                  <option value="">-- Chọn thành phố --</option>
                  ${cityList.map(c => `<option value="${Utils.esc(c)}" ${(existing?.shipping_city || existingCust?.city || 'TP.HCM') === c ? 'selected' : ''}>${Utils.esc(c)}</option>`).join('')}
                </select>
              </div>
              <div>
                <label for="of-cust-address" class="block font-semibold text-slate-700 dark:text-slate-200 mb-1">Địa chỉ</label>
                <input id="of-cust-address" type="text" value="${Utils.esc(existingCust?.address || existing?.customer_address || '')}"
                  placeholder="Số nhà, đường, phường/xã, quận/huyện..."
                  class="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900" />
              </div>
            </div>
          </div>

          <!-- Section 3: Sản phẩm & Giá bán (chỉ hiển thị, không cho sửa giá) -->
          <div class="space-y-2">
            <div class="flex items-center justify-between">
              <span class="text-xs font-bold uppercase tracking-wide text-slate-500 dark:text-slate-400">Sản phẩm đặt mua</span>
              <button type="button" onclick="App.addOrderFormItem()" class="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-blue-50 dark:bg-blue-950/50 hover:bg-blue-100 text-blue-600 dark:text-blue-400 text-xs font-semibold transition">+ Thêm sản phẩm</button>
            </div>
            <div id="order-items-editor" class="space-y-2 max-h-56 overflow-y-auto pr-1"></div>
          </div>

          <!-- Section 4: Giảm giá (10% - 15% - 25%) & Tổng cộng -->
          <div class="rounded-xl p-4 bg-slate-50 dark:bg-slate-800/70 border border-slate-200 dark:border-slate-700 space-y-3 text-xs">
            <div class="flex flex-wrap items-center justify-between gap-3">
              <div class="flex flex-wrap items-center gap-2">
                <span class="font-bold text-slate-700 dark:text-slate-200">Giảm giá:</span>
                <div id="of-discount-pills" class="inline-flex items-center gap-1.5">
                  ${[0, 10, 15, 25].map(pct => `
                    <button type="button" data-disc-pct="${pct}" onclick="App.setOrderDiscountPct(${pct})"
                      class="px-3 py-1.5 rounded-lg text-xs font-bold border transition">${pct === 0 ? 'Không giảm' : `${pct}%`}</button>
                  `).join('')}
                </div>
                <div class="inline-flex items-center gap-1 ml-1">
                  <input id="of-discount-custom" type="number" min="0" max="100" step="0.5" value="${this.state.orderDiscountPct}"
                    oninput="App.setOrderDiscountPct(this.value, true)"
                    class="w-16 px-2 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-right tabular-nums font-semibold" />
                  <span class="font-semibold text-slate-500">%</span>
                </div>
              </div>
            </div>
            <div id="order-form-totals" class="pt-2.5 border-t border-slate-200 dark:border-slate-700"></div>
          </div>

          <!-- Hidden defaults for optional fields (kept out of sight) -->
          <input type="hidden" id="of-date" value="${Utils.esc(existing?.order_date || today)}" />
          <input type="hidden" id="of-channel" value="${Utils.esc(existing?.channel || 'Website')}" />
          <input type="hidden" id="of-campaign" value="${Utils.esc(existing?.campaign_name || 'Không chiến dịch')}" />
          <input type="hidden" id="of-traffic" value="${Utils.esc(existing?.traffic_source || 'Direct')}" />
          <input type="hidden" id="of-voucher" value="${Utils.esc(existing?.voucher_code || '')}" />
          <input type="hidden" id="of-ship-fee" value="${existing?.shipping_fee ?? 0}" />
          <input type="hidden" id="of-rating" value="${existing?.rating ?? ''}" />
          <input type="hidden" id="of-note" value="${Utils.esc(existing?.note || '')}" />

          <div class="flex justify-end gap-2.5 pt-2 border-t border-slate-200 dark:border-slate-800">
            <button type="button" onclick="App.closeModal()" class="px-4 py-2 rounded-xl border border-slate-200 dark:border-slate-700 text-xs font-semibold hover:bg-slate-100 dark:hover:bg-slate-800 transition">Hủy bỏ</button>
            <button type="submit" class="px-5 py-2.5 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold shadow-sm transition">Lưu đơn hàng</button>
          </div>
        </form>
      `, 'max-w-2xl');

      this.updateCustomerModeBadge();
      this.renderOrderFormItems();
      this.syncDiscountButtons();
    } catch (err) {
      Utils.toast(err.message, 'error');
    }
  },

  updateCustomerModeBadge() {
    const badge = document.getElementById('of-cust-mode-badge');
    if (!badge) return;
    const code = this.state.orderSelectedCustomerCode;
    const nameInput = document.getElementById('of-cust-name');
    const phoneInput = document.getElementById('of-cust-phone');
    const addrInput = document.getElementById('of-cust-address');
    if (code) {
      badge.innerHTML = `
        <span class="inline-flex items-center gap-2">
          <span class="px-2 py-0.5 rounded-full text-[11px] font-semibold bg-emerald-100 text-emerald-800 dark:bg-emerald-900/40 dark:text-emerald-300">Khách cũ: ${Utils.esc(code)}</span>
          ${!this.state.editingOrderId ? '<button type="button" onclick="App.clearSelectedCustomer()" class="text-[11px] font-semibold text-blue-600 dark:text-blue-400 hover:underline">Nhập khách mới</button>' : ''}
        </span>
      `;
      if (nameInput) nameInput.readOnly = true;
      if (phoneInput) phoneInput.readOnly = true;
      if (addrInput) addrInput.readOnly = true;
    } else {
      badge.innerHTML = '<span class="px-2 py-0.5 rounded-full text-[11px] font-semibold bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-300">Khách mới · Tự động tạo mã KH</span>';
      if (nameInput) nameInput.readOnly = false;
      if (phoneInput) phoneInput.readOnly = false;
      if (addrInput) addrInput.readOnly = false;
    }
  },

  searchExistingCustomers(query) {
    const dd = document.getElementById('of-cust-dropdown');
    if (!dd) return;
    const q = (query || '').trim().toLowerCase();
    const matches = this.state.allCustomers.filter(c => {
      if (!q) return true;
      return (
        (c.full_name || '').toLowerCase().includes(q) ||
        (c.phone || '').toLowerCase().includes(q) ||
        (c.customer_code || '').toLowerCase().includes(q)
      );
    }).slice(0, 10);

    if (!matches.length) {
      dd.innerHTML = '<div class="px-3.5 py-3 text-xs text-slate-500">Không tìm thấy khách cũ phù hợp. Bạn có thể nhập trực tiếp bên dưới để tạo khách mới.</div>';
    } else {
      dd.innerHTML = matches.map(c => `
        <button type="button" onclick="App.selectExistingCustomer('${Utils.esc(c.customer_code)}')"
          class="w-full text-left px-3.5 py-2.5 hover:bg-blue-50 dark:hover:bg-slate-700/70 transition flex items-center justify-between gap-2 text-xs">
          <div>
            <div class="font-semibold text-slate-900 dark:text-white">${Utils.esc(c.full_name)} <span class="font-mono text-[11px] text-blue-600 dark:text-blue-400">(${Utils.esc(c.customer_code)})</span></div>
            <div class="text-[11px] text-slate-500 dark:text-slate-400">${Utils.esc(c.phone || 'Chưa có SĐT')} · ${Utils.esc(c.city || '—')}${c.address ? ` · ${Utils.esc(c.address)}` : ''}</div>
          </div>
          ${Utils.segmentBadge(c.segment)}
        </button>
      `).join('');
    }
    dd.classList.remove('hidden');
  },

  selectExistingCustomer(code) {
    const c = this.state.allCustomers.find(x => x.customer_code === code);
    if (!c) return;
    this.state.orderSelectedCustomerCode = c.customer_code;
    document.getElementById('of-cust-name').value = c.full_name || '';
    document.getElementById('of-cust-phone').value = c.phone || '';
    document.getElementById('of-cust-address').value = c.address || '';
    const citySel = document.getElementById('of-city');
    if (c.city && citySel) {
      if (![...citySel.options].some(opt => opt.value === c.city)) {
        const opt = document.createElement('option');
        opt.value = c.city;
        opt.textContent = c.city;
        citySel.appendChild(opt);
      }
      citySel.value = c.city;
    }
    document.getElementById('of-cust-search').value = '';
    document.getElementById('of-cust-dropdown').classList.add('hidden');
    this.updateCustomerModeBadge();
  },

  clearSelectedCustomer() {
    this.state.orderSelectedCustomerCode = null;
    document.getElementById('of-cust-name').value = '';
    document.getElementById('of-cust-phone').value = '';
    document.getElementById('of-cust-address').value = '';
    document.getElementById('of-cust-search').value = '';
    document.getElementById('of-cust-dropdown').classList.add('hidden');
    this.updateCustomerModeBadge();
    document.getElementById('of-cust-name').focus();
  },

  addOrderFormItem() {
    const first = this.state.allProducts[0];
    this.state.orderFormItems.push({
      sku: first?.sku || '',
      quantity: 1,
      unit_sale_price: first?.sale_price || 0,
      unit_cost_price: first?.cost_price || 0,
    });
    this.renderOrderFormItems();
  },

  removeOrderFormItem(idx) {
    if (this.state.orderFormItems.length <= 1) return;
    this.state.orderFormItems.splice(idx, 1);
    this.renderOrderFormItems();
  },

  onOrderItemSkuChange(idx, sku) {
    const prod = this.state.allProducts.find(p => p.sku === sku);
    const it = this.state.orderFormItems[idx];
    it.sku = sku;
    if (prod) {
      it.unit_sale_price = prod.sale_price;
      it.unit_cost_price = prod.cost_price;
    }
    this.renderOrderFormItems();
  },

  onOrderItemQtyChange(idx, val) {
    const qty = Math.max(1, parseInt(val || '1', 10) || 1);
    this.state.orderFormItems[idx].quantity = qty;
    const lineTotalEl = document.getElementById(`of-line-total-${idx}`);
    if (lineTotalEl) {
      lineTotalEl.textContent = Utils.currency(qty * Number(this.state.orderFormItems[idx].unit_sale_price || 0));
    }
    this.updateOrderFormTotals();
  },

  setOrderDiscountPct(val, fromInput = false) {
    let pct = Number(val);
    if (isNaN(pct) || pct < 0) pct = 0;
    if (pct > 100) pct = 100;
    this.state.orderDiscountPct = pct;
    if (!fromInput) {
      const inp = document.getElementById('of-discount-custom');
      if (inp) inp.value = pct;
    }
    this.syncDiscountButtons();
    this.updateOrderFormTotals();
  },

  syncDiscountButtons() {
    const pct = Number(this.state.orderDiscountPct || 0);
    document.querySelectorAll('#of-discount-pills [data-disc-pct]').forEach(btn => {
      const val = Number(btn.dataset.discPct);
      const isActive = Math.abs(val - pct) < 0.001;
      btn.className = isActive
        ? 'px-3 py-1.5 rounded-lg text-xs font-bold border border-blue-600 bg-blue-600 text-white shadow-xs transition'
        : 'px-3 py-1.5 rounded-lg text-xs font-semibold border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-700 dark:text-slate-200 hover:border-blue-400 transition';
    });
  },

  renderOrderFormItems() {
    const container = document.getElementById('order-items-editor');
    container.innerHTML = this.state.orderFormItems.map((it, idx) => {
      const lineSub = Number(it.quantity || 1) * Number(it.unit_sale_price || 0);
      return `
      <div class="grid grid-cols-12 gap-2.5 items-end p-3 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700 text-xs">
        <div class="col-span-12 sm:col-span-6">
          <label class="block text-[10px] font-semibold text-slate-500 mb-1">Sản phẩm</label>
          <select onchange="App.onOrderItemSkuChange(${idx}, this.value)" class="w-full px-2.5 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 font-medium">
            ${this.state.allProducts.map(p => `<option value="${Utils.esc(p.sku)}" ${p.sku === it.sku ? 'selected' : ''}>${Utils.esc(p.sku)} — ${Utils.esc(p.name)}</option>`).join('')}
          </select>
        </div>
        <div class="col-span-4 sm:col-span-2">
          <label class="block text-[10px] font-semibold text-slate-500 mb-1">Số lượng</label>
          <input type="number" min="1" value="${it.quantity}" oninput="App.onOrderItemQtyChange(${idx}, this.value)" class="w-full px-2.5 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-right tabular-nums font-semibold" />
        </div>
        <div class="col-span-6 sm:col-span-3">
          <label class="block text-[10px] font-semibold text-slate-500 mb-1">Giá bán (niêm yết)</label>
          <div class="px-2.5 py-2 rounded-lg bg-slate-100 dark:bg-slate-900/70 border border-slate-200 dark:border-slate-700 text-right tabular-nums font-bold text-slate-800 dark:text-slate-100 select-none" title="Giá bán lấy tự động từ danh mục sản phẩm">
            ${Utils.currency(it.unit_sale_price)}
          </div>
        </div>
        <div class="col-span-2 sm:col-span-1 flex flex-col items-end justify-end">
          <button type="button" onclick="App.removeOrderFormItem(${idx})" ${this.state.orderFormItems.length <= 1 ? 'disabled' : ''} class="p-2 rounded-lg text-rose-500 hover:bg-rose-50 dark:hover:bg-rose-950/40 disabled:opacity-30" title="Xóa dòng">
            <svg class="w-4 h-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M14.74 9l-.346 9m-4.788 0L9.26 9m9.968-3.21c.342.052.682.107 1.022.166m-1.022-.165L18.16 19.673a2.25 2.25 0 01-2.244 2.077H8.084a2.25 2.25 0 01-2.244-2.077L4.772 5.79m14.456 0a48.108 48.108 0 00-3.478-.397m-12 .562c.34-.059.68-.114 1.022-.165m0 0a48.11 48.11 0 013.478-.397m7.5 0v-.916c0-1.18-.91-2.164-2.09-2.201a51.964 51.964 0 00-3.32 0c-1.18.037-2.09 1.022-2.09 2.201v.916m7.5 0a48.667 48.667 0 00-7.5 0"/></svg>
          </button>
        </div>
        <div class="col-span-12 flex justify-end text-[11px] text-slate-500">
          Thành tiền: <strong id="of-line-total-${idx}" class="ml-1.5 text-slate-700 dark:text-slate-200 tabular-nums">${Utils.currency(lineSub)}</strong>
        </div>
      </div>
      `;
    }).join('');
    this.updateOrderFormTotals();
  },

  updateOrderFormTotals() {
    const pct = Number(this.state.orderDiscountPct || 0);
    let grossTotal = 0, totalDisc = 0, totalRev = 0, totalGp = 0;
    for (const it of this.state.orderFormItems) {
      const qty = Number(it.quantity || 1);
      const lineGross = qty * Number(it.unit_sale_price || 0);
      const lineDisc = Math.round((lineGross * pct) / 100);
      const lineRev = lineGross - lineDisc;
      const lineGp = lineRev - qty * Number(it.unit_cost_price || 0);
      grossTotal += lineGross;
      totalDisc += lineDisc;
      totalRev += lineRev;
      totalGp += lineGp;
    }
    const isLoss = totalGp < 0;
    document.getElementById('order-form-totals').innerHTML = `
      <div class="grid grid-cols-1 sm:grid-cols-3 gap-2 tabular-nums">
        <div>
          <div class="text-[11px] text-slate-500">Tạm tính</div>
          <div class="font-bold text-sm">${Utils.currency(grossTotal)}</div>
        </div>
        <div>
          <div class="text-[11px] text-slate-500">Giảm giá (${pct}%)</div>
          <div class="font-bold text-sm text-amber-600 dark:text-amber-400">-${Utils.currency(totalDisc)}</div>
        </div>
        <div class="sm:text-right">
          <div class="text-[11px] text-slate-500">Tổng thanh toán</div>
          <div class="font-extrabold text-base text-blue-600 dark:text-blue-400">${Utils.currency(totalRev)}</div>
        </div>
      </div>
      ${isLoss ? `<div class="mt-2.5 p-2.5 rounded-lg bg-rose-50 dark:bg-rose-950/50 border border-rose-200 dark:border-rose-800 text-rose-700 dark:text-rose-300 font-semibold">Cảnh báo Lỗ gộp: Mức giảm giá ${pct}% làm lợi nhuận gộp âm (${Utils.currency(totalGp)}). Đơn vẫn được phép lưu và sẽ gắn nhãn "Lỗ gộp".</div>` : ''}
    `;
  },

  async submitOrderForm(e) {
    e.preventDefault();
    const city = document.getElementById('of-city').value;
    if (!city) return Utils.toast('Vui lòng chọn thành phố.', 'warning');

    const map = this.state.meta?.city_region_map || {};
    const region = map[city] || 'Nam';
    const pct = Number(this.state.orderDiscountPct || 0);
    const ratingRaw = document.getElementById('of-rating').value;

    const itemsPayload = this.state.orderFormItems.map(it => ({
      sku: it.sku,
      quantity: Number(it.quantity),
      discount_percent: pct,
    }));

    const basePayload = {
      order_date: document.getElementById('of-date').value,
      shipping_city: city,
      shipping_region: region,
      shipping_fee: Number(document.getElementById('of-ship-fee').value || 0),
      channel: document.getElementById('of-channel').value || 'Website',
      campaign_name: document.getElementById('of-campaign').value || 'Không chiến dịch',
      traffic_source: document.getElementById('of-traffic').value || 'Direct',
      voucher_code: document.getElementById('of-voucher').value.trim() || null,
      rating: ratingRaw ? Number(ratingRaw) : null,
      note: document.getElementById('of-note').value.trim() || null,
      items: itemsPayload,
    };

    try {
      if (this.state.editingOrderId) {
        basePayload.customer_code = this.state.orderSelectedCustomerCode;
        await Utils.api(`/api/orders/${this.state.editingOrderId}`, { method: 'PUT', body: basePayload });
        Utils.toast('Đã cập nhật đơn hàng thành công.');
      } else {
        if (this.state.orderSelectedCustomerCode) {
          basePayload.customer_code = this.state.orderSelectedCustomerCode;
        } else {
          const fullName = document.getElementById('of-cust-name').value.trim();
          if (!fullName) return Utils.toast('Vui lòng nhập tên khách hàng.', 'warning');
          basePayload.new_customer = {
            full_name: fullName,
            phone: document.getElementById('of-cust-phone').value.trim() || null,
            address: document.getElementById('of-cust-address').value.trim() || null,
            city,
          };
        }
        const created = await Utils.api('/api/orders', { method: 'POST', body: basePayload });
        Utils.toast(`Đã tạo đơn ${created.order_code} (${created.customer_code}) thành công.`);
      }
      this.closeModal();
      await this.refreshMetaAndHealth();
      if (this.state.currentView === 'orders') await this.loadOrders(1);
      else if (this.state.currentView === 'customers') await this.loadCustomers(1);
      else await this.loadDashboard();
    } catch (err) {
      Utils.toast(err.message, 'error');
    }
  },

  async deleteOrder(id, code) {
    const ok = await Utils.confirm({
      title: `Xóa đơn hàng ${code}?`,
      message: `Bạn có chắc muốn xóa vĩnh viễn đơn hàng ${code} và toàn bộ dòng sản phẩm liên quan? Hành động này không thể hoàn tác.`,
      confirmText: 'Xóa đơn hàng',
    });
    if (!ok) return;
    try {
      await Utils.api(`/api/orders/${id}`, { method: 'DELETE' });
      Utils.toast(`Đã xóa đơn hàng ${code}.`);
      await this.refreshMetaAndHealth();
      await this.loadOrders(this.state.ordersPage);
    } catch (err) {
      Utils.toast(err.message, 'error');
    }
  },

  // SCREEN 3: PRODUCTS & INVENTORY
  switchProductsTab(tab) {
    const activeCls = 'px-3 py-1.5 rounded-lg font-semibold bg-white dark:bg-slate-700 text-blue-600 dark:text-blue-300 shadow-xs';
    const idleCls = 'px-3 py-1.5 rounded-lg font-medium text-slate-600 dark:text-slate-300';
    document.getElementById('prod-tab-list').className = tab === 'list' ? activeCls : idleCls;
    document.getElementById('prod-tab-logs').className = tab === 'logs' ? activeCls : idleCls;
    document.getElementById('products-list-panel').classList.toggle('hidden', tab !== 'list');
    document.getElementById('products-logs-panel').classList.toggle('hidden', tab !== 'logs');
    if (tab === 'logs') this.loadInventoryLogs();
  },

  async loadProducts() {
    try {
      const qs = Utils.qs({
        search: document.getElementById('prod-search')?.value,
        category: document.getElementById('prod-category')?.value,
      });
      const data = await Utils.api(`/api/products${qs}`);
      this.state.allProducts = data.items || [];
      document.getElementById('toggle-auto-deduct').checked = !!data.auto_deduct_stock;

      const tbody = document.getElementById('products-tbody');
      if (!data.items.length) {
        tbody.innerHTML = '<tr><td colspan="12" class="px-4 py-12 text-center text-slate-500">Chưa có sản phẩm nào.</td></tr>';
        return;
      }
      tbody.innerHTML = data.items.map(p => `
        <tr class="hover:bg-slate-50 dark:hover:bg-slate-800/40 ${!p.is_active ? 'opacity-60' : ''}">
          <td class="px-4 py-3 font-mono text-xs font-bold">${Utils.esc(p.sku)}</td>
          <td class="px-4 py-3 font-semibold text-xs">${Utils.esc(p.name)}</td>
          <td class="px-4 py-3 text-xs">${Utils.esc(p.category)}</td>
          <td class="px-4 py-3 text-xs text-slate-500">${Utils.esc(p.unit)}</td>
          <td class="px-4 py-3 text-right tabular-nums text-xs">${Utils.currency(p.cost_price)}</td>
          <td class="px-4 py-3 text-right tabular-nums text-xs font-semibold">${Utils.currency(p.sale_price)}</td>
          <td class="px-4 py-3 text-right tabular-nums text-xs font-bold text-emerald-600 dark:text-emerald-400">${Utils.percent(p.margin_pct)}</td>
          <td class="px-4 py-3 text-right tabular-nums text-xs">${Utils.number(p.total_sold)}</td>
          <td class="px-4 py-3 text-right tabular-nums text-xs font-semibold text-blue-600 dark:text-blue-400">${Utils.currency(p.total_revenue)}</td>
          <td class="px-4 py-3 text-right tabular-nums text-xs font-bold ${p.stock_qty <= data.low_stock_threshold ? 'text-rose-600 dark:text-rose-400' : ''}">${Utils.number(p.stock_qty)}</td>
          <td class="px-4 py-3 text-xs">
            ${p.is_active
              ? '<span class="px-2 py-0.5 rounded-full text-[11px] font-semibold bg-emerald-100 text-emerald-700 dark:bg-emerald-900/40 dark:text-emerald-300">Đang bán</span>'
              : '<span class="px-2 py-0.5 rounded-full text-[11px] font-semibold bg-slate-200 text-slate-600 dark:bg-slate-700 dark:text-slate-300">Ngừng KD</span>'}
          </td>
          <td class="px-4 py-3 text-right whitespace-nowrap space-x-1">
            <button type="button" onclick="App.openStockModal('${Utils.esc(p.sku)}')" class="px-2 py-1 rounded-lg text-xs font-semibold text-emerald-700 dark:text-emerald-400 hover:bg-emerald-50 dark:hover:bg-emerald-950/40">Nhập/Chỉnh kho</button>
            <button type="button" onclick="App.openProductModal('${Utils.esc(p.sku)}')" class="px-2 py-1 rounded-lg text-xs font-medium text-blue-600 dark:text-blue-400 hover:bg-blue-50 dark:hover:bg-blue-950/40">Sửa</button>
            <button type="button" onclick="App.deleteProduct('${Utils.esc(p.sku)}')" class="px-2 py-1 rounded-lg text-xs font-medium text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950/40">Xóa</button>
          </td>
        </tr>
      `).join('');
    } catch (err) {
      Utils.toast(err.message, 'error');
    }
  },

  async loadInventoryLogs() {
    try {
      const data = await Utils.api('/api/products/inventory/logs?limit=100');
      const tbody = document.getElementById('inventory-logs-tbody');
      if (!data.items.length) {
        tbody.innerHTML = '<tr><td colspan="8" class="px-4 py-10 text-center text-slate-500">Chưa có lịch sử nhập/xuất tồn kho.</td></tr>';
        return;
      }
      tbody.innerHTML = data.items.map(l => `
        <tr class="hover:bg-slate-50 dark:hover:bg-slate-800/40 text-xs">
          <td class="px-4 py-2.5 tabular-nums text-slate-500">${Utils.dateTimeVN(l.created_at)}</td>
          <td class="px-4 py-2.5 font-mono font-bold">${Utils.esc(l.sku)}</td>
          <td class="px-4 py-2.5">${Utils.esc(l.product_name || '')}</td>
          <td class="px-4 py-2.5 font-mono">${Utils.esc(l.change_type)}</td>
          <td class="px-4 py-2.5 text-right tabular-nums font-bold ${l.qty_change >= 0 ? 'text-emerald-600' : 'text-rose-600'}">${l.qty_change >= 0 ? '+' : ''}${Utils.number(l.qty_change)}</td>
          <td class="px-4 py-2.5 text-right tabular-nums font-semibold">${Utils.number(l.stock_after)}</td>
          <td class="px-4 py-2.5 font-mono text-slate-500">${Utils.esc(l.ref_order_code || '—')}</td>
          <td class="px-4 py-2.5 text-slate-600 dark:text-slate-300">${Utils.esc(l.note || '—')}</td>
        </tr>
      `).join('');
    } catch (err) {
      Utils.toast(err.message, 'error');
    }
  },

  async toggleAutoDeduct(enabled) {
    try {
      await Utils.api('/api/system/settings', { method: 'PUT', body: { auto_deduct_stock: enabled } });
      Utils.toast(enabled ? 'Đã bật tự động trừ tồn kho khi tạo đơn.' : 'Đã tắt tự động trừ tồn kho.');
    } catch (err) {
      Utils.toast(err.message, 'error');
    }
  },

  async openProductModal(sku = null) {
    let prod = null;
    if (sku) prod = await Utils.api(`/api/products/${encodeURIComponent(sku)}`);
    const m = this.state.meta;
    this.openModal(`
      <form onsubmit="App.submitProductForm(event, '${sku ? Utils.esc(sku) : ''}')" class="p-6 space-y-4">
        <div class="flex items-center justify-between border-b border-slate-200 dark:border-slate-800 pb-3">
          <h3 class="text-base font-bold">${prod ? `Chỉnh sửa SKU ${Utils.esc(prod.sku)}` : 'Thêm sản phẩm (SKU) mới'}</h3>
          <button type="button" onclick="App.closeModal()" class="p-1.5 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800">
            <svg class="w-5 h-5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M6 18L18 6M6 6l12 12"/></svg>
          </button>
        </div>
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
          <div>
            <label class="block font-semibold mb-1">Mã SKU *</label>
            <input id="pf-sku" required value="${Utils.esc(prod?.sku || '')}" ${prod ? 'readonly' : ''} placeholder="VD: SP021" class="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 font-mono" />
          </div>
          <div>
            <label class="block font-semibold mb-1">Ngành hàng *</label>
            <select id="pf-category" required class="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800">
              ${m.categories.map(c => `<option value="${Utils.esc(c)}" ${prod?.category === c ? 'selected' : ''}>${Utils.esc(c)}</option>`).join('')}
            </select>
          </div>
          <div class="sm:col-span-2">
            <label class="block font-semibold mb-1">Tên sản phẩm *</label>
            <input id="pf-name" required value="${Utils.esc(prod?.name || '')}" class="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800" />
          </div>
          <div>
            <label class="block font-semibold mb-1">Đơn vị tính *</label>
            <select id="pf-unit" required class="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800">
              ${m.units.map(u => `<option value="${Utils.esc(u)}" ${prod?.unit === u ? 'selected' : ''}>${Utils.esc(u)}</option>`).join('')}
            </select>
          </div>
          <div>
            <label class="block font-semibold mb-1">Trạng thái</label>
            <select id="pf-active" class="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800">
              <option value="1" ${(prod?.is_active ?? 1) === 1 ? 'selected' : ''}>Đang kinh doanh</option>
              <option value="0" ${prod?.is_active === 0 ? 'selected' : ''}>Ngừng kinh doanh</option>
            </select>
          </div>
          <div>
            <label class="block font-semibold mb-1">Giá vốn (₫) *</label>
            <input id="pf-cost" type="number" min="0" required value="${prod?.cost_price ?? 0}" class="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-right tabular-nums" />
          </div>
          <div>
            <label class="block font-semibold mb-1">Giá bán niêm yết (₫) *</label>
            <input id="pf-sale" type="number" min="0" required value="${prod?.sale_price ?? 0}" class="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-right tabular-nums" />
          </div>
          ${!prod ? `
            <div>
              <label class="block font-semibold mb-1">Tồn kho ban đầu</label>
              <input id="pf-stock" type="number" min="0" value="0" class="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-right tabular-nums" />
            </div>
          ` : '<div class="sm:col-span-2 text-[11px] text-slate-500">Lưu ý: Thay đổi giá niêm yết không làm thay đổi giá lịch sử của các đơn hàng đã tạo.</div>'}
        </div>
        <div class="flex justify-end gap-2 pt-2 border-t border-slate-200 dark:border-slate-800">
          <button type="button" onclick="App.closeModal()" class="px-4 py-2 rounded-xl border border-slate-200 dark:border-slate-700 text-xs font-semibold">Hủy</button>
          <button type="submit" class="px-5 py-2 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold">Lưu sản phẩm</button>
        </div>
      </form>
    `, 'max-w-xl');
  },

  async submitProductForm(e, editingSku) {
    e.preventDefault();
    const payload = {
      sku: document.getElementById('pf-sku').value.trim(),
      name: document.getElementById('pf-name').value.trim(),
      category: document.getElementById('pf-category').value,
      unit: document.getElementById('pf-unit').value,
      cost_price: Number(document.getElementById('pf-cost').value),
      sale_price: Number(document.getElementById('pf-sale').value),
      is_active: Number(document.getElementById('pf-active').value),
    };
    if (!editingSku) payload.stock_qty = Number(document.getElementById('pf-stock')?.value || 0);
    try {
      if (editingSku) {
        await Utils.api(`/api/products/${encodeURIComponent(editingSku)}`, { method: 'PUT', body: payload });
        Utils.toast(`Đã cập nhật sản phẩm ${editingSku}.`);
      } else {
        await Utils.api('/api/products', { method: 'POST', body: payload });
        Utils.toast(`Đã thêm sản phẩm ${payload.sku}.`);
      }
      this.closeModal();
      await this.loadProducts();
      await this.refreshMetaAndHealth();
    } catch (err) {
      Utils.toast(err.message, 'error');
    }
  },

  async openStockModal(sku) {
    const p = await Utils.api(`/api/products/${encodeURIComponent(sku)}`);
    this.openModal(`
      <form onsubmit="App.submitStockForm(event, '${Utils.esc(sku)}')" class="p-6 space-y-4">
        <div class="flex items-center justify-between border-b border-slate-200 dark:border-slate-800 pb-3">
          <h3 class="text-base font-bold">Nhập / Điều chỉnh tồn kho — ${Utils.esc(p.sku)}</h3>
          <button type="button" onclick="App.closeModal()" class="p-1.5 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800">
            <svg class="w-5 h-5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M6 18L18 6M6 6l12 12"/></svg>
          </button>
        </div>
        <div class="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/70 text-xs flex justify-between">
          <span>${Utils.esc(p.name)}</span>
          <strong>Tồn hiện tại: ${Utils.number(p.stock_qty)} ${Utils.esc(p.unit)}</strong>
        </div>
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
          <div>
            <label class="block font-semibold mb-1">Loại nghiệp vụ</label>
            <select id="sf-type" class="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800">
              <option value="NHAP_KHO">Nhập kho (+)</option>
              <option value="DIEU_CHINH">Điều chỉnh (+/-)</option>
              <option value="HOAN_TRA">Hoàn trả (+)</option>
              <option value="BAN_HANG">Xuất bán thủ công (-)</option>
            </select>
          </div>
          <div>
            <label class="block font-semibold mb-1">Số lượng thay đổi *</label>
            <input id="sf-qty" type="number" required value="50" class="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-right tabular-nums" />
          </div>
          <div class="sm:col-span-2">
            <label class="block font-semibold mb-1">Ghi chú phiếu kho</label>
            <input id="sf-note" type="text" placeholder="VD: Nhập lô hàng tháng 3 từ NCC" class="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800" />
          </div>
        </div>
        <div class="flex justify-end gap-2 pt-2 border-t border-slate-200 dark:border-slate-800">
          <button type="button" onclick="App.closeModal()" class="px-4 py-2 rounded-xl border border-slate-200 dark:border-slate-700 text-xs font-semibold">Hủy</button>
          <button type="submit" class="px-5 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold">Ghi phiếu kho</button>
        </div>
      </form>
    `, 'max-w-lg');
  },

  async submitStockForm(e, sku) {
    e.preventDefault();
    try {
      await Utils.api(`/api/products/${encodeURIComponent(sku)}/adjust-stock`, {
        method: 'POST',
        body: {
          change_type: document.getElementById('sf-type').value,
          qty_change: Number(document.getElementById('sf-qty').value),
          note: document.getElementById('sf-note').value.trim() || null,
        },
      });
      Utils.toast(`Đã cập nhật tồn kho cho ${sku}.`);
      this.closeModal();
      if (this.state.currentView === 'products') await this.loadProducts();
      else await this.loadDashboard();
    } catch (err) {
      Utils.toast(err.message, 'error');
    }
  },

  async deleteProduct(sku) {
    const ok = await Utils.confirm({
      title: `Xóa sản phẩm ${sku}?`,
      message: `Hệ thống chỉ cho phép xóa SKU chưa từng phát sinh đơn hàng. Tiếp tục xóa ${sku}?`,
      confirmText: 'Xóa SKU',
    });
    if (!ok) return;
    try {
      await Utils.api(`/api/products/${encodeURIComponent(sku)}`, { method: 'DELETE' });
      Utils.toast(`Đã xóa sản phẩm ${sku}.`);
      await this.loadProducts();
      await this.refreshMetaAndHealth();
    } catch (err) {
      Utils.toast(err.message, 'error');
    }
  },

  // SCREEN 4: CUSTOMERS CRM
  debouncedLoadCustomers() {
    clearTimeout(this.timers.customers);
    this.timers.customers = setTimeout(() => this.loadCustomers(1), 250);
  },

  sortCustomers(col) {
    if (this.state.customersSortBy === col) {
      this.state.customersSortDir = this.state.customersSortDir === 'asc' ? 'desc' : 'asc';
    } else {
      this.state.customersSortBy = col;
      this.state.customersSortDir = 'desc';
    }
    this.loadCustomers(1);
  },

  async loadCustomers(page = 1) {
    this.state.customersPage = page;
    try {
      const qs = Utils.qs({
        search: document.getElementById('cust-search')?.value,
        segment: document.getElementById('cust-segment')?.value,
        region: document.getElementById('cust-region')?.value,
        sort_by: this.state.customersSortBy,
        sort_dir: this.state.customersSortDir,
        page,
        page_size: 25,
      });
      const data = await Utils.api(`/api/customers${qs}`);
      const k = data.kpi;

      document.getElementById('cust-kpi-grid').innerHTML = [
        { label: 'Tổng Khách hàng', value: Utils.number(k.total_customers), sub: `${Utils.percent(k.customers_with_orders_pct)} có lịch sử mua`, color: 'text-slate-900 dark:text-white' },
        { label: 'Khách VIP', value: Utils.number(k.vip_count), sub: `Chiếm ${Utils.percent(k.vip_pct)} tổng KH`, color: 'text-amber-600 dark:text-amber-400' },
        { label: 'Khách Quay lại', value: Utils.number(k.returning_count), sub: `Chiếm ${Utils.percent(k.returning_pct)} tổng KH`, color: 'text-blue-600 dark:text-blue-400' },
        { label: 'Tổng Doanh thu', value: Utils.currency(k.total_revenue), sub: `${Utils.number(k.total_orders)} đơn hàng`, color: 'text-emerald-600 dark:text-emerald-400' },
        { label: 'Doanh thu TB / Khách', value: Utils.currency(k.avg_revenue_per_customer), sub: 'Bình quân mỗi khách hàng', color: 'text-indigo-600 dark:text-indigo-400' },
      ].map(c => `
        <div class="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-4 shadow-xs">
          <div class="text-xs font-semibold text-slate-500 dark:text-slate-400">${c.label}</div>
          <div class="mt-1.5 text-xl font-extrabold tabular-nums ${c.color}">${c.value}</div>
          <div class="mt-1 text-[11px] text-slate-500 tabular-nums">${c.sub}</div>
        </div>
      `).join('');

      document.getElementById('cust-segment-table').innerHTML = `
        <table class="w-full text-xs">
          <thead class="text-slate-500 border-b border-slate-100 dark:border-slate-800">
            <tr>
              <th class="py-1.5 text-left">Phân khúc</th>
              <th class="py-1.5 text-right">Số KH</th>
              <th class="py-1.5 text-right">Tổng doanh thu</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-100 dark:divide-slate-800">
            ${(k.segments || []).map(s => `
              <tr>
                <td class="py-2">${Utils.segmentBadge(s.segment)}</td>
                <td class="py-2 text-right tabular-nums font-semibold">${Utils.number(s.customer_count)}</td>
                <td class="py-2 text-right tabular-nums font-bold">${Utils.currency(s.total_revenue)}</td>
              </tr>
            `).join('')}
          </tbody>
        </table>
      `;

      const tbody = document.getElementById('customers-tbody');
      if (!data.items.length) {
        tbody.innerHTML = '<tr><td colspan="13" class="px-4 py-12 text-center text-slate-500">Không tìm thấy khách hàng.</td></tr>';
      } else {
        tbody.innerHTML = data.items.map(c => `
          <tr class="hover:bg-slate-50 dark:hover:bg-slate-800/40">
            <td class="px-4 py-3 font-mono text-xs font-bold text-blue-600 dark:text-blue-400">
              <button type="button" onclick="App.openCustomer360('${Utils.esc(c.customer_code)}')" class="hover:underline">${Utils.esc(c.customer_code)}</button>
            </td>
            <td class="px-4 py-3">
              <div class="text-xs font-semibold">${Utils.esc(c.full_name)}</div>
              <div class="text-[11px] text-slate-500">${Utils.esc(c.gender || '—')}</div>
            </td>
            <td class="px-4 py-3 text-xs">
              <div class="tabular-nums">${Utils.esc(c.phone || '—')}</div>
              <div class="text-[11px] text-slate-500 truncate max-w-[170px]">${Utils.esc(c.email || '—')}</div>
            </td>
            <td class="px-4 py-3">${Utils.segmentBadge(c.segment)}</td>
            <td class="px-4 py-3 text-xs">
              <div>${Utils.esc(c.city || '—')}</div>
              <div class="text-[11px] text-slate-500">${c.region ? `Miền ${Utils.esc(c.region)}` : ''}</div>
            </td>
            <td class="px-4 py-3 text-right tabular-nums text-xs font-semibold">${Utils.number(c.order_count)}</td>
            <td class="px-4 py-3 text-right tabular-nums text-xs">${Utils.number(c.total_quantity)}</td>
            <td class="px-4 py-3 text-right tabular-nums text-xs font-bold">${Utils.currency(c.total_revenue)}</td>
            <td class="px-4 py-3 text-right tabular-nums text-xs font-semibold text-emerald-600 dark:text-emerald-400">${Utils.currency(c.total_gross_profit)}</td>
            <td class="px-4 py-3 text-right tabular-nums text-xs">${Utils.currency(c.avg_order_value)}</td>
            <td class="px-4 py-3 text-xs tabular-nums">${Utils.dateVN(c.last_order_date)}</td>
            <td class="px-4 py-3 text-right">${Utils.starsHtml(c.avg_rating)}</td>
            <td class="px-4 py-3 text-right whitespace-nowrap space-x-1">
              <button type="button" onclick="App.openCustomer360('${Utils.esc(c.customer_code)}')" class="px-2 py-1 rounded-lg text-xs font-semibold text-indigo-600 dark:text-indigo-400 hover:bg-indigo-50 dark:hover:bg-indigo-950/40">360°</button>
              <button type="button" onclick="App.openCustomerModal('${Utils.esc(c.customer_code)}')" class="px-2 py-1 rounded-lg text-xs font-medium text-blue-600 dark:text-blue-400 hover:bg-blue-50 dark:hover:bg-blue-950/40">Sửa</button>
              <button type="button" onclick="App.deleteCustomer('${Utils.esc(c.customer_code)}')" class="px-2 py-1 rounded-lg text-xs font-medium text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950/40">Xóa</button>
            </td>
          </tr>
        `).join('');
      }
      this.renderPagination('customers-pagination', data.page, data.total_pages, data.total, data.page_size, (p) => this.loadCustomers(p));
    } catch (err) {
      Utils.toast(err.message, 'error');
    }
  },

  async openCustomer360(code) {
    try {
      const data = await Utils.api(`/api/customers/${encodeURIComponent(code)}/profile360`);
      const c = data.customer;
      const panel = document.getElementById('drawer-panel');
      panel.innerHTML = `
        <div class="p-6 space-y-5">
          <div class="flex items-start justify-between gap-3 border-b border-slate-200 dark:border-slate-800 pb-4">
            <div>
              <div class="flex items-center gap-2">
                <span class="font-mono text-xs font-bold px-2 py-0.5 rounded bg-blue-100 text-blue-700 dark:bg-blue-900/40 dark:text-blue-300">${Utils.esc(c.customer_code)}</span>
                ${Utils.segmentBadge(c.segment)}
              </div>
              <h3 class="text-xl font-extrabold mt-1">${Utils.esc(c.full_name)}</h3>
              <p class="text-xs text-slate-500 mt-0.5">${Utils.esc(c.phone || 'Chưa có SĐT')} · ${Utils.esc(c.email || 'Chưa có Email')}</p>
            </div>
            <button type="button" onclick="App.closeDrawer()" class="p-2 rounded-xl hover:bg-slate-100 dark:hover:bg-slate-800">
              <svg class="w-5 h-5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M6 18L18 6M6 6l12 12"/></svg>
            </button>
          </div>

          <div class="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-800/60 text-xs space-y-1">
            <div><strong>Địa chỉ hồ sơ:</strong> ${Utils.esc(c.address || '—')}</div>
            <div><strong>Thành phố / Khu vực:</strong> ${Utils.esc(c.city || '—')} (${c.region ? `Miền ${Utils.esc(c.region)}` : '—'}) · <strong>Giới tính:</strong> ${Utils.esc(c.gender || '—')}</div>
          </div>

          <div class="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
            <div class="p-3 rounded-xl border border-slate-200 dark:border-slate-800">
              <div class="text-slate-500">Tổng đơn</div>
              <div class="text-lg font-extrabold tabular-nums mt-0.5">${Utils.number(c.order_count)}</div>
            </div>
            <div class="p-3 rounded-xl border border-slate-200 dark:border-slate-800">
              <div class="text-slate-500">Tổng chi tiêu</div>
              <div class="text-base font-extrabold tabular-nums text-blue-600 dark:text-blue-400 mt-0.5">${Utils.currency(c.total_revenue)}</div>
            </div>
            <div class="p-3 rounded-xl border border-slate-200 dark:border-slate-800">
              <div class="text-slate-500">Lợi nhuận gộp</div>
              <div class="text-base font-extrabold tabular-nums text-emerald-600 dark:text-emerald-400 mt-0.5">${Utils.currency(c.total_gross_profit)}</div>
            </div>
            <div class="p-3 rounded-xl border border-slate-200 dark:border-slate-800">
              <div class="text-slate-500">Đánh giá TB</div>
              <div class="mt-1">${Utils.starsHtml(c.avg_rating)}</div>
            </div>
          </div>

          <div class="space-y-2.5">
            <h4 class="text-xs font-bold uppercase tracking-wider text-slate-500">Lịch sử đơn hàng (${data.orders.length})</h4>
            ${!data.orders.length
              ? '<div class="text-xs text-slate-500 py-6 text-center">Khách hàng chưa phát sinh đơn hàng.</div>'
              : data.orders.map(o => `
                <div class="p-3.5 rounded-xl border border-slate-200 dark:border-slate-800 space-y-2 text-xs hover:border-blue-400 transition">
                  <div class="flex flex-wrap items-center justify-between gap-2">
                    <div class="flex items-center gap-2">
                      <button type="button" onclick="App.closeDrawer(); App.openOrderDetail(${o.id})" class="font-mono font-bold text-blue-600 dark:text-blue-400 hover:underline">${Utils.esc(o.order_code)}</button>
                      ${Utils.channelBadge(o.channel)}
                      ${o.is_loss ? '<span class="px-1.5 py-0.5 rounded bg-rose-100 text-rose-700 font-bold text-[10px]">Lỗ gộp</span>' : ''}
                    </div>
                    <span class="text-slate-500 tabular-nums">${Utils.dateVN(o.order_date)} · Giao đến ${Utils.esc(o.shipping_city)}</span>
                  </div>
                  <div class="space-y-1 text-slate-600 dark:text-slate-300">
                    ${(o.items || []).map(it => `
                      <div class="flex justify-between gap-2">
                        <span>${Utils.esc(it.sku)} · ${Utils.esc(it.product_name_snapshot)} × <strong>${it.quantity}</strong></span>
                        <span class="tabular-nums font-semibold">${Utils.currency(it.revenue)}</span>
                      </div>
                    `).join('')}
                  </div>
                  <div class="flex items-center justify-between pt-1.5 border-t border-slate-100 dark:border-slate-800">
                    <span class="text-[11px] text-slate-500">${Utils.esc(o.campaign_name)} · ${Utils.esc(o.traffic_source)}</span>
                    <div class="flex items-center gap-3 tabular-nums">
                      ${Utils.starsHtml(o.rating)}
                      <span class="font-bold ${o.is_loss ? 'text-rose-600' : 'text-emerald-600'}">LN: ${Utils.currency(o.total_gross_profit)}</span>
                    </div>
                  </div>
                </div>
              `).join('')}
          </div>
        </div>
      `;
      document.getElementById('drawer-root').classList.remove('hidden');
    } catch (err) {
      Utils.toast(err.message, 'error');
    }
  },

  async openCustomerModal(code = null) {
    let cust = null, nextCode = '';
    if (code) cust = await Utils.api(`/api/customers/${encodeURIComponent(code)}`);
    else nextCode = (await Utils.api('/api/customers/next-code')).customer_code;
    const m = this.state.meta;
    const cityList = Object.keys(m.city_region_map || {});

    this.openModal(`
      <form onsubmit="App.submitCustomerForm(event, '${code ? Utils.esc(code) : ''}')" class="p-6 space-y-4">
        <div class="flex items-center justify-between border-b border-slate-200 dark:border-slate-800 pb-3">
          <h3 class="text-base font-bold">${cust ? `Chỉnh sửa khách hàng ${Utils.esc(cust.customer_code)}` : 'Thêm khách hàng mới'}</h3>
          <button type="button" onclick="App.closeModal()" class="p-1.5 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800">
            <svg class="w-5 h-5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M6 18L18 6M6 6l12 12"/></svg>
          </button>
        </div>
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
          <div>
            <label class="block font-semibold mb-1">Mã khách hàng</label>
            <input id="cf-code" value="${Utils.esc(cust?.customer_code || nextCode)}" ${cust ? 'readonly' : ''} class="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 font-mono" />
          </div>
          <div>
            <label class="block font-semibold mb-1">Họ và tên *</label>
            <input id="cf-name" required value="${Utils.esc(cust?.full_name || '')}" class="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800" />
          </div>
          <div>
            <label class="block font-semibold mb-1">Số điện thoại</label>
            <input id="cf-phone" type="tel" value="${Utils.esc(cust?.phone || '')}" class="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800" />
          </div>
          <div>
            <label class="block font-semibold mb-1">Email</label>
            <input id="cf-email" type="email" value="${Utils.esc(cust?.email || '')}" class="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800" />
          </div>
          <div>
            <label class="block font-semibold mb-1">Giới tính</label>
            <select id="cf-gender" class="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800">
              <option value="">-- Chọn --</option>
              ${m.genders.map(g => `<option value="${g}" ${cust?.gender === g ? 'selected' : ''}>${g}</option>`).join('')}
            </select>
          </div>
          <div>
            <label class="block font-semibold mb-1">Phân khúc</label>
            <select id="cf-segment" class="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800">
              ${m.segments.map(s => `<option value="${s}" ${(cust?.segment || 'Mới') === s ? 'selected' : ''}>${s}</option>`).join('')}
            </select>
          </div>
          <div>
            <label class="block font-semibold mb-1">Thành phố</label>
            <input id="cf-city" list="cf-city-list" value="${Utils.esc(cust?.city || '')}" oninput="App.onCustCityChange()" class="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800" />
            <datalist id="cf-city-list">${cityList.map(c => `<option value="${Utils.esc(c)}"></option>`).join('')}</datalist>
          </div>
          <div>
            <label class="block font-semibold mb-1">Khu vực</label>
            <select id="cf-region" class="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800">
              <option value="">-- Chọn --</option>
              ${m.regions.map(r => `<option value="${r}" ${cust?.region === r ? 'selected' : ''}>Miền ${r}</option>`).join('')}
            </select>
          </div>
          <div class="sm:col-span-2">
            <label class="block font-semibold mb-1">Địa chỉ chi tiết</label>
            <input id="cf-address" value="${Utils.esc(cust?.address || '')}" class="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800" />
          </div>
        </div>
        <div class="flex justify-end gap-2 pt-2 border-t border-slate-200 dark:border-slate-800">
          <button type="button" onclick="App.closeModal()" class="px-4 py-2 rounded-xl border border-slate-200 dark:border-slate-700 text-xs font-semibold">Hủy</button>
          <button type="submit" class="px-5 py-2 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold">Lưu khách hàng</button>
        </div>
      </form>
    `, 'max-w-xl');
  },

  onCustCityChange() {
    const city = document.getElementById('cf-city').value.trim();
    const map = this.state.meta?.city_region_map || {};
    if (map[city]) document.getElementById('cf-region').value = map[city];
  },

  async submitCustomerForm(e, editingCode) {
    e.preventDefault();
    const payload = {
      customer_code: document.getElementById('cf-code').value.trim() || null,
      full_name: document.getElementById('cf-name').value.trim(),
      phone: document.getElementById('cf-phone').value.trim() || null,
      email: document.getElementById('cf-email').value.trim() || null,
      gender: document.getElementById('cf-gender').value || null,
      segment: document.getElementById('cf-segment').value,
      city: document.getElementById('cf-city').value.trim() || null,
      region: document.getElementById('cf-region').value || null,
      address: document.getElementById('cf-address').value.trim() || null,
    };
    try {
      if (editingCode) {
        await Utils.api(`/api/customers/${encodeURIComponent(editingCode)}`, { method: 'PUT', body: payload });
        Utils.toast(`Đã cập nhật khách hàng ${editingCode}.`);
      } else {
        await Utils.api('/api/customers', { method: 'POST', body: payload });
        Utils.toast('Đã thêm khách hàng mới.');
      }
      this.closeModal();
      await this.loadCustomers(this.state.customersPage);
      await this.refreshMetaAndHealth();
    } catch (err) {
      Utils.toast(err.message, 'error');
    }
  },

  async deleteCustomer(code) {
    const ok = await Utils.confirm({
      title: `Xóa khách hàng ${code}?`,
      message: `Hệ thống chặn xóa cứng khách hàng đã có đơn hàng lịch sử. Tiếp tục xóa ${code}?`,
      confirmText: 'Xóa khách hàng',
    });
    if (!ok) return;
    try {
      await Utils.api(`/api/customers/${encodeURIComponent(code)}`, { method: 'DELETE' });
      Utils.toast(`Đã xóa khách hàng ${code}.`);
      await this.loadCustomers(this.state.customersPage);
      await this.refreshMetaAndHealth();
    } catch (err) {
      Utils.toast(err.message, 'error');
    }
  },

  // SCREEN 5: CAMPAIGNS & TRAFFIC
  async loadCampaigns() {
    try {
      const qs = Utils.qs({
        month: document.getElementById('camp-month')?.value,
        channel: document.getElementById('camp-channel')?.value,
      });
      const data = await Utils.api(`/api/campaigns/analytics${qs}`);
      this.state.allCampaigns = data.campaigns_catalog || [];

      document.getElementById('campaign-perf-tbody').innerHTML = !data.by_campaign.length
        ? '<tr><td colspan="10" class="px-4 py-10 text-center text-slate-500">Chưa có dữ liệu đơn hàng.</td></tr>'
        : data.by_campaign.map(c => `
          <tr class="hover:bg-slate-50 dark:hover:bg-slate-800/40 text-xs">
            <td class="px-4 py-3 font-semibold">${Utils.esc(c.campaign_name)}</td>
            <td class="px-4 py-3 font-mono text-indigo-600 dark:text-indigo-400 font-semibold">${Utils.esc(c.voucher_code || '—')}</td>
            <td class="px-4 py-3 text-right tabular-nums">${Utils.number(c.order_count)}</td>
            <td class="px-4 py-3 text-right tabular-nums">${Utils.number(c.total_quantity)}</td>
            <td class="px-4 py-3 text-right tabular-nums">${Utils.currency(c.gross_sales)}</td>
            <td class="px-4 py-3 text-right tabular-nums text-amber-600 dark:text-amber-400">${Utils.currency(c.total_discount)}</td>
            <td class="px-4 py-3 text-right tabular-nums font-semibold">${Utils.percent(c.discount_rate_pct)}</td>
            <td class="px-4 py-3 text-right tabular-nums font-bold text-blue-600 dark:text-blue-400">${Utils.currency(c.net_revenue)}</td>
            <td class="px-4 py-3 text-right tabular-nums font-bold text-emerald-600 dark:text-emerald-400">${Utils.currency(c.gross_profit)}</td>
            <td class="px-4 py-3 text-right tabular-nums">${Utils.percent(c.profit_margin_pct)}</td>
          </tr>
        `).join('');

      document.getElementById('traffic-perf-tbody').innerHTML = !data.by_traffic_source.length
        ? '<tr><td colspan="5" class="px-4 py-10 text-center text-slate-500">Chưa có dữ liệu.</td></tr>'
        : data.by_traffic_source.map(t => `
          <tr class="hover:bg-slate-50 dark:hover:bg-slate-800/40 text-xs">
            <td class="px-4 py-3 font-semibold">${Utils.esc(t.traffic_source)}</td>
            <td class="px-4 py-3 text-right tabular-nums">${Utils.number(t.order_count)}</td>
            <td class="px-4 py-3 text-right tabular-nums text-amber-600">${Utils.currency(t.total_discount)}</td>
            <td class="px-4 py-3 text-right tabular-nums font-bold">${Utils.currency(t.net_revenue)}</td>
            <td class="px-4 py-3 text-right tabular-nums font-bold text-emerald-600 dark:text-emerald-400">${Utils.currency(t.gross_profit)}</td>
          </tr>
        `).join('');

      document.getElementById('campaign-catalog-tbody').innerHTML = data.campaigns_catalog.map(c => `
        <tr class="hover:bg-slate-50 dark:hover:bg-slate-800/40 text-xs">
          <td class="px-4 py-3">
            <div class="font-semibold">${Utils.esc(c.campaign_name)}</div>
            <div class="text-[11px] text-slate-500">${Utils.esc(c.description || '')}</div>
          </td>
          <td class="px-4 py-3 font-mono font-semibold text-indigo-600 dark:text-indigo-400">${Utils.esc(c.voucher_code || 'NULL')}</td>
          <td class="px-4 py-3">
            <button type="button" onclick="App.toggleCampaignActive(${c.id}, ${c.is_active ? 0 : 1})" class="px-2 py-0.5 rounded-full text-[11px] font-semibold ${c.is_active ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-900/40 dark:text-emerald-300' : 'bg-slate-200 text-slate-600'}">
              ${c.is_active ? 'Đang bật' : 'Đang tắt'}
            </button>
          </td>
          <td class="px-4 py-3 text-right whitespace-nowrap space-x-1">
            <button type="button" onclick="App.openCampaignModal(${c.id})" class="px-2 py-1 rounded-lg text-blue-600 hover:bg-blue-50 dark:hover:bg-blue-950/40">Sửa</button>
            ${c.campaign_name !== 'Không chiến dịch'
              ? `<button type="button" onclick="App.deleteCampaign(${c.id}, '${Utils.esc(c.campaign_name)}')" class="px-2 py-1 rounded-lg text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950/40">Xóa</button>`
              : ''}
          </td>
        </tr>
      `).join('');
    } catch (err) {
      Utils.toast(err.message, 'error');
    }
  },

  openCampaignModal(id = null) {
    const camp = id ? this.state.allCampaigns.find(c => c.id === id) : null;
    this.openModal(`
      <form onsubmit="App.submitCampaignForm(event, ${id || 'null'})" class="p-6 space-y-4">
        <div class="flex items-center justify-between border-b border-slate-200 dark:border-slate-800 pb-3">
          <h3 class="text-base font-bold">${camp ? 'Chỉnh sửa chiến dịch' : 'Thêm chiến dịch & Mã Voucher'}</h3>
          <button type="button" onclick="App.closeModal()" class="p-1.5 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800">
            <svg class="w-5 h-5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M6 18L18 6M6 6l12 12"/></svg>
          </button>
        </div>
        <div class="space-y-3 text-xs">
          <div>
            <label class="block font-semibold mb-1">Tên chiến dịch *</label>
            <input id="cmp-name" required value="${Utils.esc(camp?.campaign_name || '')}" class="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800" />
          </div>
          <div>
            <label class="block font-semibold mb-1">Mã Voucher (để trống nếu không có)</label>
            <input id="cmp-voucher" value="${Utils.esc(camp?.voucher_code || '')}" placeholder="VD: SUMMER2026" class="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 font-mono" />
          </div>
          <div>
            <label class="block font-semibold mb-1">Mô tả</label>
            <input id="cmp-desc" value="${Utils.esc(camp?.description || '')}" class="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800" />
          </div>
        </div>
        <div class="flex justify-end gap-2 pt-2 border-t border-slate-200 dark:border-slate-800">
          <button type="button" onclick="App.closeModal()" class="px-4 py-2 rounded-xl border border-slate-200 dark:border-slate-700 text-xs font-semibold">Hủy</button>
          <button type="submit" class="px-5 py-2 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold">Lưu chiến dịch</button>
        </div>
      </form>
    `, 'max-w-lg');
  },

  async submitCampaignForm(e, id) {
    e.preventDefault();
    const payload = {
      campaign_name: document.getElementById('cmp-name').value.trim(),
      voucher_code: document.getElementById('cmp-voucher').value.trim() || null,
      description: document.getElementById('cmp-desc').value.trim() || null,
    };
    try {
      if (id) {
        await Utils.api(`/api/campaigns/${id}`, { method: 'PUT', body: payload });
        Utils.toast('Đã cập nhật chiến dịch.');
      } else {
        await Utils.api('/api/campaigns', { method: 'POST', body: payload });
        Utils.toast('Đã thêm chiến dịch mới.');
      }
      this.closeModal();
      await this.loadCampaigns();
    } catch (err) {
      Utils.toast(err.message, 'error');
    }
  },

  async toggleCampaignActive(id, newVal) {
    try {
      await Utils.api(`/api/campaigns/${id}`, { method: 'PUT', body: { is_active: newVal } });
      await this.loadCampaigns();
    } catch (err) {
      Utils.toast(err.message, 'error');
    }
  },

  async deleteCampaign(id, name) {
    const ok = await Utils.confirm({
      title: `Xóa chiến dịch "${name}"?`,
      message: 'Chỉ có thể xóa chiến dịch chưa gắn với đơn hàng nào.',
      confirmText: 'Xóa chiến dịch',
    });
    if (!ok) return;
    try {
      await Utils.api(`/api/campaigns/${id}`, { method: 'DELETE' });
      Utils.toast(`Đã xóa chiến dịch "${name}".`);
      await this.loadCampaigns();
    } catch (err) {
      Utils.toast(err.message, 'error');
    }
  },

  // SCREEN 6: DATA & SQLITE SYSTEM
  setupDropzone() {
    const dz = document.getElementById('xlsx-dropzone');
    if (!dz) return;
    ['dragenter', 'dragover'].forEach(ev => dz.addEventListener(ev, (e) => {
      e.preventDefault();
      dz.classList.add('dropzone-active');
    }));
    ['dragleave', 'drop'].forEach(ev => dz.addEventListener(ev, (e) => {
      e.preventDefault();
      dz.classList.remove('dropzone-active');
    }));
    dz.addEventListener('drop', (e) => {
      const f = e.dataTransfer?.files?.[0];
      if (f) this.previewXlsxFile(f);
    });
  },

  async loadSystemView() {
    try {
      const [health, meta] = await Promise.all([
        Utils.api('/api/system/health'),
        Utils.api('/api/system/meta'),
      ]);
      this.state.meta = meta;
      document.getElementById('sys-gsheet-url').value = meta.default_gsheet_url || '';

      const c = health.counts;
      document.getElementById('sys-health-cards').innerHTML = [
        { k: 'Đơn hàng', v: Utils.number(c.orders) },
        { k: 'Dòng chi tiết', v: Utils.number(c.order_items) },
        { k: 'Sản phẩm (SKU)', v: Utils.number(c.products) },
        { k: 'Khách hàng', v: Utils.number(c.customers) },
        { k: 'Chiến dịch', v: Utils.number(c.campaigns) },
        { k: 'Dung lượng SQLite', v: `${Utils.bytes(health.db_size_bytes)} (${health.journal_mode.toUpperCase()})` },
      ].map(x => `
        <div class="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-3.5 shadow-xs">
          <div class="text-[11px] font-semibold text-slate-500">${x.k}</div>
          <div class="text-base font-extrabold tabular-nums mt-1">${x.v}</div>
        </div>
      `).join('');

      const bl = meta.backups || [];
      document.getElementById('sys-backups-list').innerHTML = bl.length
        ? `<div class="font-semibold mb-1">Bản sao lưu cục bộ gần nhất (data/backups/):</div>` +
          bl.slice(0, 5).map(b => `<div class="font-mono text-[11px]">• ${Utils.esc(b.filename)} (${Utils.bytes(b.size_bytes)} · ${Utils.esc(b.modified_at)})</div>`).join('')
        : 'Chưa có file backup trong thư mục data/backups/.';
    } catch (err) {
      Utils.toast(err.message, 'error');
    }
  },

  async previewGoogleSheet() {
    const url = document.getElementById('sys-gsheet-url').value.trim();
    if (!url) return Utils.toast('Vui lòng nhập URL Google Sheets.', 'warning');
    const btn = document.getElementById('btn-preview-gsheet');
    btn.disabled = true;
    btn.textContent = 'Đang tải...';
    try {
      const preview = await Utils.api('/api/system/import/preview-gsheet', {
        method: 'POST',
        body: { url },
      });
      this.renderImportPreview(preview);
      Utils.toast('Đã tải và phân tích Dry-Run thành công.', 'info');
    } catch (err) {
      Utils.toast(err.message, 'error');
    } finally {
      btn.disabled = false;
      btn.textContent = 'Tải & Xem trước';
    }
  },

  async previewXlsxFile(file) {
    if (!file) return;
    const fd = new FormData();
    fd.append('file', file);
    try {
      const preview = await Utils.api('/api/system/import/preview-xlsx', { method: 'POST', body: fd });
      this.renderImportPreview(preview);
      Utils.toast(`Đã phân tích file ${file.name}.`, 'info');
    } catch (err) {
      Utils.toast(err.message, 'error');
    }
  },

  renderImportPreview(p) {
    this.state.currentPreview = p;
    const s = p.summary;
    const panel = document.getElementById('import-preview-panel');
    panel.classList.remove('hidden');
    panel.innerHTML = `
      <div class="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 dark:border-slate-800 pb-3">
        <div>
          <h3 class="text-base font-bold text-slate-900 dark:text-white">Kết quả Xem trước (Dry-Run Preview) — ${Utils.esc(p.filename)}</h3>
          <p class="text-xs text-slate-500">Các sheet tìm thấy: ${p.sheets_found.map(x => `<span class="font-semibold">${Utils.esc(x)}</span>`).join(', ')}</p>
        </div>
        <button type="button" onclick="document.getElementById('import-preview-panel').classList.add('hidden')" class="text-xs font-semibold text-slate-500 hover:text-slate-800">Đóng xem trước</button>
      </div>

      <div class="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-6 gap-3 text-xs tabular-nums">
        <div class="p-3 rounded-xl bg-slate-50 dark:bg-slate-800"><div class="text-slate-500">Sản phẩm</div><div class="text-base font-bold">${s.products_total} <span class="text-[11px] text-emerald-600">(+${s.products_new} mới)</span></div></div>
        <div class="p-3 rounded-xl bg-slate-50 dark:bg-slate-800"><div class="text-slate-500">Khách hàng</div><div class="text-base font-bold">${s.customers_total} <span class="text-[11px] text-emerald-600">(+${s.customers_new} mới)</span></div></div>
        <div class="p-3 rounded-xl bg-emerald-50 dark:bg-emerald-950/40"><div class="text-emerald-700 dark:text-emerald-300">Đơn hợp lệ mới</div><div class="text-base font-bold text-emerald-700 dark:text-emerald-300">${s.orders_valid_rows} dòng</div></div>
        <div class="p-3 rounded-xl bg-amber-50 dark:bg-amber-950/40"><div class="text-amber-700 dark:text-amber-300">Trùng trong file</div><div class="text-base font-bold text-amber-700 dark:text-amber-300">${s.orders_duplicate_in_file} dòng</div></div>
        <div class="p-3 rounded-xl bg-rose-50 dark:bg-rose-950/40"><div class="text-rose-700 dark:text-rose-300">Đơn lỗ gộp</div><div class="text-base font-bold text-rose-700 dark:text-rose-300">${s.orders_loss_warnings} đơn</div></div>
        <div class="p-3 rounded-xl bg-slate-50 dark:bg-slate-800"><div class="text-slate-500">Lỗi định dạng</div><div class="text-base font-bold ${s.errors_count > 0 ? 'text-rose-600' : ''}">${s.errors_count}</div></div>
      </div>

      <div class="text-xs text-slate-600 dark:text-slate-300 tabular-nums">
        Tổng doanh thu hợp lệ dự kiến nạp: <strong class="text-blue-600 dark:text-blue-400">${Utils.currency(s.total_valid_revenue)}</strong> ·
        Tổng lợi nhuận gộp: <strong class="text-emerald-600 dark:text-emerald-400">${Utils.currency(s.total_valid_gross_profit)}</strong>
        ${s.orders_already_in_db > 0 ? ` · <span class="text-slate-500">Đã có sẵn trong DB (tự bỏ qua): ${s.orders_already_in_db} đơn</span>` : ''}
      </div>

      ${p.duplicates.length ? `
        <div class="p-3.5 rounded-xl bg-amber-50/80 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-800 text-xs space-y-2">
          <div class="font-bold text-amber-800 dark:text-amber-300">Phát hiện ${p.duplicates.length} dòng trùng hoàn toàn trong file nguồn:</div>
          ${p.duplicates.map(d => `<div class="font-mono">• Dòng ${d.row}: <strong>${Utils.esc(d.order_code)}</strong> (${Utils.esc(d.sku)}, ${Utils.currency(d.revenue)}) — ${Utils.esc(d.reason)}</div>`).join('')}
          <div class="flex flex-wrap gap-4 pt-1">
            <label class="inline-flex items-center gap-1.5 font-semibold cursor-pointer">
              <input type="radio" name="dup-mode" value="skip" checked /> Tự động bỏ qua dòng trùng (Mặc định)
            </label>
            <label class="inline-flex items-center gap-1.5 font-semibold cursor-pointer">
              <input type="radio" name="dup-mode" value="import_with_warning" /> Nhập kèm cảnh báo (gắn hậu tố -DUP)
            </label>
          </div>
        </div>
      ` : ''}

      ${p.loss_warnings.length ? `
        <div class="p-3.5 rounded-xl bg-rose-50/80 dark:bg-rose-950/30 border border-rose-200 dark:border-rose-800 text-xs space-y-1">
          <div class="font-bold text-rose-800 dark:text-rose-300">Cảnh báo ${p.loss_warnings.length} đơn hàng lợi nhuận gộp âm (vẫn được nhập và gắn nhãn "Lỗ gộp"):</div>
          ${p.loss_warnings.map(w => `<div>• Dòng ${w.row}: <strong class="font-mono">${Utils.esc(w.order_code)}</strong> — Lợi nhuận: <strong class="text-rose-600">${Utils.currency(w.gross_profit)}</strong></div>`).join('')}
        </div>
      ` : ''}

      ${p.errors.length ? `
        <div class="p-3.5 rounded-xl bg-rose-100/70 dark:bg-rose-950/50 border border-rose-300 text-xs space-y-1 max-h-40 overflow-y-auto">
          <div class="font-bold text-rose-800 dark:text-rose-300">Dòng lỗi (${p.errors.length}):</div>
          ${p.errors.map(er => `<div>• [${Utils.esc(er.sheet)} · Dòng ${er.row}] ${Utils.esc(er.message)}</div>`).join('')}
        </div>
      ` : ''}

      <div class="flex justify-end gap-2.5 pt-2">
        <button type="button" onclick="document.getElementById('import-preview-panel').classList.add('hidden')" class="px-4 py-2 rounded-xl border border-slate-200 dark:border-slate-700 text-xs font-semibold">Hủy</button>
        <button type="button" id="btn-commit-import" onclick="App.commitImport()" class="px-5 py-2.5 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold shadow-sm">Xác nhận Import vào SQLite (Transaction)</button>
      </div>
    `;
    panel.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  },

  async commitImport() {
    if (!this.state.currentPreview) return;
    const modeEl = document.querySelector('input[name="dup-mode"]:checked');
    const duplicate_mode = modeEl ? modeEl.value : 'skip';
    const btn = document.getElementById('btn-commit-import');
    btn.disabled = true;
    btn.textContent = 'Đang ghi vào SQLite...';
    try {
      const res = await Utils.api('/api/system/import/commit', {
        method: 'POST',
        body: { preview_id: this.state.currentPreview.preview_id, duplicate_mode },
      });
      Utils.toast(
        `Import thành công: ${res.orders_inserted} đơn, ${res.products_upserted} SKU, ${res.customers_upserted} KH (bỏ qua ${res.duplicates_skipped} dòng trùng).`
      );
      document.getElementById('import-preview-panel').classList.add('hidden');
      this.state.currentPreview = null;
      await this.refreshMetaAndHealth();
      await this.loadSystemView();
    } catch (err) {
      Utils.toast(err.message, 'error');
      btn.disabled = false;
      btn.textContent = 'Xác nhận Import vào SQLite (Transaction)';
    }
  },

  async restoreDatabase(file) {
    if (!file) return;
    const ok = await Utils.confirm({
      title: `Khôi phục CSDL từ "${file.name}"?`,
      message: 'Hệ thống sẽ tự động tạo bản sao lưu an toàn của CSDL hiện tại trước khi ghi đè bằng file backup này.',
      confirmText: 'Khôi phục CSDL',
    });
    if (!ok) return;
    const fd = new FormData();
    fd.append('file', file);
    try {
      const res = await Utils.api('/api/system/restore', { method: 'POST', body: fd });
      Utils.toast(`Khôi phục thành công! Bản sao lưu an toàn: ${res.safety_backup}`);
      await this.refreshMetaAndHealth();
      await this.loadSystemView();
    } catch (err) {
      Utils.toast(err.message, 'error');
    }
  },

  // SCREEN 7: EMPLOYEES & USER ACCOUNTS (ADMIN ONLY)
  async loadUsers() {
    try {
      const qs = Utils.qs({
        search: document.getElementById('users-search')?.value,
        role: document.getElementById('users-role-filter')?.value,
      });
      const data = await Utils.api(`/api/users${qs}`);
      this.state.allUsers = data.items || [];
      const s = data.summary || {};

      document.getElementById('users-kpi-grid').innerHTML = [
        { k: 'Tổng tài khoản', v: Utils.number(s.total), cls: 'text-slate-900 dark:text-white' },
        { k: 'Quản trị viên', v: Utils.number(s.admin_count), cls: 'text-blue-600 dark:text-blue-400' },
        { k: 'Nhân viên', v: Utils.number(s.staff_count), cls: 'text-emerald-600 dark:text-emerald-400' },
        { k: 'Hoạt động / Đã khóa', v: `${Utils.number(s.active_count)} / ${Utils.number(s.locked_count)}`, cls: 'text-indigo-600 dark:text-indigo-400' },
      ].map(x => `
        <div class="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-4 shadow-xs">
          <div class="text-xs font-semibold text-slate-500">${x.k}</div>
          <div class="text-xl font-extrabold tabular-nums mt-1 ${x.cls}">${x.v}</div>
        </div>
      `).join('');

      const tbody = document.getElementById('users-tbody');
      if (!data.items.length) {
        tbody.innerHTML = '<tr><td colspan="7" class="px-4 py-10 text-center text-slate-500">Không tìm thấy tài khoản phù hợp.</td></tr>';
        return;
      }
      const meId = this.state.currentUser?.id;
      tbody.innerHTML = data.items.map(u => `
        <tr class="hover:bg-slate-50 dark:hover:bg-slate-800/40 text-xs ${!u.is_active ? 'opacity-60' : ''}">
          <td class="px-3 py-3 font-mono font-bold text-slate-900 dark:text-white whitespace-nowrap">
            ${Utils.esc(u.username)}
            ${u.id === meId ? '<span class="ml-1 px-1.5 py-0.5 rounded text-[10px] bg-slate-200 dark:bg-slate-700 text-slate-700 dark:text-slate-200">Bạn</span>' : ''}
          </td>
          <td class="px-3 py-3 font-semibold">${Utils.esc(u.full_name)}</td>
          <td class="px-3 py-3 whitespace-nowrap">
            ${u.role === 'admin'
              ? '<span class="inline-flex items-center whitespace-nowrap px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-blue-100 text-blue-700 dark:bg-blue-900/40 dark:text-blue-300">Quản trị viên</span>'
              : '<span class="inline-flex items-center whitespace-nowrap px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-emerald-100 text-emerald-700 dark:bg-emerald-900/40 dark:text-emerald-300">Nhân viên</span>'}
          </td>
          <td class="px-3 py-3">
            <div class="tabular-nums">${Utils.esc(u.phone || '—')}</div>
            <div class="text-[11px] text-slate-500">${Utils.esc(u.email || '—')}</div>
          </td>
          <td class="px-3 py-3 tabular-nums text-slate-500 whitespace-nowrap">${Utils.dateTimeVN(u.last_login_at)}</td>
          <td class="px-3 py-3 whitespace-nowrap">
            <button type="button" ${u.id === meId ? 'disabled' : ''} onclick="App.toggleUserActive(${u.id}, ${u.is_active ? 0 : 1})"
              class="inline-flex items-center whitespace-nowrap px-2.5 py-0.5 rounded-full text-[11px] font-semibold disabled:opacity-60 ${u.is_active ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-900/40 dark:text-emerald-300' : 'bg-rose-100 text-rose-700 dark:bg-rose-900/40 dark:text-rose-300'}">
              ${u.is_active ? 'Hoạt động' : 'Đã khóa'}
            </button>
          </td>
          <td class="px-3 py-3 text-right whitespace-nowrap space-x-1">
            <button type="button" onclick="App.openUserModal(${u.id})" class="px-2 py-1 rounded-lg text-blue-600 dark:text-blue-400 hover:bg-blue-50 dark:hover:bg-blue-950/40 font-medium">Sửa</button>
            ${u.id !== meId
              ? `<button type="button" onclick="App.deleteUser(${u.id}, '${Utils.esc(u.username)}')" class="px-2 py-1 rounded-lg text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950/40 font-medium">Xóa</button>`
              : ''}
          </td>
        </tr>
      `).join('');
    } catch (err) {
      Utils.toast(err.message, 'error');
    }
  },

  openUserModal(userId = null) {
    const u = userId ? this.state.allUsers.find(x => x.id === userId) : null;
    this.openModal(`
      <form onsubmit="App.submitUserForm(event, ${userId || 'null'})" class="p-6 space-y-4 bg-white dark:bg-slate-900">
        <div class="flex items-center justify-between border-b border-slate-200 dark:border-slate-800 pb-3">
          <h3 class="text-base font-bold">${u ? `Chỉnh sửa tài khoản @${Utils.esc(u.username)}` : 'Tạo tài khoản nhân viên mới'}</h3>
          <button type="button" onclick="App.closeModal()" class="p-1.5 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800">
            <svg class="w-5 h-5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M6 18L18 6M6 6l12 12"/></svg>
          </button>
        </div>
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
          <div>
            <label for="uf-username" class="block font-semibold mb-1">Tên đăng nhập *</label>
            <input id="uf-username" required minlength="3" pattern="[a-zA-Z0-9._-]+" spellcheck="false" value="${Utils.esc(u?.username || '')}" ${u ? 'readonly' : ''} placeholder="VD: nv_hoang" class="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 font-mono" />
          </div>
          <div>
            <label for="uf-fullname" class="block font-semibold mb-1">Họ và tên nhân viên *</label>
            <input id="uf-fullname" required value="${Utils.esc(u?.full_name || '')}" placeholder="VD: Nguyễn Văn Hoàng" class="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800" />
          </div>
          <div>
            <label for="uf-role" class="block font-semibold mb-1">Vai trò phân quyền *</label>
            <select id="uf-role" class="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800">
              <option value="staff" ${(u?.role || 'staff') === 'staff' ? 'selected' : ''}>Nhân viên bán hàng</option>
              <option value="admin" ${u?.role === 'admin' ? 'selected' : ''}>Quản trị viên (Admin)</option>
            </select>
          </div>
          <div>
            <label for="uf-password" class="block font-semibold mb-1">${u ? 'Đặt lại mật khẩu mới (tùy chọn)' : 'Mật khẩu (tối thiểu 6 ký tự) *'}</label>
            <input id="uf-password" type="password" ${u ? '' : 'required'} minlength="6" placeholder="${u ? 'Để trống nếu giữ mật khẩu cũ' : 'Nhập mật khẩu cho nhân viên'}" class="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800" />
          </div>
          <div>
            <label for="uf-phone" class="block font-semibold mb-1">Số điện thoại</label>
            <input id="uf-phone" type="tel" value="${Utils.esc(u?.phone || '')}" placeholder="VD: 0901234567" class="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800" />
          </div>
          <div>
            <label for="uf-email" class="block font-semibold mb-1">Email</label>
            <input id="uf-email" type="email" value="${Utils.esc(u?.email || '')}" placeholder="nv@congty.vn" class="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800" />
          </div>
        </div>
        <div class="flex justify-end gap-2 pt-2 border-t border-slate-200 dark:border-slate-800">
          <button type="button" onclick="App.closeModal()" class="px-4 py-2 rounded-xl border border-slate-200 dark:border-slate-700 text-xs font-semibold">Hủy</button>
          <button type="submit" class="px-5 py-2 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold">${u ? 'Lưu thay đổi' : 'Tạo tài khoản'}</button>
        </div>
      </form>
    `, 'max-w-xl');
  },

  async submitUserForm(e, userId) {
    e.preventDefault();
    const pwd = document.getElementById('uf-password').value;
    try {
      if (userId) {
        const payload = {
          full_name: document.getElementById('uf-fullname').value.trim(),
          role: document.getElementById('uf-role').value,
          phone: document.getElementById('uf-phone').value.trim() || null,
          email: document.getElementById('uf-email').value.trim() || null,
        };
        if (pwd) payload.new_password = pwd;
        await Utils.api(`/api/users/${userId}`, { method: 'PUT', body: payload });
        Utils.toast('Đã cập nhật tài khoản nhân viên.');
      } else {
        const payload = {
          username: document.getElementById('uf-username').value.trim(),
          full_name: document.getElementById('uf-fullname').value.trim(),
          role: document.getElementById('uf-role').value,
          password: pwd,
          phone: document.getElementById('uf-phone').value.trim() || null,
          email: document.getElementById('uf-email').value.trim() || null,
        };
        const created = await Utils.api('/api/users', { method: 'POST', body: payload });
        Utils.toast(`Đã tạo tài khoản @${created.username} thành công.`);
      }
      this.closeModal();
      await this.loadUsers();
    } catch (err) {
      Utils.toast(err.message, 'error');
    }
  },

  async toggleUserActive(userId, newVal) {
    try {
      await Utils.api(`/api/users/${userId}`, { method: 'PUT', body: { is_active: newVal } });
      Utils.toast(newVal ? 'Đã mở khóa tài khoản nhân viên.' : 'Đã khóa tài khoản nhân viên.');
      await this.loadUsers();
    } catch (err) {
      Utils.toast(err.message, 'error');
    }
  },

  async deleteUser(userId, username) {
    const ok = await Utils.confirm({
      title: `Xóa tài khoản @${username}?`,
      message: `Bạn có chắc muốn xóa vĩnh viễn tài khoản nhân viên @${username}? Người dùng này sẽ không thể đăng nhập nữa.`,
      confirmText: 'Xóa tài khoản',
    });
    if (!ok) return;
    try {
      await Utils.api(`/api/users/${userId}`, { method: 'DELETE' });
      Utils.toast(`Đã xóa tài khoản @${username}.`);
      await this.loadUsers();
    } catch (err) {
      Utils.toast(err.message, 'error');
    }
  },

  renderPagination(elId, page, totalPages, total, pageSize, onPage) {
    const el = document.getElementById(elId);
    if (!el) return;
    const start = total ? (page - 1) * pageSize + 1 : 0;
    const end = Math.min(page * pageSize, total);
    el.innerHTML = `
      <div class="text-slate-500 tabular-nums">Hiển thị <strong>${Utils.number(start)}–${Utils.number(end)}</strong> / <strong>${Utils.number(total)}</strong> bản ghi</div>
      <div class="flex items-center gap-1.5">
        <button type="button" ${page <= 1 ? 'disabled' : ''} id="${elId}-prev" class="px-3 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 disabled:opacity-40 hover:bg-slate-50 dark:hover:bg-slate-800 font-semibold">Trước</button>
        <span class="px-2 tabular-nums font-semibold">Trang ${page} / ${totalPages}</span>
        <button type="button" ${page >= totalPages ? 'disabled' : ''} id="${elId}-next" class="px-3 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 disabled:opacity-40 hover:bg-slate-50 dark:hover:bg-slate-800 font-semibold">Sau</button>
      </div>
    `;
    const prevBtn = document.getElementById(`${elId}-prev`);
    const nextBtn = document.getElementById(`${elId}-next`);
    if (prevBtn) prevBtn.onclick = () => onPage(page - 1);
    if (nextBtn) nextBtn.onclick = () => onPage(page + 1);
  },

  openModal(html, maxWidthClass = 'max-w-3xl') {
    const card = document.getElementById('modal-card');
    card.className = `pointer-events-auto relative w-full ${maxWidthClass} bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-2xl shadow-2xl animate-scale-in my-6 overflow-hidden`;
    card.innerHTML = html;
    document.getElementById('modal-root').classList.remove('hidden');
  },

  closeModal() {
    document.getElementById('modal-root').classList.add('hidden');
  },

  closeDrawer() {
    document.getElementById('drawer-root').classList.add('hidden');
  },
};

document.addEventListener('DOMContentLoaded', () => App.init());
