// 날씨: 부산대 부근 기온과 날씨 (서버가 30분 저장)
const weatherEl = document.getElementById("weather");
fetch("/api/weather")
  .then((res) => (res.ok ? res.json() : Promise.reject()))
  .then((data) => {
    weatherEl.textContent = `${data.place} · ${data.temperature}°C · ${data.description}`;
  })
  .catch(() => {
    weatherEl.textContent = "날씨를 불러오지 못했습니다";
  });

const summaryEl = document.getElementById("ai-today-summary");
const recEl = document.getElementById("ai-today-rec");
const sourceEl = document.getElementById("ai-today-source");

const SOURCE_LABEL = { ai: "AI 요약", cache: "오늘의 AI 요약 (저장본)", rule: "규칙 기반 요약" };

fetch("/api/ai/today")
  .then((res) => res.json())
  .then((data) => {
    summaryEl.textContent = data.summary;
    recEl.textContent = `추천: ${data.recommendation}`;
    if (sourceEl) sourceEl.textContent = SOURCE_LABEL[data.source] ?? "";
  })
  .catch(() => {
    summaryEl.textContent = "요약을 불러오지 못했습니다.";
  });
