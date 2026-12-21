const articleAnchors = new Set([
  "#top",
  "#run-inventory",
  "#report-title",
  "#workflow-intelligence",
  "#workflow-intel-title",
  "#reference-test",
  "#artokun-matched",
  "#artokun-reference",
  "#revision-test",
  "#artokun-revisions",
  "#brief-test",
  "#artokun-brief",
  "#real-test",
  "#artokun-fox",
  "#choice",
  "#pick",
  "#runs",
  "#trials",
  "#artokun-swatches",
  "#context",
  "#token",
  "#maintainer-tokens",
  "#safety",
  "#scope",
  "#official",
  "#recipes",
  "#artokun-scope",
  "#sdk",
  "#sources",
  "#snapshot",

]);

function followArticleAnchor() {
  if (articleAnchors.has(location.hash)) {
    location.replace("./ComfyUI/agentic-comfyui-mcp/" + location.hash);
  }
}

followArticleAnchor();
window.addEventListener("hashchange", followArticleAnchor);
