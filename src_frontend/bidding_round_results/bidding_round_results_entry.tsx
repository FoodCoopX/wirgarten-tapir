import { createRoot } from "react-dom/client";

import BiddingRoundResults from "./BiddingRoundResults.tsx";

const domNode = document.getElementById("bidding_round-results-root");
if (domNode) {
  const root = createRoot(domNode);
  root.render(<BiddingRoundResults />);
} else {
  console.error("Failed to render bidding_round results from React");
}
