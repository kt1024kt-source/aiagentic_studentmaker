const form = document.getElementById("finance-form");
const errorBox = document.getElementById("finance-error");
const categories = JSON.parse(form.dataset.categories);

function fillCategories() {
  const type = form.elements.type.value;
  form.elements.category.innerHTML = "";
  categories[type].forEach((name) => {
    const option = document.createElement("option");
    option.value = name;
    option.textContent = name;
    form.elements.category.appendChild(option);
  });
}

form.elements.type.addEventListener("change", fillCategories);
fillCategories();
if (window.FINANCE_PREFILL && window.FINANCE_PREFILL.category) {
  form.elements.category.value = window.FINANCE_PREFILL.category;
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  errorBox.textContent = "";
  const payload = {
    date: form.elements.date.value,
    type: form.elements.type.value,
    category: form.elements.category.value,
    amount: Number(form.elements.amount.value),
    memo: form.elements.memo.value,
  };
  const res = await fetch("/api/finance", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  if (!res.ok) {
    errorBox.textContent = data.error;
    return;
  }
  // 저장 후 다시 불러와 합계와 차트를 맞춘다
  window.location.reload();
});

document.querySelectorAll(".delete-btn").forEach((button) => {
  button.addEventListener("click", async () => {
    if (!confirm("이 내역을 삭제할까요?")) return;
    const id = button.closest("tr").dataset.id;
    await fetch(`/api/finance/${id}`, { method: "DELETE" });
    window.location.reload();
  });
});

if (window.FINANCE_CHART && window.FINANCE_CHART.length) {
  const canvas = document.getElementById("category-chart");
  new Chart(canvas, {
    type: "doughnut",
    data: {
      labels: window.FINANCE_CHART.map((c) => c.category),
      datasets: [{
        data: window.FINANCE_CHART.map((c) => c.amount),
        backgroundColor: window.FINANCE_CHART.map((_, i) => CHART_PALETTE[i % CHART_PALETTE.length]),
        borderColor: "#ffffff",
        borderWidth: 2,
        hoverOffset: 6,
      }],
    },
    options: {
      cutout: "62%",
      plugins: {
        legend: { position: "bottom" },
        tooltip: {
          callbacks: {
            label: (ctx) => ` ${ctx.label}: ${ctx.raw.toLocaleString("ko-KR")}원`,
          },
        },
      },
    },
  });
}

// CSV 가져오기: 먼저 미리보기, 확인 후 저장
const importForm = document.getElementById("import-form");
const importError = document.getElementById("import-error");
const importPreview = document.getElementById("import-preview");
let importRows = [];

importForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  importError.textContent = "";
  importPreview.hidden = true;
  const body = new FormData(importForm);
  const res = await fetch("/api/finance/import", { method: "POST", body });
  const data = await res.json();
  if (!res.ok) {
    importError.textContent = data.error;
    return;
  }
  importRows = data.rows;
  const tbody = document.getElementById("import-rows");
  tbody.innerHTML = "";
  data.rows.slice(0, 50).forEach((row) => {
    const tr = document.createElement("tr");
    [row.date.slice(5), row.type, row.category, row.memo].forEach((text) => {
      const td = document.createElement("td");
      td.textContent = text;
      tr.appendChild(td);
    });
    const amount = document.createElement("td");
    amount.className = "num";
    amount.textContent = `${row.amount.toLocaleString("ko-KR")}원`;
    tr.appendChild(amount);
    tbody.appendChild(tr);
  });
  const more = data.rows.length > 50 ? ` (위 50건만 표시)` : "";
  document.getElementById("import-summary").textContent = `${data.count}건을 읽었습니다.${more}`;
  importPreview.hidden = false;
});

document.getElementById("import-save").addEventListener("click", async () => {
  if (!importRows.length) return;
  if (!confirm(`${importRows.length}건을 소비 기록에 저장할까요?`)) return;
  importError.textContent = "";
  const res = await fetch("/api/finance/import/save", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ rows: importRows }),
  });
  const data = await res.json();
  if (!res.ok) {
    importError.textContent = data.error;
    return;
  }
  window.location.reload();
});

const aiButton = document.getElementById("ai-finance-btn");
if (aiButton) {
  aiButton.addEventListener("click", async () => {
    const text = document.getElementById("ai-finance-text");
    const error = document.getElementById("ai-finance-error");
    error.textContent = "";
    aiButton.disabled = true;
    try {
      const res = await fetch("/api/ai/finance-summary", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ month: window.FINANCE_MONTH }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error);
      text.textContent = data.comment ?? "요약을 만들지 못했습니다.";
      text.hidden = false;
    } catch (err) {
      error.textContent = err.message;
    } finally {
      aiButton.disabled = false;
    }
  });
}
