async function call(url, method = "GET", body) {
  const res = await fetch(url, {
    method,
    headers: { "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = res.status === 204 ? null : await res.json();
  if (!res.ok) throw new Error(data?.error ?? "요청에 실패했습니다.");
  return data;
}

// 재료
const ingredientForm = document.getElementById("ingredient-form");
const ingredientError = document.getElementById("ingredient-error");

ingredientForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  ingredientError.textContent = "";
  const f = ingredientForm.elements;
  try {
    await call("/api/ingredients", "POST", {
      name: f.name.value,
      quantity: Number(f.quantity.value),
      unit: f.unit.value,
      expires_on: f.expires_on.value || null,
    });
    window.location.reload();
  } catch (error) {
    ingredientError.textContent = error.message;
  }
});

document.querySelectorAll(".ing-delete").forEach((button) => {
  button.addEventListener("click", async () => {
    const id = button.closest("li").dataset.id;
    try {
      await call(`/api/ingredients/${id}`, "DELETE");
      window.location.reload();
    } catch (error) {
      ingredientError.textContent = error.message;
    }
  });
});

// 식사
const mealForm = document.getElementById("meal-form");
const mealError = document.getElementById("meal-error");

mealForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  mealError.textContent = "";
  const f = mealForm.elements;
  try {
    await call("/api/meals", "POST", {
      date: f.date.value,
      meal_type: f.meal_type.value,
      menu: f.menu.value,
      eating_out: f.eating_out.checked,
      ingredients: [...mealForm.querySelectorAll('input[name="ingredients"]:checked')].map((box) => Number(box.value)),
    });
    if (f.eating_out.checked) {
      // 외식은 소비 기록으로 바로 이어 준다 (금액은 소비 화면에서 입력)
      const params = new URLSearchParams({ date: f.date.value, type: "지출", category: "식비", memo: f.menu.value });
      window.location.href = `/finance?${params.toString()}`;
      return;
    }
    window.location.reload();
  } catch (error) {
    mealError.textContent = error.message;
  }
});

document.querySelectorAll(".meal-delete").forEach((button) => {
  button.addEventListener("click", async () => {
    if (!confirm("이 식사 기록을 삭제할까요?")) return;
    const id = button.closest("tr").dataset.id;
    try {
      await call(`/api/meals/${id}`, "DELETE");
      window.location.reload();
    } catch (error) {
      mealError.textContent = error.message;
    }
  });
});

// 메뉴 추천 (참고용)
const menuBtn = document.getElementById("menu-btn");
if (menuBtn) {
  menuBtn.addEventListener("click", async () => {
    const card = document.getElementById("menu-card");
    const list = document.getElementById("menu-list");
    const errorBox = document.getElementById("menu-error");
    errorBox.textContent = "";
    menuBtn.disabled = true;
    menuBtn.textContent = "추천 중...";
    try {
      const data = await call("/api/ai/menu", "POST");
      document.getElementById("menu-disclaimer").textContent = data.disclaimer;
      list.innerHTML = "";
      if (!data.menus.length) {
        list.innerHTML = "<li>추천할 메뉴가 없습니다.</li>";
      }
      data.menus.forEach((menu) => {
        const li = document.createElement("li");
        const title = document.createElement("strong");
        title.textContent = menu.name;
        if (menu.expiring_used.length) {
          const badge = document.createElement("span");
          badge.className = "tag income";
          badge.textContent = "임박 재료 사용";
          title.appendChild(document.createTextNode(" "));
          title.appendChild(badge);
        }
        const uses = document.createElement("div");
        uses.className = "muted";
        uses.textContent = `사용 재료: ${menu.uses.join(", ") || "없음"}`;
        li.append(title, uses);
        if (menu.missing.length) {
          const missing = document.createElement("div");
          missing.className = "warn-text";
          missing.textContent = `부족한 재료: ${menu.missing.join(", ")}`;
          li.appendChild(missing);
        }
        if (menu.note) {
          const note = document.createElement("div");
          note.className = "muted";
          note.textContent = menu.note;
          li.appendChild(note);
        }
        list.appendChild(li);
      });
      card.hidden = false;
      card.scrollIntoView({ behavior: "smooth" });
    } catch (error) {
      errorBox.textContent = error.message;
      card.hidden = false;
    } finally {
      menuBtn.disabled = false;
      menuBtn.textContent = "메뉴 추천 받기";
    }
  });
}
