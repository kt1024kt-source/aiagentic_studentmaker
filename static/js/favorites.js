const favDialog = document.getElementById("fav-dialog");
const favForm = document.getElementById("fav-form");
const favError = document.getElementById("fav-error");
const favList = document.getElementById("fav-list");
const editButton = document.getElementById("fav-edit");

// 이름마다 같은 색이 나오도록 해시로 고른다 (외부 서비스로 주소를 보내지 않는 글자 아이콘)
const FAV_COLORS = ["#4f46e5", "#d97706", "#059669", "#dc2626", "#7c3aed", "#0284c7"];

function colorFor(name) {
  let hash = 0;
  for (const ch of name) hash = (hash * 31 + ch.charCodeAt(0)) >>> 0;
  return FAV_COLORS[hash % FAV_COLORS.length];
}

document.querySelectorAll(".fav-icon[data-letter]").forEach((icon) => {
  icon.style.background = colorFor(icon.title);
});

// 한 번에 2개씩 넘기고, 넘칠 때만 화살표를 보여 준다 (스와이프도 가능)
const PAGE_SIZE = 2;
const prevBtn = document.getElementById("fav-prev");
const nextBtn = document.getElementById("fav-next");

function pageStep() {
  const item = favList.querySelector(".fav-item");
  return item ? (item.offsetWidth + 8) * PAGE_SIZE : 0;
}

function updateArrows() {
  const overflow = favList.scrollWidth > favList.clientWidth + 1;
  prevBtn.hidden = !overflow;
  nextBtn.hidden = !overflow;
  prevBtn.disabled = favList.scrollLeft <= 1;
  nextBtn.disabled = favList.scrollLeft + favList.clientWidth >= favList.scrollWidth - 1;
}

prevBtn.addEventListener("click", () => favList.scrollBy({ left: -pageStep() }));
nextBtn.addEventListener("click", () => favList.scrollBy({ left: pageStep() }));
favList.addEventListener("scroll", updateArrows, { passive: true });
window.addEventListener("resize", updateArrows);
updateArrows();

document.getElementById("fav-add").addEventListener("click", () => {
  favError.textContent = "";
  favForm.reset();
  favDialog.showModal();
});

document.getElementById("fav-cancel").addEventListener("click", () => favDialog.close());

favForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  favError.textContent = "";
  const res = await fetch("/api/favorites", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name: favForm.elements.name.value, url: favForm.elements.url.value }),
  });
  const data = await res.json();
  if (!res.ok) {
    favError.textContent = data.error;
    return;
  }
  window.location.reload();
});

if (editButton) {
  editButton.addEventListener("click", () => {
    const editing = favList.classList.toggle("editing");
    editButton.textContent = editing ? "완료" : "편집";
    favList.querySelectorAll(".fav-remove").forEach((btn) => {
      btn.hidden = !editing;
    });
  });
}

favList.addEventListener("click", async (event) => {
  const button = event.target.closest(".fav-remove");
  if (!button) return;
  const item = button.closest(".fav-item");
  if (!confirm("이 즐겨찾기를 삭제할까요?")) return;
  const res = await fetch(`/api/favorites/${item.dataset.id}`, { method: "DELETE" });
  if (res.ok) {
    item.remove();
    updateArrows();
  }
});
