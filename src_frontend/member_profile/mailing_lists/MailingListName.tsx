import React from "react";

interface MailingListNameProps {
  name: string;
  displayName: string;
  prefix?: string;
}

const MailingListName: React.FC<MailingListNameProps> = ({
  name,
  displayName,
  prefix = "",
}) => {
  const shownName = displayName.toLowerCase().startsWith(prefix.toLowerCase())
    ? displayName.slice(prefix.length)
    : displayName;

  return (
    <span>
      <span className={"fw-bold"}>{shownName}</span>
      <br />
      <span className={"text-muted small text-break"}>{name}</span>
    </span>
  );
};

export default MailingListName;
