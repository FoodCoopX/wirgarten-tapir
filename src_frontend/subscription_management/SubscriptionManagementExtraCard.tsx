import React from "react";
import { ButtonGroup, Card } from "react-bootstrap";
import { SubscriptionManagementExtraPart } from "../api-client";
import TapirButton from "../components/TapirButton.tsx";
import TapirHelpButton from "../components/TapirHelpButton.tsx";

interface SubscriptionManagementExtraCardProps {
  extra: SubscriptionManagementExtraPart;
  alsoExternal: boolean;
  onRemove: () => void;
}

const SubscriptionManagementExtraCard: React.FC<
  SubscriptionManagementExtraCardProps
> = ({ extra, alsoExternal, onRemove }) => {
  return (
    <Card>
      <Card.Header>
        <h5 className={"mb-0"}>
          Zusätzliche E-Mail-Adresse von {extra.memberFirstName}
        </h5>
      </Card.Header>
      <Card.Body>
        <p>
          <span>
            Diese Adresse ist als zusätzliche E-Mail-Adresse von{" "}
            {extra.memberFirstName} eingetragen.
          </span>
          {extra.receivesDirectMails && (
            <span>
              {" "}
              Sie bekommt eine Kopie der persönlichen Mails an{" "}
              {extra.memberFirstName}
            </span>
          )}
        </p>
      </Card.Body>
      <Card.Footer>
        <span className={"d-flex flex-wrap justify-content-end gap-2"}>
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
                    Diese Adresse ist als zusätzliche E-Mail-Adresse bei{" "}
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
        </span>
      </Card.Footer>
    </Card>
  );
};

export default SubscriptionManagementExtraCard;
