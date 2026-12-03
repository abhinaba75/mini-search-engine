/* Native desktop affordances.
   The browser build never sees this script do anything: every enhancement is
   gated on pywebview's bridge. All document actions pass an id, never a path. */
(() => {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const folderInput = $("folder-input");
  const indexForm = $("index-form");
  const libraryState = $("library-state");
  const browseBtn = $("pick-folder-btn");
  const sampleBtn = $("sample-folder-btn");
  const sampleLabel = $("sample-folder-label");
  const revealBtn = $("modal-reveal");
  const openBtn = $("modal-open");
  const modal = $("modal");
  const docsLink = document.querySelector(".docs-link");

  let bridge = null;
  let started = false;

  function toast(message, kind = "info") {
    document.dispatchEvent(
      new CustomEvent("minisearch:toast", { detail: { message, kind } }),
    );
  }

  async function call(method, ...args) {
    if (!bridge || typeof bridge[method] !== "function") return null;
    try {
      return await bridge[method](...args);
    } catch (error) {
      toast(error && error.message ? error.message : "The desktop action failed.", "error");
      return null;
    }
  }

  function showChrome() {
    document.documentElement.dataset.desktop = "true";
    browseBtn.hidden = false;
    sampleBtn.hidden = false;
    revealBtn.hidden = false;
    openBtn.hidden = false;
    if (docsLink) docsLink.hidden = true;
  }

  async function bootstrap() {
    const info = await call("get_bootstrap");
    if (!info) return;

    if (!folderInput.value.trim()) {
      folderInput.value = info.last_folder || info.sample_folder || "";
    }
    if (info.sample_folder) {
      sampleLabel.textContent = "Try sample notes";
    } else {
      sampleBtn.hidden = true;
    }
  }

  async function pickFolder() {
    if (browseBtn.disabled) return;
    if (!bridge || typeof bridge.pick_folder !== "function") {
      toast("The folder chooser is unavailable.", "error");
      return;
    }
    browseBtn.disabled = true;
    try {
      const path = await call("pick_folder");
      if (!path) return;
      folderInput.value = path;
      folderInput.focus();
      indexForm.requestSubmit();
    } finally {
      browseBtn.disabled = false;
    }
  }

  async function useSample() {
    const state = libraryState.dataset.state;
    if (
      state !== "empty" &&
      !window.confirm(
        "Replace the current index with the bundled sample notes? Your notes are never modified.",
      )
    ) {
      return;
    }
    sampleBtn.disabled = true;
    try {
      const path = await call("sample_folder");
      if (!path) {
        toast("The sample notes could not be prepared.", "error");
        return;
      }
      folderInput.value = path;
      indexForm.requestSubmit();
    } finally {
      sampleBtn.disabled = false;
    }
  }

  function currentDocId() {
    const id = Number(modal.dataset.docId);
    return Number.isInteger(id) && id > 0 ? id : null;
  }

  async function noteAction(method) {
    const id = currentDocId();
    if (!id) {
      toast("Open a note first.", "error");
      return;
    }
    const result = await call(method, id);
    if (result && result.ok === false) {
      toast(result.error || "The desktop action failed.", "error");
    }
  }

  function bind() {
    browseBtn.addEventListener("click", pickFolder);
    sampleBtn.addEventListener("click", useSample);
    revealBtn.addEventListener("click", () => noteAction("reveal_document"));
    openBtn.addEventListener("click", () => noteAction("open_document"));
    indexForm.addEventListener("submit", () => {
      const folder = folderInput.value.trim();
      if (folder) call("remember_folder", folder);
    });
    document.addEventListener("keydown", (event) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "o") {
        event.preventDefault();
        pickFolder();
      }
    });
  }

  function hasBridgeApi() {
    const api = window.pywebview && window.pywebview.api;
    return Boolean(
      api &&
        typeof api.get_bootstrap === "function" &&
        typeof api.pick_folder === "function",
    );
  }

  function start() {
    if (started || !hasBridgeApi()) return;
    started = true;
    bridge = window.pywebview.api;
    showChrome();
    bind();
    bootstrap();
  }

  if (hasBridgeApi()) {
    start();
  } else {
    window.addEventListener("pywebviewready", start, { once: true });
    // Some WebView backends finish injecting just before this script runs.
    setTimeout(start, 1200);
  }
})();
