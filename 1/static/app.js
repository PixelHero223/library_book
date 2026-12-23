const $ = (id) => document.getElementById(id);
let token = localStorage.getItem("token") || sessionStorage.getItem("token");
if (token) localStorage.setItem("token", token);
sessionStorage.removeItem("token");
let onSave;

async function api(url, options = {}) {
  const headers = { ...options.headers };
  if (token) headers.Authorization = `Bearer ${token}`;
  const res = await fetch(url, { ...options, headers });
  if (res.status === 401 && token) logout();
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(typeof body.detail === "string" ? body.detail : "Перевірте введені дані");
  }
  return res.status === 204 ? null : res.json();
}

const sendJson = (url, method, data) =>
  api(url, { method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) });

async function upload(url, file) {
  if (!file || !file.size) return;
  const data = new FormData();
  data.append("file", file);
  await api(url, { method: "PUT", body: data });
}

// Створення елементів без innerHTML, щоб уникнути XSS
function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children);
  return node;
}

const picture = (item, label, cls) => item.image
  ? el("img", { src: `/static/images/${item.image}`, alt: label, className: cls })
  : el("div", { className: `${cls} placeholder`, textContent: label[0] });

const button = (text, onclick) => el("button", { textContent: text, onclick });

function openEditor(title, fields, save) {
  $("editor-title").textContent = title;
  $("editor-error").textContent = "";
  $("fields").replaceChildren(...fields.map(([name, label, type, value]) => {
    const input = el(type === "textarea" ? "textarea" : "input", { name });
    if (type === "file") Object.assign(input, { type, accept: "image/jpeg,image/png,image/webp" });
    else Object.assign(input, { value: value || "", required: name !== "description" });
    return el("label", {}, label, input);
  }));
  onSave = save;
  $("dialog").showModal();
}

function editBook(author, book) {
  openEditor(book ? "Редагувати книгу" : "Нова книга", [
    ["title", "Назва", "text", book?.title],
    ["description", "Опис", "textarea", book?.description],
    ["image", "Обкладинка", "file"],
  ], async (form) => {
    const data = { title: form.get("title"), description: form.get("description") || null };
    const saved = book
      ? await sendJson(`/books/${book.id}`, "PUT", data)
      : await sendJson(`/authors/${author.id}/books/`, "POST", data);
    book = saved; // якщо картинка не завантажиться, повторне збереження не створить дубль
    await upload(`/books/${saved.id}/image`, form.get("image"));
  });
}

async function removeBook(book) {
  if (!confirm(`Видалити книгу «${book.title}»?`)) return;
  try { await api(`/books/${book.id}`, { method: "DELETE" }); }
  catch (e) { $("message").textContent = e.message; }
  await load();
}

async function removeAuthor(author) {
  if (!confirm(`Видалити автора «${author.name}» та всі його книги?`)) return;
  try { await api(`/authors/${author.id}`, { method: "DELETE" }); }
  catch (e) { $("message").textContent = e.message; }
  await load();
}

function authorSection(author) {
  const head = el("div", { className: "author-head" },
    picture(author, author.name, "portrait"), el("h2", { textContent: author.name }));
  if (token) head.append(
    button("Додати книгу", () => editBook(author)),
    button("Змінити фото", () => openEditor("Фото автора", [["image", "Файл", "file"]],
      (form) => upload(`/authors/${author.id}/image`, form.get("image")))));
  if (token) head.append(button("Видалити автора", () => removeAuthor(author)));
  const books = author.books.map((book) => {
    const details = el("div", { className: "book-details" },
      el("h3", { textContent: book.title }),
      el("p", { textContent: book.description || "" }));
    if (token) details.append(el("div", { className: "actions" },
      button("Редагувати", () => editBook(author, book)),
      button("Видалити", () => removeBook(book))));
    const card = el("article", { className: "book" }, picture(book, book.title, "cover"), details);
    return card;
  });
  return el("section", { className: "author" }, head, el("div", { className: "shelf" }, ...books));
}

async function load() {
  let login = "";
  if (token) {
    try { login = (await api("/users/me")).login; } catch { logout(); return; }
  }
  $("login").hidden = !!token;
  $("session").hidden = !token;
  $("who").textContent = login;
  const authors = await api("/authors/");
  $("authors").replaceChildren(...authors.map(authorSection));
  if (!authors.length) $("authors").append("Поки що немає жодного автора. Увійдіть, щоб додати першого.");
}

function logout() {
  token = null;
  localStorage.removeItem("token");
  sessionStorage.removeItem("token");
  $("dialog").close();
  load();
}

$("login").onsubmit = async (event) => {
  event.preventDefault();
  try {
    const res = await api("/token", { method: "POST", body: new URLSearchParams(new FormData(event.target)) });
    token = res.access_token;
    localStorage.setItem("token", token);
    event.target.reset();
    $("message").textContent = "";
    await load();
  } catch (e) { $("message").textContent = e.message; }
};
$("logout").onclick = logout;
$("cancel").onclick = () => $("dialog").close();
$("dialog").onclose = () => load();
$("add-author").onclick = () => {
  let author;
  openEditor("Новий автор", [["name", "Ім’я", "text"], ["image", "Фото", "file"]], async (form) => {
    author ??= await sendJson("/authors/", "POST", { name: form.get("name") });
    await upload(`/authors/${author.id}/image`, form.get("image"));
  });
};
$("editor").onsubmit = async (event) => {
  event.preventDefault();
  try {
    await onSave(new FormData(event.target));
    $("dialog").close();
  } catch (e) { $("editor-error").textContent = e.message; }
};

load();
