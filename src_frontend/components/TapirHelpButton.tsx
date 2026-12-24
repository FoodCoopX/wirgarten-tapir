import React, { ReactNode } from "react";
import { OverlayTrigger, Popover } from "react-bootstrap";
import TapirButton from "./TapirButton.tsx";

interface TapirHelpButtonProps {
  title?: string;
  text: ReactNode;
  buttonSize?: "sm" | "lg";
  width?: string;
  icon?: string;
  variant?: string;
}

const TapirHelpButton: React.FC<TapirHelpButtonProps> = ({
  title,
  text,
  buttonSize,
  width,
  icon,
  variant,
}) => {
  function buildTooltip() {
    return (
      <Popover
        id="popover-basic"
        style={{ maxWidth: `min(${width ?? "500px"}, calc(100vw - 2rem))` }}
      >
        <Popover.Header as="h3">{title ?? "Erklärung"}</Popover.Header>
        <Popover.Body
          style={{ maxHeight: "calc(50dvh - 5rem)", overflowY: "auto" }}
        >
          {text}
        </Popover.Body>
      </Popover>
    );
  }

  return (
    <OverlayTrigger
      overlay={buildTooltip()}
      trigger={"click"}
      placement={"bottom"}
      flip={true}
      rootClose={true}
    >
      <TapirButton
        variant={variant ?? "outline-secondary"}
        icon={icon ?? "help"}
        size={buttonSize}
      />
    </OverlayTrigger>
  );
};

export default TapirHelpButton;
