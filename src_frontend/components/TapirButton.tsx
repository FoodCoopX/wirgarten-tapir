import React, { ReactNode, Ref, useEffect, useRef } from "react";
import { Button, Spinner } from "react-bootstrap";

interface TapirButtonProps {
  variant: string;
  text?: ReactNode;
  icon?: string;
  onClick?: React.MouseEventHandler<HTMLButtonElement>;
  disabled?: boolean;
  size?: "sm" | "lg";
  style?: React.CSSProperties;
  loading?: boolean;
  type?: "submit" | "reset" | "button";
  fontSize?: number;
  tooltip?: string;
  tootlipPosition?: "top" | "bottom" | "left" | "right";
  iconPosition?: "left" | "right";
  rotateIcon?: string;
  className?: string;
  href?: string;
  ref?: Ref<HTMLButtonElement>;
}

const TapirButton: React.FC<TapirButtonProps> = (props) => {
  const buttonRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    const element = buttonRef.current;
    if (!element || !props.tooltip || !window.bootstrap?.Tooltip) {
      return;
    }

    const existingTooltip = window.bootstrap.Tooltip.getInstance(element);
    existingTooltip?.dispose();

    const tooltip = new window.bootstrap.Tooltip(element);
    return () => {
      tooltip.dispose();
    };
  }, [props.tooltip]);

  function textContent() {
    return props.loading ? "Laden..." : props.text;
  }

  function fontSize() {
    if (props.fontSize) {
      return props.fontSize + "px";
    }

    if (props.size === "sm") {
      return "16px";
    }

    return "";
  }

  function buildIcon() {
    if (!props.icon) return;

    if (props.loading) {
      return <Spinner size="sm" />;
    }

    return (
      <span
        className={"material-icons"}
        style={{
          fontSize: fontSize(),
          transform: props.rotateIcon
            ? "rotate(" + props.rotateIcon + "deg)"
            : "",
        }}
      >
        {props.icon}
      </span>
    );
  }

  return (
    <Button
      variant={props.variant ?? "undefined"}
      style={{
        display: "flex",
        alignItems: "center",
        gap: "6px",
        ...props.style,
      }}
      size={props.size}
      href={props.href}
      onClick={props.onClick}
      disabled={props.href ? undefined : props.disabled || props.loading}
      type={props.href ? undefined : (props.type ?? "button")}
      title={props.tooltip}
      data-bs-placement={props.tootlipPosition}
      className={props.className}
      ref={(node) => {
        buttonRef.current = node;
        if (typeof props.ref === "function") {
          props.ref(node);
        } else if (props.ref) {
          props.ref.current = node;
        }
      }}
      data-bs-toggle={"tooltip"}
    >
      {(props.iconPosition === "left" || !props.iconPosition) && buildIcon()}
      {props.text &&
        (props.size == "sm" ? (
          <span>{textContent()}</span>
        ) : (
          <h5 className={"mb-0"}>{textContent()}</h5>
        ))}
      {props.iconPosition === "right" && buildIcon()}
    </Button>
  );
};

export default TapirButton;
