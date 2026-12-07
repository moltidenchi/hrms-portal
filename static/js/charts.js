// Renders every <canvas data-chart="..." data-source="json-script-id"> on the page.
(function () {
  const palette = ["#4f46e5", "#10b981", "#f59e0b", "#ef4444", "#06b6d4", "#8b5cf6", "#ec4899", "#84cc16"];
  function read(id) { const el = document.getElementById(id); return el ? JSON.parse(el.textContent) : null; }
  function build(canvas) {
    const d = read(canvas.dataset.source);
    if (!d || typeof Chart === "undefined") return;
    const kind = canvas.dataset.chart;
    let cfg;
    if (kind === "doughnut") {
      cfg = { type: "doughnut", data: { labels: d.labels, datasets: [{ data: d.values, backgroundColor: palette }] },
              options: { plugins: { legend: { position: "right" } }, cutout: "62%" } };
    } else if (kind === "leave") {
      cfg = { type: "bar", data: { labels: d.labels, datasets: [
                { label: "Approved", data: d.approved, backgroundColor: "#10b981" },
                { label: "Pending", data: d.pending, backgroundColor: "#f59e0b" },
                { label: "Rejected", data: d.rejected, backgroundColor: "#ef4444" }] },
              options: { scales: { x: { stacked: true }, y: { stacked: true, beginAtZero: true, title: { display: true, text: "days" } } } } };
    } else if (kind === "payroll") {
      cfg = { type: "bar", data: { labels: d.labels, datasets: [
                { label: "Gross", data: d.gross, backgroundColor: "#4f46e5" },
                { label: "Net", data: d.net, backgroundColor: "#10b981" }] },
              options: { scales: { y: { beginAtZero: true, ticks: { callback: (v) => "₹" + (v / 1000).toFixed(0) + "k" } } } } };
    } else if (kind === "line") {
      cfg = { type: "line", data: { labels: d.labels, datasets: [{ label: canvas.dataset.label || "Present", data: d.values,
                borderColor: "#4f46e5", backgroundColor: "rgba(79,70,229,.12)", fill: true, tension: .3 }] },
              options: { plugins: { legend: { display: false } }, scales: { y: { beginAtZero: true, ticks: { precision: 0 } } } } };
    } else {
      cfg = { type: "bar", data: { labels: d.labels, datasets: [{ label: canvas.dataset.label || "Count", data: d.values, backgroundColor: palette }] },
              options: { plugins: { legend: { display: false } }, scales: { y: { beginAtZero: true, ticks: { precision: 0 } } } } };
    }
    cfg.options = Object.assign({ responsive: true, maintainAspectRatio: false, animation: false }, cfg.options);
    new Chart(canvas, cfg);
  }
  document.addEventListener("DOMContentLoaded", () => document.querySelectorAll("canvas[data-chart]").forEach(build));
})();
