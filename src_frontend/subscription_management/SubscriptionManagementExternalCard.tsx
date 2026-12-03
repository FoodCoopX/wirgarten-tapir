import React, { useState } from "react";
import { ButtonGroup, Card, Form } from "react-bootstrap";
import { SubscriptionManagementExternalPart } from "../api-client";
import TapirButton from "../components/TapirButton.tsx";
import TapirHelpButton from "../components/TapirHelpButton.tsx";
import MailCategoryCheckboxes from "../member_profile/mail_category/MailCategoryCheckboxes.tsx";

interface SubscriptionManagementExternalCardProps {
  external: SubscriptionManagementExternalPart;
  saving: boolean;
  extraMemberFirstName?: string;
  onSave: (
    firstName: string,
    categoriesRegisteredTo: { [key: string]: boolean },
  ) => void;
  onRemove: () => void;
}

const SubscriptionManagementExternalCard: React.FC<
  SubscriptionManagementExternalCardProps
> = ({ external, saving, extraMemberFirstName, onSave, onRemove }) => {
  const [firstName, setFirstName] = useState(external.firstName);
  const [categoriesRegisteredTo, setCategoriesRegisteredTo] = useState(
    external.categoriesRegisteredTo,
  );

  return (
    <Card>
      <Card.Header>
        <h5 className={"mb-0"}>Newsletter</h5>
      </Card.Header>
      <Card.Body className={"d-flex flex-column gap-2"}>
        <Form.Group controlId={"external_first_name"}>
          <Form.Label>Vorname</Form.Label>
          <Form.Control
            value={firstName}
            onChange={(event) => setFirstName(event.target.value)}
          />
        </Form.Group>
        <MailCategoryCheckboxes
          categories={external.categories}
          categoriesRegisteredTo={categoriesRegisteredTo}
          setCategoriesRegisteredTo={setCategoriesRegisteredTo}
          alwaysOnIsLocked={false}
        />
      </Card.Body>
      <Card.Footer>
        <span className={"d-flex flex-wrap justify-content-between gap-2"}>
          <ButtonGroup>
            <TapirButton
              variant={"outline-danger"}
              icon={"unsubscribe"}
              text={"Abmelden"}
              onClick={onRemove}
            />
            <TapirHelpButton
              variant={"outline-danger"}
              title={"Vom Newsletter abmelden"}
              text={
                <>
                  <p>
                    Wenn du dich abmeldest, bekommt diese Adresse keinen
                    Newsletter mehr
                    {extraMemberFirstName === undefined
                      ? " und wird von allen Mailing-Listen abgemeldet."
                      : "."}
                  </p>
                  {extraMemberFirstName !== undefined && (
                    <p>
                      Die Mails über {extraMemberFirstName} und die
                      Mailing-Listen bleiben bestehen. Um auch diese Mails nicht
                      mehr zu bekommen, melde dich zusätzlich über „Von allen
                      E-Mails abmelden“ ab.
                    </p>
                  )}
                  <p className={"mb-0"}>
                    Möchtest du später wieder den Newsletter bekommen, kannst du
                    dich über das Anmeldeformular für den Newsletter neu
                    anmelden. Du bekommst dann einen Bestätigungslink an diese
                    Adresse.
                  </p>
                </>
              }
            />
          </ButtonGroup>
          <TapirButton
            variant={"primary"}
            icon={"save"}
            text={"Speichern"}
            onClick={() => onSave(firstName, categoriesRegisteredTo)}
            loading={saving}
          />
        </span>
      </Card.Footer>
    </Card>
  );
};

export default SubscriptionManagementExternalCard;
