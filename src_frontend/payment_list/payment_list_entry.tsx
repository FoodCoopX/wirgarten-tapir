import { createRoot } from "react-dom/client";
import PaymentList from "./PaymentList.tsx";

const domNode = document.getElementById("payment_list");
if (domNode) {
  const root = createRoot(domNode);
  root.render(<PaymentList kind={domNode.dataset.kind ?? "payments"} />);
} else {
  console.error("Failed to render the payment list from React");
}
