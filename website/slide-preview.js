// Shows a slide preview when you hover over a brick ID in a teaching script table.
// The images and previews/index.json are created by scripts/make_previews.py.
(function () {
  var base = new URL(".", document.currentScript.src); // website root; the address of this JavaScript-file. `new URL(".", …)` takes the main folder of the website

  fetch(new URL("previews/index.json", base)) // loads the file previews/index.json, the list created by the Python-script
    .then(function (r) { return r.ok ? r.json() : null; }) // checks whether the loading worked; if yes (r.ok) the json will be read, if no it returns null
    .then(function (index) { if (index) init(index); }) // runs init(index) only if there is a list
    .catch(function () { /* no previews available: do nothing */ }); // catches errors, e.g. if there is no preview, then nothing happens

  function init(index) {
    // 1. Create the preview window (hidden at first)
    var pop = document.createElement("div"); // creates a new empty HTML-element, `div` is a box
    pop.className = "slide-preview"; // attributes the class that was created in CSS; that is how CSS and JavaScript find each other
    pop.hidden = true; // to hide it at first
    pop.innerHTML = // fills the box with title, image, two buttons and the counter -> the classes sp-title, sp-nav etc. from CSS
      '<div class="sp-title"></div>' + 
      '<img alt="Slide preview">' +
      '<div class="sp-nav">' +
      '<button type="button" class="sp-prev" aria-label="Previous slide">&#8249;</button>' +
      '<span class="sp-count"></span>' +
      '<button type="button" class="sp-next" aria-label="Next slide">&#8250;</button>' + // &#8249; and &#8250; are the icons ‹ and ›; `aria-label` describes the buttons for the screenreader which is important for accessibility
      "</div>";
    document.body.appendChild(pop); // attaches the window to the website


    // 2. Remember the parts of the window and the current state
    // `querySelector` searches for an element based on its class like a CSS-selector
    var img = pop.querySelector("img");
    var title = pop.querySelector(".sp-title");
    var count = pop.querySelector(".sp-count");
    var nav = pop.querySelector(".sp-nav");
    var slides = [];      // all slides of the brick that is currently shown
    var pos = 0;          // which slide is shown (0 = first)
    var current = null;   // the table cell the window currently belongs to
    var hideTimer = null; // timer for hiding the window with a short delay
    var touch = window.matchMedia("(hover: none)").matches; // true on phones and tablets


    // 3. Show the slide at position `pos`
    function render() {
      var s = slides[pos];
      img.src = new URL(s.src, base);
      title.textContent = s.name;
      count.textContent = (pos + 1) + " / " + slides.length; // `pos + 1` because JavaScript (as well as Python) counts starting with 0, humans count starting with 1
      nav.hidden = slides.length < 2; // if there is only one slide the arrows will be hidden
    }


    // 4. Place the window next to the ID, but always inside the screen
    function place(cell) {
      var r = cell.getBoundingClientRect(); // shows where the cell is on the screen (left, right, top, bottom)
      var w = pop.offsetWidth, h = pop.offsetHeight;
      var left = r.right + 8; // window will be placed 8 pixels right from the ID
      if (left + w > window.innerWidth - 8) left = Math.max(8, r.left - w - 8); // if it does not fit it will be placed on the left
      var top = Math.min(Math.max(8, r.top - 20), window.innerHeight - h - 8); // ensures that it never flows over the screen top or bottom
      pop.style.left = left + "px";
      pop.style.top = top + "px";
    }

    // 5. Open the window for a table cell
    function open(cell) {
      clearTimeout(hideTimer);
      if (current === cell && !pop.hidden) return;
      slides = [];
      pos = -1;
      index[cell.dataset.brick].forEach(function (deck) { // `cell.dataset.brick` is the ID of the cell; `index[...]` searches for the ID in the list of the Python-script
        if (pos < 0) pos = slides.length + (deck.start || 0); // in the first presentation, start at its first content slide ("start" in index.json)
        deck.slides.forEach(function (src) { slides.push({ src: src, name: deck.name }); }); // adds all slides of this presentation to the list "slides"
      });
      if (pos < 0 || pos >= slides.length) pos = 0; // safety net: if something went wrong, start at the first slide
      current = cell;
      render();
      pop.hidden = false;
      place(cell);
      img.onload = function () { if (current === cell) place(cell); }; // newly places the window when the image is loaded since the height can change
    }

    // 6. Hide the window, hide it with a short delay, go to the next/previous slide
    function hide() { pop.hidden = true; current = null; } // hides the window
    function hideSoon() { clearTimeout(hideTimer); hideTimer = setTimeout(hide, 250); } // hides the window after 250 milliseconds, ensures time to lead the cursor away from the ID to the window to flip through the slides without the window disappearing in the meantime
    function step(d) { pos = (pos + d + slides.length) % slides.length; render(); } // `step(1)` goes one slide further, `step(-1)` goes one slide back; Modulo `%` ensures that after the last slide we go back to the first

    // 7. Find all brick IDs in the tables and connect them to the preview
    document.querySelectorAll(".teachingscript table tbody tr > td:first-child").forEach(function (cell) { // finds all first cells in every table row in .teachingscript, meaning the ID-column; that's the same selector as in the CSS
      var id = cell.textContent.trim(); // reads the cell, e.g. 05-02-03, and removes the spaces at the edges
      if (!index[id]) return; // no slides for this ID: skip it
      cell.dataset.brick = id; // stores the ID on the cell so that open() (part 2) can read it later
      cell.classList.add("has-preview"); // gives the cell the CSS-class for the dotted underline
      cell.addEventListener("mouseenter", function () { if (!touch) open(cell); }); // mouse hovers over the cell, the preview window opens up (not on touch-devices)
      cell.addEventListener("mouseleave", hideSoon); // mouse leaves the cell and shortly after the preview window closes
      cell.addEventListener("click", function (e) {
        // On touch screens the first tap shows the preview, the second opens the link
        if (touch && current !== cell) { e.preventDefault(); open(cell); }
      });
    });

    // 8. The window itself: stays open while the mouse is on it; buttons for previous/next
    pop.addEventListener("mouseenter", function () { clearTimeout(hideTimer); }); // the hide-timer will be stopped if the mouse hovers over the window so that the window stays open
    pop.addEventListener("mouseleave", hideSoon); // if the mouse leaves the window the window closes shortly after
    pop.querySelector(".sp-prev").addEventListener("click", function () { step(-1); }); // click on `<` we go back a slide, `>` we go a slide further
    pop.querySelector(".sp-next").addEventListener("click", function () { step(1); });

    // 9. Keyboard, scrolling and tapping somewhere else
    document.addEventListener("keydown", function (e) {
      if (pop.hidden) return;
      if (e.key === "Escape") hide(); // `Esc` closes the window
      if (e.key === "ArrowRight") step(1); // the arrow keys flip through the slides; (=== means in JavaScript `is the same as`, equivalent to == in Python)
      if (e.key === "ArrowLeft") step(-1);
    });
    document.addEventListener("scroll", function () { if (!touch) hide(); }, true); // scrolling closes the window; otherwise it would be stuck in the wrong spot because the table is moving
    document.addEventListener("click", function (e) {
      if (touch && current && !pop.contains(e.target) && !current.contains(e.target)) hide(); // for touch-screens: if you touch any space outside of the window it closes the window
    });
  }
})();