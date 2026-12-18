import { createRoot } from "react-dom/client";
import InvoiceAdminList from "./InvoiceAdminList.tsx";

const domNode = document.getElementById("invoice_admin_list");
if (domNode) {
  const root = createRoot(domNode);
  root.render(<InvoiceAdminList preset={domNode.dataset.preset ?? ""} />);
} else {
  console.error("Failed to render the invoice admin list from React");
}
