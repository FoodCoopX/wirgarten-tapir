import React from "react";
import { Form } from "react-bootstrap";

interface AssociationMembershipTypeSupportingMembershipFieldProps {
  checked: boolean;
  onChange: (checked: boolean) => void;
  otherSupportingMembershipTypeName?: string;
}

const AssociationMembershipTypeSupportingMembershipField: React.FC<
  AssociationMembershipTypeSupportingMembershipFieldProps
> = ({ checked, onChange, otherSupportingMembershipTypeName }) => {
  return (
    <Form.Group className={"mt-2"}>
      <Form.Check
        checked={checked}
        onChange={(event) => onChange(event.target.checked)}
        id={"is_supporting_membership"}
        label={"Ist Fördermitgliedschaft"}
        disabled={!checked && otherSupportingMembershipTypeName !== undefined}
      />
      <Form.Text>
        Fördermitglieder können keine Produktverträge abschließen. Der markierte
        Typ wird im Bestell-Wizard auf Seite 3 als Fördermitgliedschaft
        angezeigt und beim Vereinsbeitritt vorausgewählt. Er muss im
        Bestell-Wizard sichtbar sein, und es darf nur ein Typ markiert werden.
        Mindestens ein sichtbarer Typ muss unmarkiert bleiben.
        {otherSupportingMembershipTypeName && (
          <> Aktuell ist „{otherSupportingMembershipTypeName}“ markiert.</>
        )}
      </Form.Text>
    </Form.Group>
  );
};

export default AssociationMembershipTypeSupportingMembershipField;
