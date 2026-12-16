import { InformationCircleIcon } from "@heroicons/react/24/outline";
import React, { ReactNode } from "react";
import { ButtonGroup, OverlayTrigger, Popover } from "react-bootstrap";
import { ButtonVariant } from "react-bootstrap/types";
import TapirButton from "./TapirButton";

interface TapirHelpButtonProps {
  title?: string;
  text: ReactNode;
  buttonSize?: "sm" | "lg";
  width?: string;
  variant?: ButtonVariant;
}

const TapirHelpButton: React.FC<TapirHelpButtonProps> = ({
  title,
  text,
  buttonSize,
  width,
  variant,
}) => {
  function buildTooltip() {
    return (
      <Popover id="popover-basic" style={{ maxWidth: width ?? "500px" }}>
        <Popover.Header as="h3">{title ?? "Erklärung"}</Popover.Header>
        <Popover.Body>{text}</Popover.Body>
      </Popover>
    );
  }

  return (
    <OverlayTrigger
      overlay={buildTooltip()}
      trigger={"click"}
      placement={"bottom"}
      rootClose={true}
    >
      <ButtonGroup>
        <TapirButton
          variant={variant ?? "outline-secondary"}
          icon={InformationCircleIcon}
          size={buttonSize}
        />
      </ButtonGroup>
    </OverlayTrigger>
  );
};

export default TapirHelpButton;
