import { createRoot } from "react-dom/client";
import TapirHelpButton from "./TapirHelpButton.tsx";

/**
 * Turns server rendered placeholders into the React help button.
 *
 * A Django page that is not itself a React island marks its "?" with
 * `<span class="tapir-help-button" data-help-text="…">` and calls this once on load. The
 * explanation comes from the view and keeps its line breaks.
 */
export function mountHelpButtons() {
  const elements = document.querySelectorAll<HTMLElement>(".tapir-help-button");
  for (const element of elements) {
    const root = createRoot(element);
    root.render(
      <TapirHelpButton
        title={element.dataset.title}
        buttonSize={"sm"}
        icon={"help_outline"}
        text={
          <span style={{ whiteSpace: "pre-line" }}>
            {element.dataset.helpText}
          </span>
        }
      />,
    );
  }
}
