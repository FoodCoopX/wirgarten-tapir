import "dayjs/locale/de";
import React, { useEffect, useState } from "react";
import { Card, Form, InputGroup, Modal, Spinner } from "react-bootstrap";
import {
  SolidarityContribution,
  SolidarityContributionApi,
} from "../../api-client";
import TapirButton from "../../components/TapirButton.tsx";
import TapirHelpButton from "../../components/TapirHelpButton.tsx";
import { useApi } from "../../hooks/useApi.ts";
import { toApiDate } from "../../utils/apiDate.ts";
import { formatCurrency } from "../../utils/formatCurrency.ts";
import { formatDateNumeric } from "../../utils/formatDateNumeric.ts";
import { handleRequestError } from "../../utils/handleRequestError.ts";

interface MemberProfileSolidarityContributionCardProps {
  memberId: string;
  contactEmail: string;
  adminVersion: boolean;
  membersCanChangeContribution: boolean;
}

const MemberProfileSolidarityContributionCard: React.FC<
  MemberProfileSolidarityContributionCardProps
> = ({
  memberId,
  contactEmail,
  adminVersion,
  membersCanChangeContribution,
}) => {
  const api = useApi(SolidarityContributionApi);
  const [loading, setLoading] = useState(true);
  const [solidarityContributions, setSolidarityContributions] = useState<
    SolidarityContribution[]
  >([]);
  const [modalOpen, setModalOpen] = useState(false);
  const [newContributionAsString, setNewContributionAsString] = useState("0");
  const [showValidation, setShowValidation] = useState(false);
  const [changeValidFrom, setChangeValidFrom] = useState(toApiDate(new Date()));
  const [alternativeChangeValidFrom, setAlternativeChangeValidFrom] = useState<
    string | null
  >(null);
  const [userCanSetLowerValue, setUserCanSetLowerValue] = useState(false);
  const [userCanUpdateContribution, setUserCanUpdateContribution] =
    useState(false);
  const [startContributionNow, setStartContributionNow] = useState(false);

  useEffect(() => {
    setLoading(true);

    api
      .solidarityContributionApiMemberSolidarityContributionsRetrieve({
        memberId: memberId,
      })
      .then((response) => {
        setSolidarityContributions(response.contributions);
        setChangeValidFrom(response.changeValidFrom);
        setAlternativeChangeValidFrom(response.alternativeChangeValidFrom);
        setUserCanSetLowerValue(response.userCanSetLowerValue);
        setUserCanUpdateContribution(response.userCanUpdateContribution);
      })
      .catch((error) => {
        handleRequestError(error, "Fehler beim Laden des Solidarbeitrags.");
      })
      .finally(() => setLoading(false));
  }, [memberId]);

  useEffect(() => {
    const current = getCurrentContribution();
    if (current) {
      setNewContributionAsString(current.amount);
    } else if (solidarityContributions.length > 0) {
      setNewContributionAsString(solidarityContributions.at(-1)!.amount);
    } else {
      setNewContributionAsString("0");
    }
  }, [solidarityContributions]);

  useEffect(() => {
    setShowValidation(false);
  }, [modalOpen]);

  function onConfirm() {
    setShowValidation(true);

    if (!newValueIsValid()) {
      return;
    }

    setLoading(true);

    api
      .solidarityContributionApiUpdateMemberContributionCreate({
        updateMemberSolidarityContributionRequestRequest: {
          memberId: memberId,
          amount: Number.parseFloat(newContributionAsString),
          startContributionNow:
            !shouldAskIfStartsNowOrLater() || startContributionNow,
        },
      })
      .then((result) => {
        if (result.updated) {
          setModalOpen(false);
        } else {
          alert(result.error);
        }
        setSolidarityContributions(result.contributions);
      })
      .catch((error) => {
        handleRequestError(error, "Fehler beim Speichern des Solidarbeitrags.");
      })
      .finally(() => setLoading(false));
  }

  function shouldShowWarningLowerValue() {
    if (userCanSetLowerValue) {
      return false;
    }

    const newContributionAsFloat = Number.parseFloat(newContributionAsString);
    if (Number.isNaN(newContributionAsFloat)) {
      return false;
    }

    let currentContributionAsFloat = 0;
    const current = getCurrentContribution();
    if (current) {
      currentContributionAsFloat = Number.parseFloat(current.amount);
    }

    return newContributionAsFloat < currentContributionAsFloat;
  }

  function getCurrentContribution() {
    for (const contribution of solidarityContributions) {
      const today = toApiDate(new Date());
      if (contribution.startDate <= today && today <= contribution.endDate) {
        return contribution;
      }
    }
  }

  function buildCurrentContribution() {
    const contribution = getCurrentContribution();
    const amount = contribution
      ? formatCurrency(Number.parseFloat(contribution.amount)) + " pro Monat"
      : "Kein Beitrag";

    return "Aktueller Beitrag: " + amount;
  }

  function buildFutureContributions() {
    const today = toApiDate(new Date());
    const futureContributions = solidarityContributions.filter(
      (contribution) => contribution.startDate > today,
    );

    if (futureContributions.length === 0) {
      const currentContribution = getCurrentContribution();
      if (currentContribution?.cancellationTs) {
        return (
          <>
            <br />
            <span>
              Ab dem {formatDateNumeric(currentContribution.endDate)}:{" "}
              {formatCurrency(0)} pro Monat
            </span>
          </>
        );
      }
      return;
    }

    return futureContributions.map((contribution) => (
      <span key={contribution.id}>
        <br />
        <span>
          Ab dem {formatDateNumeric(contribution.startDate)}:{" "}
          {formatCurrency(Number.parseFloat(contribution.amount))} pro Monat
        </span>
      </span>
    ));
  }

  function newValueIsValid() {
    const newContributionAsFloat = Number.parseFloat(newContributionAsString);
    if (Number.isNaN(newContributionAsFloat)) {
      return false;
    }

    return !shouldShowWarningLowerValue();
  }

  function shouldAskIfStartsNowOrLater() {
    return alternativeChangeValidFrom !== null;
  }

  function getValidFromDate() {
    if (!shouldAskIfStartsNowOrLater()) {
      return changeValidFrom;
    }

    return startContributionNow ? changeValidFrom : alternativeChangeValidFrom;
  }

  function buildHelpText() {
    return (
      <>
        <p>Der Solidarbeitrag ist ein Monatsbetrag, kein Jahresbetrag.</p>
        {buildRulesHelpText()}
      </>
    );
  }

  function buildRulesHelpText() {
    const contactEmailLink = (
      <a href={"mailto:" + contactEmail}>{contactEmail}</a>
    );

    if (adminVersion) {
      if (membersCanChangeContribution) {
        return (
          <p className={"mb-0"}>
            Beachte: Das Mitglied kann den Solidarbeitrag nur nach oben
            verändern. Nur du als Admin kannst ihn reduzieren. Dem Mitglied wird
            in dem Hilfetext, der ihm eingeblendet wird, kommuniziert, dass es
            Kontakt zu dir aufnehmen muss, um den Solidarbeitrag zu reduzieren.
          </p>
        );
      }
      return (
        <p className={"mb-0"}>
          Beachte: Das Mitglied kann den Solidarbeitrag aufgrund der
          Einstellungen in der allgemeinen Konfiguration nicht verändern. Nur du
          als Admin kannst ihn einstellen. Dem Mitglied wird in dem Hilfetext,
          der ihm eingeblendet wird, kommuniziert, dass es Kontakt zu dir
          aufnehmen muss, um den Solidarbeitrag zu verändern.
        </p>
      );
    }

    if (membersCanChangeContribution) {
      return (
        <p className={"mb-0"}>
          Beachte: Du kannst deinen Solidarbeitrag nur nach oben verändern. Um
          ihn zu reduzieren, wende dich bitte an die Verwaltung (
          {contactEmailLink}).
        </p>
      );
    }
    return (
      <p className={"mb-0"}>
        Beachte: Du kannst deinen Solidarbeitrag nicht selbstständig anpassen.
        Wende dich dazu bitte an die Verwaltung ({contactEmailLink}).
      </p>
    );
  }

  function buildContent() {
    if (loading)
      return (
        <Card>
          <Card.Header>
            <span
              className={"d-flex justify-content-between align-items-center"}
            >
              <h5 className={"mb-0"}>Solidarbeitrag</h5>
              <TapirHelpButton text={buildHelpText()} />
            </span>
          </Card.Header>
          <Card.Body>
            <Spinner />
          </Card.Body>
        </Card>
      );

    return (
      <>
        <Card>
          <Card.Header>
            <span
              className={"d-flex justify-content-between align-items-center"}
            >
              <span className={"d-flex gap-2 align-items-center"}>
                <h5 className={"mb-0"}>Solidarbeitrag</h5>
                <TapirHelpButton text={buildHelpText()} />
              </span>
              {userCanUpdateContribution && (
                <TapirButton
                  variant={"outline-primary"}
                  icon={"edit"}
                  text={"Beitrag anpassen"}
                  onClick={() => setModalOpen(true)}
                />
              )}
            </span>
          </Card.Header>
          <Card.Body>
            {buildCurrentContribution()}
            {buildFutureContributions()}
          </Card.Body>
        </Card>
        <Modal
          show={modalOpen}
          centered={true}
          onHide={() => setModalOpen(false)}
        >
          <Modal.Header closeButton={true}>
            <Modal.Title>Solidarbeitrag anpassen</Modal.Title>
          </Modal.Header>
          <Modal.Body>
            {shouldAskIfStartsNowOrLater() && (
              <Form.Group className={"mb-2"}>
                <Form.Check
                  id={"solidarity_contribution_now"}
                  name={"solidarity_contribution_now_or_later"}
                  label={
                    "Neuer Beitrag gültig ab dem nächstmöglichen Zeitpunkt: " +
                    formatDateNumeric(changeValidFrom)
                  }
                  onChange={() => setStartContributionNow(true)}
                  checked={startContributionNow}
                  type={"radio"}
                />
                <Form.Check
                  id={"solidarity_contribution_later"}
                  name={"solidarity_contribution_now_or_later"}
                  label={
                    "Neuer Beitrag gültig ab Vertragsstart: " +
                    formatDateNumeric(alternativeChangeValidFrom)
                  }
                  onChange={() => setStartContributionNow(false)}
                  checked={!startContributionNow}
                  type={"radio"}
                />
                <Form.Text>
                  Dein aktueller Vertrag und/oder Solidarbeitrag startet am{" "}
                  {formatDateNumeric(alternativeChangeValidFrom)}. Wenn du ihn
                  ändern willst, kannst du entscheiden, ob der neue Beitrag so
                  bald wie möglich starten soll oder erst zum geplanten
                  Startdatum.
                </Form.Text>
              </Form.Group>
            )}
            <Form.Group>
              <Form.Label>Neuer Beitrag pro Monat</Form.Label>
              <InputGroup>
                <Form.Control
                  type={"number"}
                  step={0.01}
                  value={newContributionAsString}
                  onChange={(event) =>
                    setNewContributionAsString(event.target.value)
                  }
                  isInvalid={showValidation && !newValueIsValid()}
                  isValid={showValidation && newValueIsValid()}
                />
                <InputGroup.Text>€ pro Monat</InputGroup.Text>
              </InputGroup>
              {!Number.isNaN(Number.parseFloat(newContributionAsString)) && (
                <Form.Text className={"d-block"}>
                  Das sind{" "}
                  {formatCurrency(
                    Number.parseFloat(newContributionAsString) * 12,
                  )}{" "}
                  im Jahr. Bitte trage den Monatsbetrag ein, nicht den
                  Jahresbetrag.
                </Form.Text>
              )}
              {showValidation &&
                Number.isNaN(Number.parseFloat(newContributionAsString)) && (
                  <>
                    <Form.Text className={"text-danger"}>
                      Ungültige Zahl
                    </Form.Text>
                    <br />
                  </>
                )}
              {showValidation && shouldShowWarningLowerValue() && (
                <>
                  <Form.Text className={"text-danger"}>
                    Du kannst deinen Beitrag nicht selber nach unten anpassen.
                    Bitte wende dich an die Verwaltung ({contactEmail}).
                  </Form.Text>
                  <br />
                </>
              )}
              <Form.Text>
                Neuer Beitrag gültig ab dem{" "}
                {formatDateNumeric(getValidFromDate())}.
              </Form.Text>
            </Form.Group>
          </Modal.Body>
          <Modal.Footer>
            <span
              className={
                "d-flex flex-wrap justify-content-between align-items-center gap-2"
              }
              style={{ width: "100%" }}
            >
              <TapirButton
                variant={"outline-secondary"}
                onClick={() => setModalOpen(false)}
                icon={"cancel"}
                text={"Abbrechen"}
              />
              <TapirButton
                variant={"primary"}
                onClick={onConfirm}
                icon={"save"}
                text={"Anpassung bestätigen"}
                loading={loading}
              />
            </span>
          </Modal.Footer>
        </Modal>
      </>
    );
  }
  return buildContent();
};

export default MemberProfileSolidarityContributionCard;
