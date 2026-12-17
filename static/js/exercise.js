const form = document.getElementById("exercise-form");
const errorBox = document.getElementById("exercise-error");
const KIND_NUMBER_FIELDS = ["sets", "reps", "weight_kg", "distance_km"];

// 유형에 맞는 입력칸만 보여 준다
function showKindFields() {
  const kind = form.elements.kind.value;
  form.querySelectorAll(".kind-field").forEach((field) => {
    field.hidden = !field.dataset.kinds.split(" ").includes(kind);
  });
}

form.elements.kind.addEventListener("change", showKindFields);
showKindFields();

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  errorBox.textContent = "";
  const f = form.elements;
  const payload = {
    date: f.date.value,
    name: f.name.value,
    kind: f.kind.value,
    minutes: f.minutes.value,
    memo: f.memo.value,
  };
  // 숨겨진 칸의 값은 보내지 않는다
  KIND_NUMBER_FIELDS.forEach((key) => {
    const input = f[key];
    if (input && !input.closest(".kind-field").hidden) payload[key] = input.value;
  });

  const res = await fetch("/api/exercises", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  if (!res.ok) {
    errorBox.textContent = data.error;
    return;
  }
  window.location.reload();
});

document.querySelectorAll(".exercise-delete").forEach((button) => {
  button.addEventListener("click", async () => {
    if (!confirm("이 운동 기록을 삭제할까요?")) return;
    const id = button.closest("tr").dataset.id;
    await fetch(`/api/exercises/${id}`, { method: "DELETE" });
    window.location.reload();
  });
});

const WEEKDAYS = ["월", "화", "수", "목", "금", "토", "일"];
const dayCanvas = document.getElementById("day-chart");
if (dayCanvas) {
  new Chart(dayCanvas, {
    type: "bar",
    data: {
      labels: WEEKDAYS,
      datasets: [{
        label: "분",
        data: window.EXERCISE_BY_DAY,
        backgroundColor: CHART_PALETTE[0],
        borderRadius: 6,
        maxBarThickness: 36,
      }],
    },
    options: {
      plugins: {
        legend: { display: false },
        tooltip: { callbacks: { label: (ctx) => ` ${ctx.raw}분` } },
      },
      scales: {
        y: { beginAtZero: true, grid: { color: "#eef0f4" }, border: { display: false } },
        x: { grid: { display: false }, border: { display: false } },
      },
    },
  });
}

const trendCanvas = document.getElementById("trend-chart");
if (trendCanvas) {
  new Chart(trendCanvas, {
    type: "line",
    data: {
      labels: window.EXERCISE_TREND.labels,
      datasets: window.EXERCISE_TREND.series.map((s, i) => ({
        label: s.name,
        data: s.minutes,
        borderColor: CHART_PALETTE[i % CHART_PALETTE.length],
        backgroundColor: CHART_PALETTE[i % CHART_PALETTE.length],
        borderWidth: 2,
        pointRadius: 3,
        pointHoverRadius: 5,
        tension: 0.3,
      })),
    },
    options: {
      interaction: { mode: "index", intersect: false },
      plugins: { tooltip: { callbacks: { label: (ctx) => ` ${ctx.dataset.label}: ${ctx.raw}분` } } },
      scales: {
        y: { beginAtZero: true, grid: { color: "#eef0f4" }, border: { display: false } },
        x: { grid: { display: false }, border: { display: false } },
      },
    },
  });
}

// 주간 목표만큼 빈 시간 추천 → 확인 후 일정에 넣기
const planButton = document.getElementById("plan-exercise-btn");
if (planButton) {
  let planBlocks = [];
  planButton.addEventListener("click", async () => {
    const planError = document.getElementById("exercise-plan-error");
    const list = document.getElementById("exercise-plan-list");
    planError.textContent = "";
    list.innerHTML = "";
    try {
      const res = await fetch("/api/exercises/plan", { method: "POST" });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error);
      planBlocks = data.blocks;
      if (!planBlocks.length) {
        list.innerHTML = `<li class="muted">${data.remaining === 0 ? "이번 주 목표를 이미 채웠어요." : "추천할 빈 시간이 없습니다."}</li>`;
      }
      planBlocks.forEach((block) => {
        const li = document.createElement("li");
        const label = document.createElement("label");
        const box = document.createElement("input");
        box.type = "checkbox";
        box.checked = true;
        box.dataset.index = planBlocks.indexOf(block);
        label.append(box, ` ${block.label} · ${block.minutes}분`);
        li.appendChild(label);
        list.appendChild(li);
      });
      document.getElementById("exercise-plan").hidden = false;
    } catch (error) {
      planError.textContent = error.message;
    }
  });

  document.getElementById("apply-exercise-plan").addEventListener("click", async () => {
    const planError = document.getElementById("exercise-plan-error");
    const chosen = [...document.querySelectorAll("#exercise-plan-list input:checked")].map((box) => {
      const block = planBlocks[Number(box.dataset.index)];
      return { start: block.start, end: block.end };
    });
    if (!chosen.length) return;
    try {
      const res = await fetch("/api/exercises/plan/apply", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ blocks: chosen }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error);
      window.location.href = "/schedule";
    } catch (error) {
      planError.textContent = error.message;
    }
  });
}

const aiButton = document.getElementById("ai-exercise-btn");
if (aiButton) {
  aiButton.addEventListener("click", async () => {
    const text = document.getElementById("ai-exercise-text");
    const error = document.getElementById("ai-exercise-error");
    error.textContent = "";
    aiButton.disabled = true;
    try {
      const res = await fetch("/api/ai/exercise-summary", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ week: window.EXERCISE_WEEK }),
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
