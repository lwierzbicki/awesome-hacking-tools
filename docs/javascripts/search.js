// Puts the Pagefind search in the site header: a button that opens a search
// dialog, also opened with "/". The index and the <pagefind-*> elements come
// from `pagefind` (see pagefind.yml), which runs after `mkdocs build`; without
// that step the elements are inert and nothing is shown.
(function () {
  // The site root, wherever the site is served from (a project site lives
  // under /<repository>/). This script is <root>/javascripts/search.js.
  var root = new URL("..", document.currentScript.src);

  function mount() {
    var header = document.querySelector(".md-header__inner");
    if (!header || header.querySelector("pagefind-modal-trigger")) return;

    var config = document.createElement("pagefind-config");
    config.setAttribute("bundle-path", root.pathname + "pagefind/");
    config.setAttribute("base-url", root.pathname);
    document.body.appendChild(config);

    var trigger = document.createElement("pagefind-modal-trigger");
    trigger.setAttribute("shortcut", "/");
    trigger.setAttribute("placeholder", "Search tools");
    trigger.className = "aht-search";
    header.insertBefore(trigger, header.querySelector(".md-header__source"));

    var modal = document.createElement("pagefind-modal");
    document.body.appendChild(modal);
    // A category page holds many tools: list more matching tools per page
    // than the default of three.
    if (window.customElements) {
      customElements.whenDefined("pagefind-modal").then(function () {
        var results = modal.querySelector("pagefind-results");
        if (results) results.setAttribute("max-sub-results", "12");
      });
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", mount);
  } else {
    mount();
  }
})();
