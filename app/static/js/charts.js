// Chart.js visualizers with automatic Dark/Light mode palette

window.DashboardCharts = {
  instances: {},

  themeColors() {
    const isDark = document.documentElement.classList.contains('dark');
    return {
      text: isDark ? '#cbd5e1' : '#475569',
      grid: isDark ? 'rgba(148, 163, 184, 0.14)' : 'rgba(148, 163, 184, 0.22)',
      tooltipBg: isDark ? '#0f172a' : '#1e293b',
    };
  },

  destroy(key) {
    if (this.instances[key]) {
      this.instances[key].destroy();
      delete this.instances[key];
    }
  },

  renderMonthly(monthlyData) {
    this.destroy('monthly');
    const canvas = document.getElementById('chart-monthly');
    if (!canvas) return;
    const t = this.themeColors();
    const labels = monthlyData.map(d => d.month);
    const rev = monthlyData.map(d => d.revenue);
    const gp = monthlyData.map(d => d.gross_profit);

    this.instances.monthly = new Chart(canvas, {
      type: 'bar',
      data: {
        labels,
        datasets: [
          {
            label: 'Doanh thu',
            data: rev,
            backgroundColor: 'rgba(37, 99, 235, 0.82)',
            borderRadius: 6,
            maxBarThickness: 42,
            order: 2,
          },
          {
            label: 'Lợi nhuận gộp',
            data: gp,
            type: 'line',
            borderColor: '#10b981',
            backgroundColor: 'rgba(16, 185, 129, 0.14)',
            borderWidth: 2.5,
            pointRadius: 4,
            pointHoverRadius: 6,
            tension: 0.3,
            fill: true,
            order: 1,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: 'index', intersect: false },
        plugins: {
          legend: { labels: { color: t.text, usePointStyle: true, boxWidth: 8 } },
          tooltip: {
            backgroundColor: t.tooltipBg,
            callbacks: {
              label: (ctx) => `${ctx.dataset.label}: ${Utils.currency(ctx.raw)}`,
            },
          },
        },
        scales: {
          x: { grid: { display: false }, ticks: { color: t.text } },
          y: {
            grid: { color: t.grid },
            ticks: { color: t.text, callback: (v) => Utils.compactCurrency(v) },
          },
        },
      },
    });
  },

  renderChannel(channelData) {
    this.destroy('channel');
    const canvas = document.getElementById('chart-channel');
    if (!canvas) return;
    const t = this.themeColors();
    const palette = ['#f97316', '#0f172a', '#6366f1', '#0ea5e9', '#10b981', '#8b5cf6'];
    const labels = channelData.map(d => d.channel);
    const values = channelData.map(d => d.revenue);
    const total = values.reduce((a, b) => a + b, 0) || 1;

    this.instances.channel = new Chart(canvas, {
      type: 'doughnut',
      data: {
        labels,
        datasets: [
          {
            data: values,
            backgroundColor: labels.map((_, i) => palette[i % palette.length]),
            borderWidth: 2,
            borderColor: document.documentElement.classList.contains('dark') ? '#1e293b' : '#ffffff',
            hoverOffset: 6,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        cutout: '62%',
        plugins: {
          legend: {
            position: 'bottom',
            labels: { color: t.text, usePointStyle: true, padding: 12, font: { size: 12 } },
          },
          tooltip: {
            backgroundColor: t.tooltipBg,
            callbacks: {
              label: (ctx) => {
                const pct = ((ctx.raw / total) * 100).toFixed(1);
                return `${ctx.label}: ${Utils.currency(ctx.raw)} (${pct}%)`;
              },
            },
          },
        },
      },
    });
  },

  renderProductsOrCategories(mode, topProducts, byCategory) {
    this.destroy('products');
    const canvas = document.getElementById('chart-products');
    if (!canvas) return;
    const t = this.themeColors();
    const isCat = mode === 'category';
    const rows = isCat ? byCategory : topProducts;
    const labels = rows.map(r => {
      const label = isCat ? r.category : `${r.sku} · ${r.name}`;
      return label.length > 34 ? label.slice(0, 32) + '…' : label;
    });
    const values = rows.map(r => r.revenue);

    this.instances.products = new Chart(canvas, {
      type: 'bar',
      data: {
        labels,
        datasets: [
          {
            label: 'Doanh thu',
            data: values,
            backgroundColor: isCat ? 'rgba(99, 102, 241, 0.85)' : 'rgba(14, 165, 233, 0.85)',
            borderRadius: 6,
            maxBarThickness: 24,
          },
        ],
      },
      options: {
        indexAxis: 'y',
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: false },
          tooltip: {
            backgroundColor: t.tooltipBg,
            callbacks: {
              label: (ctx) => {
                const r = rows[ctx.dataIndex];
                return [
                  `Doanh thu: ${Utils.currency(r.revenue)}`,
                  `Lợi nhuận gộp: ${Utils.currency(r.gross_profit)}`,
                  `Số lượng bán: ${Utils.number(r.quantity)}`,
                ];
              },
            },
          },
        },
        scales: {
          x: {
            grid: { color: t.grid },
            ticks: { color: t.text, callback: (v) => Utils.compactCurrency(v) },
          },
          y: {
            grid: { display: false },
            ticks: { color: t.text, font: { size: 11 } },
          },
        },
      },
    });
  },

  renderRegionSegment(byRegion, bySegment) {
    this.destroy('region');
    this.destroy('segment');
    const t = this.themeColors();

    const cReg = document.getElementById('chart-region');
    if (cReg) {
      this.instances.region = new Chart(cReg, {
        type: 'bar',
        data: {
          labels: byRegion.map(r => `Miền ${r.region}`),
          datasets: [
            {
              label: 'Doanh thu',
              data: byRegion.map(r => r.revenue),
              backgroundColor: ['#3b82f6', '#8b5cf6', '#10b981'],
              borderRadius: 6,
              maxBarThickness: 44,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: {
            legend: { display: false },
            tooltip: {
              backgroundColor: t.tooltipBg,
              callbacks: { label: (ctx) => Utils.currency(ctx.raw) },
            },
          },
          scales: {
            x: { grid: { display: false }, ticks: { color: t.text } },
            y: { grid: { color: t.grid }, ticks: { color: t.text, callback: v => Utils.compactCurrency(v) } },
          },
        },
      });
    }

    const cSeg = document.getElementById('chart-segment');
    if (cSeg) {
      this.instances.segment = new Chart(cSeg, {
        type: 'bar',
        data: {
          labels: bySegment.map(s => s.segment),
          datasets: [
            {
              label: 'Doanh thu',
              data: bySegment.map(s => s.revenue),
              backgroundColor: ['#f59e0b', '#2563eb', '#64748b'],
              borderRadius: 6,
              maxBarThickness: 44,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: {
            legend: { display: false },
            tooltip: {
              backgroundColor: t.tooltipBg,
              callbacks: { label: (ctx) => Utils.currency(ctx.raw) },
            },
          },
          scales: {
            x: { grid: { display: false }, ticks: { color: t.text } },
            y: { grid: { color: t.grid }, ticks: { color: t.text, callback: v => Utils.compactCurrency(v) } },
          },
        },
      });
    }
  },
};
