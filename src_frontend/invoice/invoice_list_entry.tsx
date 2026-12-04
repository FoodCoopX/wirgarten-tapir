import { createRoot } from "react-dom/client";
import InvoiceTable from "./InvoiceTable.tsx";

const domNode = document.getElementById("invoice_list");
if (domNode) {
  const root = createRoot(domNode);
  root.render(<InvoiceTable />);
} else {
  console.error("Failed to render the invoice list from React");
}
