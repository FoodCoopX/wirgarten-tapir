import React, { useEffect, useState } from "react";
import { Card, Col, Row, Spinner } from "react-bootstrap";
import { CoreApi, MailingListAdmin } from "../api-client";
import TapirButton from "../components/TapirButton.tsx";
import TapirHelpButton from "../components/TapirHelpButton.tsx";
import TapirToastContainer from "../components/TapirToastContainer.tsx";
import { useApi } from "../hooks/useApi.ts";
import { ToastData } from "../types/ToastData.ts";
import { handleRequestError } from "../utils/handleRequestError.ts";
import MailingListCreateModal from "./MailingListCreateModal.tsx";
import MailingListTable from "./MailingListTable.tsx";
import MailingListTemplatesModal from "./MailingListTemplatesModal.tsx";

const MailingListCard: React.FC = () => {
  const api = useApi(CoreApi);
  const [mailingListsLoading, setMailingListsLoading] = useState(true);
  const [mailingLists, setMailingLists] = useState<MailingListAdmin[]>([]);
  const [toastDatas, setToastDatas] = useState<ToastData[]>([]);
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [showTemplatesModal, setShowTemplatesModal] = useState(false);

  useEffect(() => {
    loadData();
  }, []);

  function loadData() {
    setMailingListsLoading(true);

    api
      .coreApiMailingListListList()
      .then(setMailingLists)
      .catch((error) =>
        handleRequestError(
          error,
          "Fehler beim Laden der Mailing-Listen",
          setToastDatas,
        ),
      )
      .finally(() => setMailingListsLoading(false));
  }

  function buildHelpText() {
    return (
      <>
        <p>
          Über eine Mailing-Liste können sich Mitglieder per E-Mail austauschen:
          Eine E-Mail an die Adresse der Liste wird an alle Empfänger:innen der
          Liste weitergeleitet.
        </p>
        <p>
          Hier in Tapir legst du fest, wie eine Liste heißt, wie sie beschrieben
          ist, ob sich Mitglieder selbst ein- und austragen können und siehst,
          wer die Empfänger:innen sind. Die Beschreibung sehen auch die
          Mitglieder. Schreib dort am besten hinein, wofür die Liste gedacht
          ist.
        </p>
        <p>
          Alles Weitere stellst du nicht in Tapir ein, sondern FoodCoopX richtet
          es für euch ein: unter welcher Adresse eure Listen laufen (unter der
          Domain von FoodCoopX oder unter eurer eigenen), ob E-Mails von
          Außenstehenden abgelehnt oder erst nach Freigabe weitergeleitet werden
          und ob es ein Archiv gibt.
        </p>
        <p>Was die Spalten bedeuten:</p>
        <ul>
          <li>
            <strong>Name</strong>: die E-Mail-Adresse der Liste.
          </li>
          <li>
            <strong>Mitglieder können sich selber ein- und austragen</strong>:
            Bei <em>Ja</em> sehen alle Mitglieder die Liste in ihrem
            Mitgliederbereich und können sich dort an- und abmelden. Bei{" "}
            <em>Nein</em> sehen nur eingeladene und bereits angemeldete
            Mitglieder die Liste.
          </li>
          <li>
            <strong>Moderiert</strong>: Bei <em>Ja</em> werden E-Mails von
            Empfänger:innen der Liste zurückgehalten und erst an alle
            weitergeleitet, nachdem Admins sie freigegeben haben. Bei{" "}
            <em>Nein</em> werden E-Mails von Empfänger:innen sofort an alle
            weitergeleitet.
          </li>
          <li>
            <strong>Empfänger</strong>: Anzahl der Empfänger:innen,
            einschließlich der Einladungen, die noch nicht angenommen wurden.
            Mit einem Klick darauf kannst du die Empfänger:innen verwalten.
          </li>
          <li>
            <strong>Mails zur Freigabe</strong>: Anzahl der E-Mails, die
            zurückgehalten werden und darauf warten, von Admins freigegeben oder
            abgelehnt zu werden. Mit einem Klick darauf kannst du sie freigeben,
            ablehnen oder verwerfen.
          </li>
        </ul>
        <p>
          Über die Buttons rechts kannst du die Liste bearbeiten oder sie
          löschen.
        </p>
        <p>
          Empfänger:innen, die du hinzufügst, werden zunächst nur eingeladen.
          Sie nehmen erst teil, wenn sie die Einladung angenommen haben.
          Mitglieder können das in ihrem Mitgliederbereich tun.
        </p>
      </>
    );
  }

  return (
    <>
      <Row className={"mt-2"}>
        <Col>
          <Card>
            <Card.Header>
              <div
                className={
                  "d-flex flex-row justify-content-between align-items-center"
                }
              >
                <Card.Title className={"mb-0"}>Mailing-Listen</Card.Title>
                <span className={"d-flex gap-2"}>
                  <TapirHelpButton text={buildHelpText()} width={"600px"} />
                  <TapirButton
                    icon={"description"}
                    text={"Vorlagen"}
                    variant={"outline-secondary"}
                    onClick={() => setShowTemplatesModal(true)}
                  />
                  <TapirButton
                    icon={"add"}
                    text={"Mailing-List erzeugen"}
                    variant={"outline-primary"}
                    onClick={() => setShowCreateModal(true)}
                  />
                </span>
              </div>
            </Card.Header>
            <Card.Body>
              {mailingListsLoading ? (
                <Spinner />
              ) : (
                <MailingListTable
                  mailingLists={mailingLists}
                  setMailingLists={setMailingLists}
                  setToastDatas={setToastDatas}
                  loadData={loadData}
                />
              )}
            </Card.Body>
          </Card>
        </Col>
      </Row>
      <MailingListCreateModal
        show={showCreateModal}
        onHide={() => setShowCreateModal(false)}
        loadData={loadData}
        setToastDatas={setToastDatas}
      />
      <MailingListTemplatesModal
        show={showTemplatesModal}
        onHide={() => setShowTemplatesModal(false)}
        setToastDatas={setToastDatas}
      />
      <TapirToastContainer
        toastDatas={toastDatas}
        setToastDatas={setToastDatas}
      />
    </>
  );
};

export default MailingListCard;
