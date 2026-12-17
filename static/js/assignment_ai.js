const reviewForm = document.getElementById("review-form");
const aiError = document.getElementById("ai-error");
const reviewError = document.getElementById("review-error");
const warningList = document.getElementById("ai-warnings");
let analyzedNotice = "";

function taskLines(tasks) {
  return tasks.map((task) => `${task.title} | ${task.estimated_minutes}`).join("\n");
}

function parseTaskLines(text) {
  return text
    .split("\n")
    .map((line) => line.trim())
    .filter(Boolean)
    .map((line) => {
      const [title, minutes] = line.split("|").map((part) => part.trim());
      return { title, estimated_minutes: Number(minutes) || 60 };
    });
}

document.getElementById("analyze-btn").addEventListener("click", async () => {
  const text = document.getElementById("notice-text").value.trim();
  const file = document.getElementById("notice-file").files[0];
  aiError.textContent = "";
  reviewError.textContent = "";
  if (!text && !file) {
    aiError.textContent = "공지 내용을 붙여넣거나 이미지·PDF를 올려 주세요.";
    return;
  }
  const button = document.getElementById("analyze-btn");
  button.disabled = true;
  button.textContent = "분석 중...";
  try {
    // 파일이 있으면 파일을 우선해서 읽는다
    const upload = new FormData();
    if (file) upload.append("file", file);
    const res = file
      ? await fetch("/api/ai/notice-file", { method: "POST", body: upload })
      : await fetch("/api/ai/notice", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ text }),
        });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error ?? "분석에 실패했습니다.");

    analyzedNotice = text || `[첨부] ${file.name}`;
    reviewForm.elements.title.value = data.title;
    reviewForm.elements.subject.value = data.subject;
    reviewForm.elements.due_date.value = data.due_date;
    reviewForm.elements.due_time.value = data.due_time;
    reviewForm.elements.priority.value = data.priority;
    reviewForm.elements.description.value = data.description;
    reviewForm.elements.tasks.value = taskLines(data.tasks);
    warningList.innerHTML = "";
    data.warnings.forEach((warning) => {
      const li = document.createElement("li");
      li.textContent = warning;
      warningList.appendChild(li);
    });
    reviewForm.hidden = false;
    reviewForm.scrollIntoView({ behavior: "smooth" });
  } catch (error) {
    aiError.textContent = `${error.message} 직접 등록 화면을 이용해 주세요.`;
  } finally {
    button.disabled = false;
    button.textContent = "분석하기";
  }
});

reviewForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.target;
  const payload = {
    title: form.elements.title.value,
    subject: form.elements.subject.value,
    due_date: form.elements.due_date.value,
    due_time: form.elements.due_time.value,
    priority: form.elements.priority.value,
    description: form.elements.description.value,
    tasks: parseTaskLines(form.elements.tasks.value),
    ai_generated: true,
    source_text: analyzedNotice,
  };
  try {
    const res = await fetch("/api/assignments", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error);
    window.location.href = `/assignments/${data.id}`;
  } catch (error) {
    reviewError.textContent = error.message;
  }
});
