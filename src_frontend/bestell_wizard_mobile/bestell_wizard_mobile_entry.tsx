import { createRoot } from "react-dom/client";
import BestellWizardMobile from "./BestellWizardMobile.tsx";

const domNode = document.getElementById("bestell_wizard_mobile");
if (domNode) {
  const root = createRoot(domNode);
  root.render(
    <BestellWizardMobile
      combineShareSelection={domNode.dataset.combineShareSelection === "true"}
    />,
  );
} else {
  console.error("Failed to render bestell wizard mobile from React");
}
