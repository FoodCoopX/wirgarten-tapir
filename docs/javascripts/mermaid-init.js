// Draws the ```mermaid blocks of the data model pages. A diagram that is shrunk to fit the
// page gets a lens: while the mouse is over it, a round magnifier follows the pointer and
// shows the diagram at its natural size. Clicks go through the lens to the diagram.
const LENS_SIZE = 320; // px
const MIN_ZOOM = 2;
const MAX_ZOOM = 8;

function addLens(svg) {
  const [, , viewWidth] = svg.getAttribute("viewBox").split(/\s+/).map(Number);
  const zoom = Math.min(MAX_ZOOM, viewWidth / svg.getBoundingClientRect().width);
  if (zoom < MIN_ZOOM) {
    return;
  }

  const lens = document.createElement("div");
  Object.assign(lens.style, {
    position: "fixed",
    width: `${LENS_SIZE}px`,
    height: `${LENS_SIZE}px`,
    borderRadius: "50%",
    border: "2px solid #2980b9",
    boxShadow: "0 4px 16px rgba(0, 0, 0, 0.3)",
    background: "#fff",
    overflow: "hidden",
    pointerEvents: "none",
    display: "none",
    zIndex: 1000,
  });
  const magnified = svg.cloneNode(true);
  Object.assign(magnified.style, { position: "absolute", maxWidth: "none" });
  lens.appendChild(magnified);
  document.body.appendChild(lens);

  svg.addEventListener("mouseenter", () => {
    const bounds = svg.getBoundingClientRect();
    magnified.setAttribute("width", bounds.width * zoom);
    magnified.setAttribute("height", bounds.height * zoom);
    lens.style.display = "block";
  });
  svg.addEventListener("mouseleave", () => {
    lens.style.display = "none";
  });
  svg.addEventListener("mousemove", (event) => {
    const bounds = svg.getBoundingClientRect();
    lens.style.left = `${event.clientX - LENS_SIZE / 2}px`;
    lens.style.top = `${event.clientY - LENS_SIZE / 2}px`;
    magnified.style.left = `${LENS_SIZE / 2 - (event.clientX - bounds.left) * zoom}px`;
    magnified.style.top = `${LENS_SIZE / 2 - (event.clientY - bounds.top) * zoom}px`;
  });
}

mermaid.initialize({ startOnLoad: false });
mermaid.run().then(() => {
  document.querySelectorAll(".mermaid svg").forEach(addLens);
  // The diagrams change the page height, so a link to a model section (#member) is
  // followed again once they are drawn.
  const target = location.hash && document.getElementById(location.hash.slice(1));
  if (target) {
    target.scrollIntoView();
  }
});
