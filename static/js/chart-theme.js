// 차트 공통 색과 기본 스타일. 팔레트는 dataviz 검증(라이트 배경 기준)을 통과한 값이다.
// 순서는 고정: 같은 항목은 항상 같은 색을 가진다.
const CHART_PALETTE = ["#4f46e5", "#d97706", "#059669", "#dc2626", "#7c3aed", "#0284c7"];

Chart.defaults.font.family = '"Malgun Gothic", "Apple SD Gothic Neo", sans-serif';
Chart.defaults.font.size = 12;
Chart.defaults.color = "#6b7280";
Chart.defaults.borderColor = "#eef0f4";
Chart.defaults.plugins.legend.labels.usePointStyle = true;
Chart.defaults.plugins.legend.labels.boxWidth = 8;
Chart.defaults.plugins.tooltip.backgroundColor = "#111827";
Chart.defaults.plugins.tooltip.cornerRadius = 8;
Chart.defaults.plugins.tooltip.padding = 10;
Chart.defaults.plugins.tooltip.titleFont = { weight: "600" };
