import React, { useEffect, useState } from "react";
import { Badge, Card, ListGroup, Spinner } from "react-bootstrap";
import {
  MailingListInvitation,
  MailingListSummary,
  MemberMailingListDataResponse,
} from "../../api-client";
import TapirButton from "../../components/TapirButton.tsx";
import TapirHelpButton from "../../components/TapirHelpButton.tsx";
import { ToastData } from "../../types/ToastData.ts";
import { handleRequestError } from "../../utils/handleRequestError.ts";
import { getDomain, getLocalPart } from "./groupMailingLists.ts";
import MailingListsModal from "./MailingListsModal.tsx";

interface MailingListsCardProps {
  addressLabel: string;
  loadSummary: () => Promise<MailingListSummary>;
  loadAllLists: () => Promise<MemberMailingListDataResponse>;
  subscribe: (listName: string) => Promise<unknown>;
  unsubscribe: (listName: string) => Promise<unknown>;
  acceptInvitation: (listName: string) => Promise<unknown>;
  rejectInvitation: (listName: string) => Promise<unknown>;
  setToastDatas: React.Dispatch<React.SetStateAction<ToastData[]>>;
}

const MailingListsCard: React.FC<MailingListsCardProps> = ({
  addressLabel,
  loadSummary,
  loadAllLists,
  subscribe,
  unsubscribe,
  acceptInvitation,
  rejectInvitation,
  setToastDatas,
}) => {
  const [summary, setSummary] = useState<MailingListSummary>();
  const [listLoading, setListLoading] = useState<string>();
  const [showModal, setShowModal] = useState(false);

  useEffect(() => {
    loadData();
  }, []);

  function loadData() {
    loadSummary()
      .then(setSummary)
      .catch((error) =>
        handleRequestError(
          error,
          "Fehler beim Laden der Mailing-Listen",
          setToastDatas,
        ),
      );
  }

  function onInvitationAction(
    invitation: MailingListInvitation,
    action: (listName: string) => Promise<unknown>,
    errorMessage: string,
  ) {
    setListLoading(invitation.name);
    action(invitation.name)
      .then(loadData)
      .catch((error) => handleRequestError(error, errorMessage, setToastDatas))
      .finally(() => setListLoading(undefined));
  }

  function onModalHide(changed: boolean) {
    setShowModal(false);
    if (changed) {
      loadData();
    }
  }

  function buildHelpText() {
    return (
      <>
        <p>
          Über eine Mailing-Liste kannst du dich per E-Mail mit anderen
          Mitgliedern austauschen: Eine E-Mail an die Adresse der Liste wird an
          alle weitergeleitet, die an der Liste teilnehmen.
        </p>
        <p>
          Hier siehst du die Listen, bei denen du angemeldet oder zu denen du
          eingeladen bist. Alle anderen Listen findest du unter „Listen
          verwalten“.
        </p>
        <ul>
          <li>
            <em>Angemeldet</em> – du nimmst teil und bekommst die E-Mails der
            Liste. <em>Eingeladen</em> – du wurdest eingeladen und nimmst erst
            teil, wenn du die Einladung annimmst.
          </li>
          <li>
            Unter „Listen verwalten“ meldest du dich mit dem Schalter bei einer
            Liste an oder ab, und zwar mit {addressLabel}. Du musst nichts
            weiter bestätigen und bekommst auch keine Bestätigungs-E-Mail.
          </li>
          <li>
            Um an alle zu schreiben, schickst du aus deinem E-Mail-Programm eine
            E-Mail an die Adresse der Liste. Nutze dafür {addressLabel} als
            Absender.
          </li>
          <li>
            Bei manchen Listen werden E-Mails nicht sofort weitergeleitet,
            sondern erst, nachdem Admins sie freigegeben haben. Das steht dann
            bei der Liste.
          </li>
        </ul>
      </>
    );
  }
  function buildInvitationHelpText(invitation: MailingListInvitation) {
    return (
      <>
        <p>
          Du bist zu dieser Liste eingeladen. Du kannst die Einladung annehmen
          oder ablehnen.
        </p>
        {!invitation.advertised && (
          <p>
            Wenn du die Einladung ablehnst, kannst du dich nicht mehr für die
            Liste anmelden. Es müsste ein Administrator dich wieder einladen.
          </p>
        )}
      </>
    );
  }

  function buildInvitation(invitation: MailingListInvitation) {
    return (
      <ListGroup.Item
        key={invitation.name}
        className={
          "d-flex flex-wrap justify-content-between align-items-center gap-2"
        }
      >
        <span className={"d-flex gap-2 align-items-center text-break"}>
          <span title={invitation.name}>{getLocalPart(invitation.name)}</span>
          <Badge bg={"warning"} text={"dark"}>
            Eingeladen
          </Badge>
          <TapirHelpButton
            buttonSize={"sm"}
            text={buildInvitationHelpText(invitation)}
          />
        </span>
        <span className={"d-flex flex-wrap gap-2"}>
          {!summary?.belongsToFormerMember && (
            <TapirButton
              size={"sm"}
              variant={"primary"}
              icon={"mark_email_read"}
              text={"Annehmen"}
              onClick={() =>
                onInvitationAction(
                  invitation,
                  acceptInvitation,
                  "Fehler bei der Bestätigung der Einladung zu einer Liste",
                )
              }
              loading={listLoading === invitation.name}
            />
          )}
          <TapirButton
            size={"sm"}
            variant={"outline-primary"}
            icon={"unsubscribe"}
            text={"Ablehnen"}
            onClick={() =>
              onInvitationAction(
                invitation,
                rejectInvitation,
                "Fehler beim Ablehnen der Einladung zu einer Liste",
              )
            }
            disabled={listLoading === invitation.name}
          />
        </span>
      </ListGroup.Item>
    );
  }

  function buildSubscribedList(listName: string) {
    return (
      <ListGroup.Item
        key={listName}
        className={"d-flex justify-content-between align-items-center gap-2"}
      >
        <span className={"text-break"} title={listName}>
          {getLocalPart(listName)}
        </span>
        <Badge bg={"success"}>Angemeldet</Badge>
      </ListGroup.Item>
    );
  }

  function buildBody(summary: MailingListSummary) {
    if (summary.nbAvailableLists === 0) {
      return <Card.Body>Es gibt zur Zeit keine Mailing-Listen.</Card.Body>;
    }

    const domain = getDomain([
      ...summary.invitations.map((invitation) => invitation.name),
      ...summary.subscribedLists,
    ]);

    return (
      <>
        <ListGroup variant={"flush"}>
          {summary.belongsToFormerMember && (
            <ListGroup.Item variant={"warning"}>
              Diese Adresse gehört zu einem ehemaligen Mitglied. Sie kann sich
              von Listen abmelden, aber keiner Liste mehr beitreten.
            </ListGroup.Item>
          )}
          <ListGroup.Item>
            Du bist in {summary.subscribedLists.length} von{" "}
            {summary.nbAvailableLists} Listen angemeldet.
            {domain && (
              <div className={"text-muted small"}>
                Alle Adressen enden auf @{domain}
              </div>
            )}
          </ListGroup.Item>
          {summary.invitations.map(buildInvitation)}
          {summary.subscribedLists.map(buildSubscribedList)}
        </ListGroup>
        <Card.Footer className={"d-flex justify-content-end"}>
          <TapirButton
            variant={"outline-primary"}
            icon={"list"}
            text={`Listen verwalten (${summary.nbAvailableLists})`}
            onClick={() => setShowModal(true)}
          />
        </Card.Footer>
      </>
    );
  }

  return (
    <>
      <Card>
        <Card.Header>
          <span
            className={
              "d-flex flex-row justify-content-between align-items-center"
            }
          >
            <h5 className={"mb-0"}>Mailing-Listen</h5>
            <TapirHelpButton text={buildHelpText()} width={"600px"} />
          </span>
        </Card.Header>
        {summary === undefined ? (
          <Card.Body>
            <Spinner />
          </Card.Body>
        ) : (
          buildBody(summary)
        )}
      </Card>
      <MailingListsModal
        show={showModal}
        onHide={onModalHide}
        loadAllLists={loadAllLists}
        subscribe={subscribe}
        unsubscribe={unsubscribe}
        acceptInvitation={acceptInvitation}
        rejectInvitation={rejectInvitation}
        setToastDatas={setToastDatas}
      />
    </>
  );
};

export default MailingListsCard;
