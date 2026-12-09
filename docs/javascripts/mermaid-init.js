// Draws the ```mermaid blocks of the data model pages. The diagrams change the page height,
// so a link to a model section (#member) is followed again once they are drawn.
mermaid.initialize({ startOnLoad: false });
mermaid.run().then(() => {
  const target = location.hash && document.getElementById(location.hash.slice(1));
  if (target) {
    target.scrollIntoView();
  }
});
