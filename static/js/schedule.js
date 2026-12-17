const calendarEl = document.getElementById("calendar");
const dialog = document.getElementById("schedule-dialog");
const form = document.getElementById("schedule-form");
const dialogTitle = document.getElementById("dialog-title");
const deleteBtn = document.getElementById("delete-btn");
const errorBox = document.getElementById("form-error");
const fixedFields = document.getElementById("fixed-fields");
const exceptionField = document.getElementById("exception-field");
const exceptionList = document.getElementById("exception-list");
const exceptionInput = document.getElementById("exception-input");
const semesterStart = calendarEl.dataset.semesterStart;
const semesterEnd = calendarEl.dataset.semesterEnd;

let editingId = null;
let exceptions = [];

function localDate(date) {
  const pad = (n) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

function toggleFixed() {
  const fixed = form.elements.is_fixed.checked;
  fixedFields.hidden = !fixed;
  // 제외 날짜는 반복 일정에만 의미가 있다
  exceptionField.hidden = !(fixed && editingId !== null);
}

function renderExceptions() {
  exceptionList.innerHTML = "";
  exceptions.forEach((day) => {
    const chip = document.createElement("span");
    chip.className = "chip removable";
    chip.textContent = day;
    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "chip-remove";
    remove.setAttribute("aria-label", `${day} 제외 취소`);
    remove.textContent = "✕";
    remove.addEventListener("click", () => {
      exceptions = exceptions.filter((item) => item !== day);
      renderExceptions();
    });
    chip.appendChild(remove);
    exceptionList.appendChild(chip);
  });
  if (!exceptions.length) {
    exceptionList.innerHTML = '<span class="muted">제외한 날짜가 없습니다.</span>';
  }
}

document.getElementById("exception-add").addEventListener("click", () => {
  const day = exceptionInput.value;
  if (!day) return;
  if (!exceptions.includes(day)) exceptions.push(day);
  exceptions.sort();
  exceptionInput.value = "";
  renderExceptions();
});

function openForm(data = {}) {
  editingId = data.id ?? null;
  form.reset();
  dialogTitle.textContent = editingId ? "일정 수정" : "일정 등록";
  form.elements.title.value = data.title ?? "";
  form.elements.type.value = data.type ?? "기타";
  form.elements.color.value = data.color ?? "#4f7cff";
  form.elements.date.value = data.date ?? localDate(new Date());
  form.elements.start_time.value = data.startTime ?? "09:00";
  form.elements.end_time.value = data.endTime ?? "10:00";
  form.elements.is_fixed.checked = Boolean(data.is_fixed);
  form.querySelectorAll('input[name="weekday"]').forEach((box) => {
    box.checked = (data.weekdays ?? []).includes(Number(box.value));
  });
  form.elements.repeat_start.value = data.repeat_start ?? semesterStart;
  form.elements.repeat_end.value = data.repeat_end ?? semesterEnd;
  form.elements.memo.value = data.memo ?? "";
  exceptions = [...(data.exception_dates ?? [])];
  renderExceptions();
  errorBox.textContent = "";
  deleteBtn.hidden = editingId === null;
  toggleFixed();
  dialog.showModal();
}

function fromSchedule(s) {
  return {
    id: s.id,
    title: s.title,
    type: s.type,
    color: s.color,
    date: s.start.slice(0, 10),
    startTime: s.start.slice(11, 16),
    endTime: s.end.slice(11, 16),
    is_fixed: s.is_fixed,
    weekdays: s.weekdays,
    repeat_start: s.repeat_start,
    repeat_end: s.repeat_end,
    exception_dates: s.exception_dates,
    memo: s.memo,
  };
}

// 겹침과 빈 시간 대안을 잠깐 보여 준다. 저장은 이미 끝난 뒤다.
function showToast(message) {
  const toast = document.createElement("div");
  toast.className = "toast";
  toast.setAttribute("role", "status");
  toast.textContent = message;
  document.body.appendChild(toast);
  setTimeout(() => toast.remove(), 7000);
}

function describeConflicts(body) {
  if (!body.conflicts || !body.conflicts.length) return;
  const first = body.conflicts[0];
  const more = body.conflicts.length > 1 ? ` 외 ${body.conflicts.length - 1}건` : "";
  let message = `겹치는 일정이 있어요: ${first.title} (${first.start.slice(11, 16)}–${first.end.slice(11, 16)})${more}.`;
  if (body.suggestion) {
    message += ` 같은 길이의 빈 시간: ${body.suggestion.start.slice(11, 16)}–${body.suggestion.end.slice(11, 16)}.`;
  }
  showToast(message);
}

const calendar = new FullCalendar.Calendar(calendarEl, {
  initialView: "dayGridMonth",
  locale: "ko",
  headerToolbar: { left: "prev,next today", center: "title", right: "" },
  height: "auto",
  selectable: true,
  nowIndicator: true,
  slotMinTime: "00:00:00",
  slotMaxTime: "24:00:00",
  slotDuration: "00:30:00",
  events: (info, success, failure) => {
    const start = info.startStr.slice(0, 10);
    const end = info.endStr.slice(0, 10);
    fetch(`/api/events?start=${start}&end=${end}`)
      .then((res) => res.json())
      .then(success)
      .catch(failure);
  },
  dateClick: (info) => {
    const hasTime = info.dateStr.length > 10;
    openForm({
      date: info.dateStr.slice(0, 10),
      startTime: hasTime ? info.dateStr.slice(11, 16) : "09:00",
      endTime: hasTime ? addOneHour(info.dateStr.slice(11, 16)) : "10:00",
    });
  },
  select: (info) => {
    const hasTime = info.startStr.length > 10;
    openForm({
      date: info.startStr.slice(0, 10),
      startTime: hasTime ? info.startStr.slice(11, 16) : "09:00",
      endTime: hasTime ? info.endStr.slice(11, 16) : "10:00",
    });
    calendar.unselect();
  },
  eventClick: (info) => {
    if (["assignment", "work_block"].includes(info.event.extendedProps.kind)) {
      window.location.href = `/assignments/${info.event.extendedProps.assignment_id}`;
      return;
    }
    fetch(`/api/schedules/${info.event.extendedProps.schedule_id}`)
      .then((res) => res.json())
      .then((s) => openForm(fromSchedule(s)));
  },
});

function addOneHour(hhmm) {
  const [h, m] = hhmm.split(":").map(Number);
  return `${String((h + 1) % 24).padStart(2, "0")}:${String(m).padStart(2, "0")}`;
}

calendar.render();

form.elements.is_fixed.addEventListener("change", toggleFixed);
document.getElementById("cancel-btn").addEventListener("click", () => dialog.close());
document.getElementById("new-btn").addEventListener("click", () => openForm({
  date: localDate(calendar.getDate()),
}));

document.querySelectorAll("[data-view]").forEach((btn) => {
  btn.addEventListener("click", () => {
    calendar.changeView(btn.dataset.view);
    document.querySelectorAll("[data-view]").forEach((b) => b.classList.toggle("active", b === btn));
  });
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const date = form.elements.date.value;
  const payload = {
    title: form.elements.title.value,
    type: form.elements.type.value,
    color: form.elements.color.value,
    memo: form.elements.memo.value,
    is_fixed: form.elements.is_fixed.checked,
    start: `${date}T${form.elements.start_time.value}`,
    end: `${date}T${form.elements.end_time.value}`,
    weekdays: [...form.querySelectorAll('input[name="weekday"]:checked')].map((box) => Number(box.value)),
    repeat_start: form.elements.repeat_start.value || null,
    repeat_end: form.elements.repeat_end.value || null,
    exception_dates: exceptions,
  };

  const res = await fetch(editingId ? `/api/schedules/${editingId}` : "/api/schedules", {
    method: editingId ? "PUT" : "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const body = await res.json();
  if (!res.ok) {
    errorBox.textContent = body.error;
    return;
  }
  dialog.close();
  calendar.refetchEvents();
  describeConflicts(body);
});

deleteBtn.addEventListener("click", async () => {
  if (editingId === null || !confirm("이 일정을 삭제할까요?")) return;
  await fetch(`/api/schedules/${editingId}`, { method: "DELETE" });
  dialog.close();
  calendar.refetchEvents();
});
