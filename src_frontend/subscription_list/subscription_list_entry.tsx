import { createRoot } from "react-dom/client";
import SubscriptionList from "./SubscriptionList.tsx";

const domNode = document.getElementById("subscription_list");
if (domNode) {
  const root = createRoot(domNode);
  root.render(<SubscriptionList />);
} else {
  console.error("Failed to render the subscription list from React");
}
