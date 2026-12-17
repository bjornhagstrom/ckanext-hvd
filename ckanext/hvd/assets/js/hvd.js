/* The HVD form field: a checkbox that shows a category list, and a dataset list that follows the chosen
 * categories. Plain DOM, no dependencies. Without JavaScript both lists are shown and work as they are:
 * the server adds a dataset's category itself (validators.py). Unchecked, both lists are disabled, so
 * nothing is posted (kept values the lists do not offer included) and the dataset is not a high-value dataset.
 * A kept value goes with its category: it is posted only while that category is chosen. */
(function () {
  "use strict";

  function selected(select) {
    return Array.prototype.filter.call(select.options, function (option) { return option.selected; });
  }

  function init(root) {
    var toggle = root.querySelector("[data-hvd-toggle]");
    var body = root.querySelector("[data-hvd-body]");
    var categories = root.querySelector("[data-hvd-categories]");
    var items = root.querySelector("[data-hvd-items]");
    var hint = root.querySelector("[data-hvd-pick-first]");
    var groups = items ? Array.prototype.slice.call(items.querySelectorAll("optgroup")) : [];
    if (!toggle || !body || !categories || !items) return;

    function sync() {
      var on = toggle.checked;
      body.hidden = !on;
      categories.disabled = !on;
      items.disabled = !on;
      var chosen = {};
      selected(categories).forEach(function (option) { chosen[option.value] = true; });
      var any = Object.keys(chosen).length > 0;
      // A kept value (one the lists do not offer) is posted while HVD is ticked and its category is
      // still chosen; a category that is itself hidden (no category) follows the checkbox only.
      var keptPosted = false;
      Array.prototype.forEach.call(root.querySelectorAll("[data-hvd-kept]"), function (input) {
        var category = input.getAttribute("data-category");
        input.disabled = !on || (category !== "" && !chosen[category]);
        if (!input.disabled && category === "") keptPosted = true;
      });
      // A hidden category stands in for the choice, so the list need not have one.
      categories.required = on && !keptPosted;
      items.hidden = !any;
      if (hint) hint.hidden = any || !on;
      // Groups of categories that are not chosen are taken out of the list, not hidden: Safari and some
      // other browsers ignore `hidden` on options in a multiple list and show them greyed out.
      var shown = groups.filter(function (group) { return chosen[group.getAttribute("data-category")]; });
      groups.forEach(function (group) {
        if (shown.indexOf(group) === -1) {
          Array.prototype.forEach.call(group.querySelectorAll("option"), function (option) { option.selected = false; });
          if (group.parentNode === items) items.removeChild(group);
        }
      });
      // Appending in vocabulary order keeps that order when a group is added back.
      shown.forEach(function (group) { items.appendChild(group); });
    }

    toggle.addEventListener("change", sync);
    categories.addEventListener("change", sync);
    sync();
  }

  function start() {
    Array.prototype.forEach.call(document.querySelectorAll("[data-hvd-field]"), init);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start); else start();
  window.hvdField = { init: init };
})();
