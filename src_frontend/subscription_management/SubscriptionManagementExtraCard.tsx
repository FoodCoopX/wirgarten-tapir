import React, { useState } from "react";
import { ButtonGroup, Card } from "react-bootstrap";
import { SubscriptionManagementExtraPart } from "../api-client";
import TapirButton from "../components/TapirButton.tsx";
import TapirHelpButton from "../components/TapirHelpButton.tsx";
import MailCategoryCheckboxes from "../member_profile/mail_category/MailCategoryCheckboxes.tsx";

interface SubscriptionManagementExtraCardProps {
  extra: SubscriptionManagementExtraPart;
  saving: boolean;
  alsoExternal: boolean;
  onSave: (categoriesRegisteredTo: { [key: string]: boolean }) => void;
  onRemove: () => void;
}

const SubscriptionManagementExtraCard: React.FC<
  SubscriptionManagementExtraCardProps
> = ({ extra, saving, alsoExternal, onSave, onRemove }) => {
  const [categoriesRegisteredTo, setCategoriesRegisteredTo] = useState(
    extra.categoriesRegisteredTo,
  );

  return (
    <Card>
      <Card.Header>
        <h5 className={"mb-0"}>
          Zusätzliche Adresse von {extra.memberFirstName}
        </h5>
      </Card.Header>
      <Card.Body>
        <p>
          {extra.receivesDirectMails
            ? `Diese Adresse bekommt eine Kopie der persönlichen Mails an ${extra.memberFirstName}, und dazu die Mails der folgenden Kategorien.`
            : "Diese Adresse bekommt die Mails der folgenden Kategorien."}
        </p>
        <MailCategoryCheckboxes
          categories={extra.categories}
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
              icon={"person_remove"}
              text={"Von allen E-Mails abmelden"}
              onClick={onRemove}
            />
            <TapirHelpButton
              variant={"outline-danger"}
              title={"Von allen E-Mails abmelden"}
              text={
                <>
                  <p>
                    Diese Adresse ist als zusätzliche Adresse bei{" "}
                    {extra.memberFirstName} eingetragen. Wenn du dich abmeldest,
                    wird sie dort gelöscht. Sie bekommt dann keine Mails mehr
                    über {extra.memberFirstName}
                    {extra.receivesDirectMails &&
                      " (auch keine Kopien der persönlichen Mails)"}
                    {alsoExternal
                      ? "."
                      : " und wird von allen Mailing-Listen abgemeldet."}
                  </p>
                  {alsoExternal && (
                    <p>
                      Die Anmeldung unter „Newsletter“ und die Mailing-Listen
                      bleiben bestehen. Um auch diese Mails nicht mehr zu
                      bekommen, melde dich unter „Newsletter“ zusätzlich ab.
                    </p>
                  )}
                  <p className={"mb-0"}>
                    Möchtest du später wieder Mails bekommen, kann{" "}
                    {extra.memberFirstName} die Adresse im Mitgliederbereich neu
                    eintragen. Du bekommst dann einen Bestätigungslink an diese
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
            onClick={() => onSave(categoriesRegisteredTo)}
            loading={saving}
          />
        </span>
      </Card.Footer>
    </Card>
  );
};

export default SubscriptionManagementExtraCard;
