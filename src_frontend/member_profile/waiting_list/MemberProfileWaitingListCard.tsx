import "dayjs/locale/de";
import React, { useEffect, useState } from "react";
import { Card, Col, Row, Spinner } from "react-bootstrap";
import { WaitingListApi, WaitingListEntryDetails } from "../../api-client";
import TapirHelpButton from "../../components/TapirHelpButton.tsx";
import { useApi } from "../../hooks/useApi.ts";
import { handleRequestError } from "../../utils/handleRequestError.ts";

interface MemberProfileWaitingListCardProps {
  memberId: string;
  contactEmail: string;
  pickupLocationLabel: string;
  adminVersion: boolean;
}

const MemberProfileWaitingListCard: React.FC<
  MemberProfileWaitingListCardProps
> = ({ memberId, contactEmail, pickupLocationLabel, adminVersion }) => {
  const [waitingListEntry, setWaitingListEntry] =
    useState<WaitingListEntryDetails>();
  const [loading, setLoading] = useState(true);
  const api = useApi(WaitingListApi);

  useEffect(() => {
    setLoading(true);
    api
      .waitingListApiMemberWaitingListEntryDetailsRetrieve({
        memberId: memberId,
      })
      .then((result) => {
        setWaitingListEntry(result.entry);
      })
      .catch((error) => {
        handleRequestError(error, "Fehler beim Laden des Wartelisteneintrags.");
      })
      .finally(() => setLoading(false));
  }, [memberId]);

  function buildHelpText() {
    if (adminVersion) {
      return (
        <>
          <p>
            Das Mitglied rückt nicht automatisch nach. Unter „Mitglieder“ {">"}{" "}
            „Warteliste“ kannst du den Eintrag öffnen und im Reiter „Link“ die
            Mail zum Bestätigen schicken.
          </p>
          <p className={"mb-0"}>
            Erst wenn das Mitglied dort bestätigt, wird die Bestellung oder der
            Wechsel übernommen. Auch die Wünsche kannst du in dem Eintrag
            ändern.
          </p>
        </>
      );
    }

    return (
      <>
        <p>
          Sobald freie Kapazitäten vorliegen, schickt dir die Verwaltung einen
          Link.
        </p>
        <p className={"mb-0"}>
          Erst wenn du dort bestätigst, wird deine Bestellung oder dein Wechsel
          übernommen. Bis dahin bleibt alles, wie es ist.
        </p>
      </>
    );
  }

  function buildContent() {
    if (loading)
      return (
        <Card>
          <Card.Header>
            <h5 className={"mb-0"}>Wartelisteneintrag</h5>
          </Card.Header>
          <Card.Body>
            <Spinner />
          </Card.Body>
        </Card>
      );

    if (waitingListEntry === undefined) return null;

    return (
      <Card>
        <Card.Header>
          <span
            className={
              "d-flex flex-row justify-content-between align-items-center"
            }
          >
            <h5 className={"mb-0"}>Wartelisteneintrag</h5>
            <TapirHelpButton text={buildHelpText()} />
          </span>
        </Card.Header>
        <Card.Body>
          <Row>
            <p>Du stehst mit folgenden Wünschen auf der Warteliste:</p>
          </Row>
          <Row>
            {waitingListEntry.pickupLocationWishes &&
              waitingListEntry.pickupLocationWishes.length > 0 && (
                <Col>
                  {pickupLocationLabel}-Wünsche
                  <ol>
                    {waitingListEntry.pickupLocationWishes
                      .sort((w1, w2) => w1.priority - w2.priority)
                      .map((wish) => (
                        <li key={wish.id!}>{wish.pickupLocation.name}</li>
                      ))}
                  </ol>
                </Col>
              )}
            {waitingListEntry.productWishes &&
              waitingListEntry.productWishes.length > 0 && (
                <Col>
                  Produktwünsche
                  <ul>
                    {waitingListEntry.productWishes.map((wish) => (
                      <li key={wish.id}>
                        {wish.product.name} {"×"} {wish.quantity}
                      </li>
                    ))}
                  </ul>
                </Col>
              )}
          </Row>
          {waitingListEntry.numberOfCoopShares > 0 && (
            <Row>
              {waitingListEntry.numberOfCoopShares}{" "}
              {waitingListEntry.numberOfCoopShares === 1
                ? "Genossenschaftsanteil"
                : "Genossenschaftsanteile"}
            </Row>
          )}
          <Row>
            <p>
              Möchtest du deine Wartelisteneinträge verändern, dann wende dich
              bitte an die Verwaltung (
              <a href={"mailto:" + contactEmail}>{contactEmail}</a>).
            </p>
          </Row>
        </Card.Body>
      </Card>
    );
  }
  return buildContent();
};

export default MemberProfileWaitingListCard;
