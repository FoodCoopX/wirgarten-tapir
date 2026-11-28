import { createRoot } from "react-dom/client";
import MemberImportPage from "./MemberImportPage";

const node = document.getElementById("member_import");
if (node) {
  createRoot(node).render(
    <MemberImportPage templateUrl={node.dataset.templateUrl!} />,
  );
}
