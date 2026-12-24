import "dayjs/locale/de";
import React, { useEffect, useState } from "react";
import { Card, Spinner } from "react-bootstrap";
import { type AssociationMembership, AssociationsApi } from "../../api-client";
import TapirButton from "../../components/TapirButton.tsx";
import TapirHelpButton from "../../components/TapirHelpButton.tsx";
import TapirToastContainer from "../../components/TapirToastContainer.tsx";
import { useApi } from "../../hooks/useApi.ts";
import { ToastData } from "../../types/ToastData.ts";
import { handleRequestError } from "../../utils/handleRequestError.ts";
import { AssociationDeposit } from "./AssociationDeposit";
import { getCurrentMembership } from "./getCurrentMembership.tsx";
import { getFutureMemberships } from "./getFutureMemberships.tsx";
import { getPastMemberships } from "./getPastMemberships.tsx";

interface AssociationMembershipCardProps {
  memberId: string;
  adminVersion: boolean;
}

const AssociationMembershipCard: React.FC<AssociationMembershipCardProps> = ({
  memberId,
  adminVersion,
}) => {
  const api = useApi(AssociationsApi);
  const [loading, setLoading] = useState(true);
  const [toastDatas, setToastDatas] = useState<ToastData[]>([]);
  const [memberships, setMemberships] = useState<AssociationMembership[]>([]);
  const [orderWizardUrl, setOrderWizardUrl] = useState<string>();
  const [contactEmail, setContactEmail] = useState("");
  const [depositsEnabled, setDepositsEnabled] = useState(false);

  useEffect(() => {
    loadData();
  }, [memberId]);

  function loadData() {
    setLoading(true);

    api
      .associationsApiMemberAssociationMembershipsRetrieve({
        memberId: memberId,
      })
      .then((response) => {
        setMemberships(response.memberships);
        setOrderWizardUrl(response.orderWizardUrl ?? undefined);
        setContactEmail(response.contactEmail);
        setDepositsEnabled(response.depositsEnabled);
      })
      .catch((error) =>
        handleRequestError(
          error,
          "Fehler beim Laden der Vereinsmitgliedschaften",
          setToastDatas,
        ),
      )
      .finally(() => setLoading(false));
  }

  function buildHelpText() {
    if (adminVersion) {
      return (
        <>
          <p>
            Das Mitglied kann seine Vereinsmitgliedschaft nicht selbst kündigen.
            Das machst du in der Mitgliederliste: Wähle das Mitglied aus und
            klicke oben auf „Vereinsmitgliedschaft kündigen“.
          </p>
          <p className={orderWizardUrl ? undefined : "mb-0"}>
            Die Verträge des Mitglieds laufen dadurch weiter.
          </p>
          {orderWizardUrl && (
            <p className={"mb-0"}>
              Den Typ der Mitgliedschaft kann das Mitglied mit „+“ selbst
              wechseln.
            </p>
          )}
        </>
      );
    }

    return (
      <>
        <p className={orderWizardUrl ? undefined : "mb-0"}>
          Deine Vereinsmitgliedschaft kannst du nicht selbst kündigen. Wenn du
          kündigen möchtest, wende dich bitte an die Verwaltung (
          <a href={`mailto:${contactEmail}`}>{contactEmail}</a>).
        </p>
        {orderWizardUrl && (
          <p className={"mb-0"}>
            Den Typ deiner Mitgliedschaft kannst du mit „+“ selbst wechseln.
          </p>
        )}
      </>
    );
  }

  return (
    <>
      <Card>
        <Card.Header>
          <div className={"d-flex justify-content-between align-items-center"}>
            <Card.Title className={"mb-0"}>Vereinsmitgliedschaft</Card.Title>
            <TapirHelpButton title={"Kündigung"} text={buildHelpText()} />
          </div>
        </Card.Header>
        <Card.Body>
          {loading ? (
            <Spinner />
          ) : (
            <>
              {memberships.length === 0 ? (
                "Keine Mitgliedschaft"
              ) : (
                <>
                  {getCurrentMembership(memberships)}
                  {getFutureMemberships(memberships)}
                  {getPastMemberships(memberships)}
                </>
              )}
            </>
          )}
          {depositsEnabled && (
            <AssociationDeposit
              memberId={memberId}
              setToastDatas={setToastDatas}
            />
          )}
        </Card.Body>
        {orderWizardUrl && (
          <Card.Footer>
            <div className={"d-flex justify-content-end"}>
              <TapirButton
                variant={"outline-primary"}
                icon={"add"}
                onClick={() => location.assign(orderWizardUrl)}
              />
            </div>
          </Card.Footer>
        )}
      </Card>
      <TapirToastContainer
        toastDatas={toastDatas}
        setToastDatas={setToastDatas}
      />
    </>
  );
};

export default AssociationMembershipCard;
