import dayjs from "dayjs";
import "dayjs/locale/de";
import Weekday from "dayjs/plugin/weekday";
import WeekOfYear from "dayjs/plugin/weekOfYear";
import React, { useEffect, useState } from "react";
import {
  Button,
  Col,
  ListGroup,
  Modal,
  OverlayTrigger,
  Placeholder,
  Row,
  Spinner,
  Table,
  Tooltip,
} from "react-bootstrap";
import {
  DeliveriesApi,
  Delivery,
  DeliveryDonation,
  type DeliveryDonationWithCancellationLimit,
  Joker,
  JokerExplanationSettings,
  JokerWithCancellationLimit,
  UsedJokerInGrowingPeriod,
} from "../../api-client";
import TapirButton from "../../components/TapirButton.tsx";
import { useApi } from "../../hooks/useApi.ts";
import { formatDateNumeric } from "../../utils/formatDateNumeric.ts";
import { formatDateText } from "../../utils/formatDateText.ts";

import {
  capitalize,
  getJokerTermForCount,
  JokerWording,
} from "../../types/JokerWording.ts";
import { ToastData } from "../../types/ToastData.ts";
import { handleRequestError } from "../../utils/handleRequestError.ts";
import JokerExplanation from "./JokerExplanation.tsx";
import UsedDonationsTable from "./UsedDonationsTable.tsx";
import UsedJokersTable from "./UsedJokersTable.tsx";

interface ManageJokersAndDonationsModalProps {
  onHide: () => void;
  show: boolean;
  memberId: string;
  deliveries: Delivery[];
  loadDeliveries: () => void;
  deliveriesLoading: boolean;
  setToastDatas: React.Dispatch<React.SetStateAction<ToastData[]>>;
  areJokersEnabled: boolean;
  areDonationsEnabled: boolean;
  jokerWording: JokerWording;
  adminVersion: boolean;
}

const NB_DELIVERIES_SHOWN_BY_DEFAULT = 8;

function loadingPlaceholder() {
  return Array.from(new Array(7).keys()).map((index) => {
    return (
      <tr key={index}>
        {Array.from(new Array(2).keys()).map((index) => {
          return (
            <td key={index}>
              <Placeholder lg={10} />
            </td>
          );
        })}
      </tr>
    );
  });
}

const ManageJokersAndDonationsModal: React.FC<
  ManageJokersAndDonationsModalProps
> = ({
  onHide,
  show,
  memberId,
  deliveries,
  loadDeliveries,
  deliveriesLoading,
  setToastDatas,
  areJokersEnabled,
  areDonationsEnabled,
  jokerWording,
  adminVersion,
}) => {
  const api = useApi(DeliveriesApi);
  const [jokers, setJokers] = useState<JokerWithCancellationLimit[]>([]);
  const [donations, setDonations] = useState<
    DeliveryDonationWithCancellationLimit[]
  >([]);
  const [infoLoading, setInfoLoading] = useState(false);
  const [weekdayLimit, setWeekdayLimit] = useState(6);
  const [requestLoading, setRequestLoading] = useState(false);
  const [selectedJokerForCancellation, setSelectedJokerForCancellation] =
    useState<Joker>();
  const [selectedDonationForCancellation, setSelectedDonationForCancellation] =
    useState<DeliveryDonation>();
  const [selectedDeliveryForJokerUse, setSelectedDeliveryForJokerUse] =
    useState<Delivery>();
  const [selectedDeliveryForDonationUse, setSelectedDeliveryForDonationUse] =
    useState<Delivery>();
  const [usedJokerInGrowingPeriods, setUsedJokerInGrowingPeriods] = useState<
    UsedJokerInGrowingPeriod[]
  >([]);
  const [explanationText, setExplanationText] = useState("");
  const [explanationSettings, setExplanationSettings] =
    useState<JokerExplanationSettings>();
  const [showAllDeliveries, setShowAllDeliveries] = useState(false);

  dayjs.extend(Weekday);
  dayjs.extend(WeekOfYear);
  dayjs.locale("de");

  useEffect(() => {
    if (!show) return;

    setInfoLoading(true);
    loadData();
  }, [show, memberId]);

  function loadData() {
    api
      .deliveriesApiMemberJokerInformationRetrieve({ memberId: memberId })
      .then((info) => {
        setJokers(info.usedJokers);
        setDonations(info.usedDonations);
        setWeekdayLimit(info.weekdayLimit);
        setUsedJokerInGrowingPeriods(info.usedJokerInGrowingPeriod);
        setExplanationText(info.explanationText);
        setExplanationSettings(info.explanationSettings);
      })
      .catch((error) =>
        handleRequestError(error, "Fehler beim Laden der Daten", setToastDatas),
      )
      .finally(() => setInfoLoading(false));

    loadDeliveries();
  }

  function getWeekdayLimitDisplay() {
    return dayjs().weekday(weekdayLimit).format("dddd");
  }

  function getDeliveryStatus(delivery: Delivery) {
    if (delivery.jokerUsed) {
      return (
        <span>
          {jokerWording.singular} {jokerWording.participle}
        </span>
      );
    }

    if (delivery.donationUsed) {
      return <span>Lieferung gespendet</span>;
    }

    if (!delivery.canJokerBeUsedRelativeToDateLimit) {
      return (
        <span>
          Frist abgelaufen{" "}
          <OverlayTrigger
            overlay={
              <Tooltip
                id={"tooltip-joker-" + formatDateNumeric(delivery.deliveryDate)}
              >
                Änderungen sind nur bis {getWeekdayLimitDisplay()}, 23:59 Uhr
                vor dem Liefertag möglich.
              </Tooltip>
            }
          >
            <Button size={"sm"} variant={"outline-secondary"}>
              <span className={"material-icons"} style={{ fontSize: "16px" }}>
                info
              </span>
            </Button>
          </OverlayTrigger>
        </span>
      );
    }

    if (delivery.isDeliveryCancelledThisWeek) {
      return <span>Keine Lieferung in dieser Woche</span>;
    }

    if (delivery.canJokerBeUsed || delivery.canDeliveryBeDonated) {
      return (
        <span className={"d-flex flex-wrap gap-2"}>
          {delivery.canJokerBeUsed && (
            <TapirButton
              text={`${jokerWording.singular} ${jokerWording.infinitive}`}
              variant={"outline-primary"}
              size={"sm"}
              icon={"free_cancellation"}
              disabled={requestLoading}
              loading={selectedDeliveryForJokerUse == delivery}
              onClick={() => useJoker(delivery)}
            />
          )}
          {delivery.canDeliveryBeDonated && (
            <TapirButton
              text={"Lieferung spenden"}
              variant={"outline-primary"}
              size={"sm"}
              icon={"free_cancellation"}
              disabled={requestLoading}
              loading={selectedDeliveryForDonationUse == delivery}
              onClick={() => useDonation(delivery)}
            />
          )}
        </span>
      );
    }

    return <span>Keine Ausnahme möglich</span>;
  }

  function cancelJoker(joker: Joker) {
    setRequestLoading(true);
    setSelectedJokerForCancellation(joker);
    api
      .deliveriesApiCancelJokerCreate({ jokerId: joker.id })
      .then(() => loadData())
      .catch((error) =>
        handleRequestError(
          error,
          `${jokerWording.singular} konnte nicht abgesagt werden`,
          setToastDatas,
        ),
      )
      .finally(() => {
        setRequestLoading(false);
        setSelectedJokerForCancellation(undefined);
        loadData();
      });
  }

  function cancelDonation(donation: DeliveryDonation) {
    setRequestLoading(true);
    setSelectedDonationForCancellation(donation);
    api
      .deliveriesApiCancelDonationCreate({ donationId: donation.id })
      .catch((error) =>
        handleRequestError(
          error,
          "Fehler beim Absagen einer Spende",
          setToastDatas,
        ),
      )
      .finally(() => {
        setRequestLoading(false);
        setSelectedDonationForCancellation(undefined);
        loadData();
      });
  }

  function useJoker(delivery: Delivery) {
    setRequestLoading(true);
    setSelectedDeliveryForJokerUse(delivery);
    api
      .deliveriesApiUseJokerCreate({
        memberId: memberId,
        date: delivery.deliveryDate,
      })
      .catch((error) =>
        handleRequestError(
          error,
          `${jokerWording.singular} konnte nicht ${jokerWording.participle} werden`,
          setToastDatas,
        ),
      )
      .finally(() => {
        setRequestLoading(false);
        setSelectedDeliveryForJokerUse(undefined);
        loadData();
      });
  }

  function useDonation(delivery: Delivery) {
    setRequestLoading(true);
    setSelectedDeliveryForDonationUse(delivery);
    api
      .deliveriesApiUseDonationCreate({
        memberId: memberId,
        date: delivery.deliveryDate,
      })
      .catch((error) =>
        handleRequestError(
          error,
          "Fehler beim Spenden der Lieferung",
          setToastDatas,
        ),
      )
      .finally(() => {
        setRequestLoading(false);
        setSelectedDeliveryForDonationUse(undefined);
        loadData();
      });
  }

  function buildJokerRestrictions() {
    let atLeastOneRestriction = false;
    for (const growingPeriodInfos of usedJokerInGrowingPeriods) {
      if (growingPeriodInfos.jokerRestrictions.length > 0) {
        atLeastOneRestriction = true;
      }
    }
    if (!atLeastOneRestriction) {
      return <></>;
    }

    return (
      <p>
        Es gibt zusätzliche Einschränkungen in den folgenden Perioden:
        <ul>
          {usedJokerInGrowingPeriods.map(buildJokerRestrictionForGrowingPeriod)}
        </ul>
      </p>
    );
  }

  function buildJokerRestrictionForGrowingPeriod(
    growingPeriodInfos: UsedJokerInGrowingPeriod,
  ) {
    if (growingPeriodInfos.jokerRestrictions.length <= 0) {
      return <></>;
    }

    return (
      <li>
        Vertragsjahr {formatDateNumeric(growingPeriodInfos.growingPeriodStart)}{" "}
        bis {formatDateNumeric(growingPeriodInfos.growingPeriodEnd)}
        {":"}
        <ul>
          {growingPeriodInfos.jokerRestrictions.map((restriction) => {
            return (
              <li key={restriction.startDay + "-" + restriction.startMonth}>
                {restriction.startDay}.{restriction.startMonth}. bis{" "}
                {restriction.endDay}.{restriction.endMonth}.: maximal{" "}
                {restriction.maxJokers}{" "}
                {getJokerTermForCount(jokerWording, restriction.maxJokers)}.
              </li>
            );
          })}
        </ul>
      </li>
    );
  }

  function buildDeadlineText() {
    const deadline = `${getWeekdayLimitDisplay()}, 23:59 Uhr vor dem Liefertag`;
    const adminHint = adminVersion
      ? " Danach kannst auch du als Admin nichts mehr ändern."
      : "";
    if (!areJokersEnabled) {
      const beneficiary = adminVersion ? " für das Mitglied" : "";
      return `Du kannst eine Lieferung bis ${deadline}${beneficiary} spenden oder die Spende wieder absagen.${adminHint}`;
    }

    let text = `${jokerWording.plural} können bis ${deadline} ${jokerWording.participle} oder abgesagt werden.`;
    if (areDonationsEnabled) {
      text += " Dieselbe Frist gilt für Spenden.";
    }
    return text + adminHint;
  }

  function buildRelevantNames() {
    let relevant: string[] = [];
    if (areJokersEnabled) {
      relevant.push(jokerWording.plural);
    }

    if (areDonationsEnabled) {
      relevant.push("Spenden");
    }

    return relevant.join(" & ");
  }

  return (
    <Modal onHide={onHide} show={show} centered={true} size={"xl"}>
      <Modal.Header closeButton>
        <Modal.Title>
          <h4>{buildRelevantNames()} verwalten</h4>
        </Modal.Title>
      </Modal.Header>
      {infoLoading ? (
        <Modal.Body>
          <Spinner />
        </Modal.Body>
      ) : (
        <ListGroup variant="flush">
          {explanationText ? (
            <ListGroup.Item>
              <p dangerouslySetInnerHTML={{ __html: explanationText }}></p>
            </ListGroup.Item>
          ) : (
            explanationSettings && (
              <ListGroup.Item>
                <JokerExplanation
                  settings={explanationSettings}
                  areJokersEnabled={areJokersEnabled}
                  areDonationsEnabled={areDonationsEnabled}
                  jokerWording={jokerWording}
                  adminVersion={adminVersion}
                />
              </ListGroup.Item>
            )
          )}
          {areJokersEnabled && (
            <ListGroup.Item>
              <p>
                Übersicht {adminVersion ? "der" : "deiner"}{" "}
                {jokerWording.plural}:
              </p>
              <ul>
                {usedJokerInGrowingPeriods.map((usedJokerInGrowingPeriod) => {
                  return (
                    <li
                      key={formatDateNumeric(
                        usedJokerInGrowingPeriod.growingPeriodStart,
                      )}
                    >
                      Vertragsjahr{" "}
                      {formatDateNumeric(
                        usedJokerInGrowingPeriod.growingPeriodStart,
                      )}{" "}
                      bis{" "}
                      {formatDateNumeric(
                        usedJokerInGrowingPeriod.growingPeriodEnd,
                      )}
                      {": "}
                      {usedJokerInGrowingPeriod.numberOfUsedJokers} von{" "}
                      {usedJokerInGrowingPeriod.maxJokers}{" "}
                      {getJokerTermForCount(
                        jokerWording,
                        usedJokerInGrowingPeriod.maxJokers,
                      )}{" "}
                      {jokerWording.participle}.
                    </li>
                  );
                })}
              </ul>
            </ListGroup.Item>
          )}
          <ListGroup.Item>
            <p>{buildDeadlineText()}</p>
            {areJokersEnabled && buildJokerRestrictions()}
          </ListGroup.Item>
          <ListGroup.Item>
            <Row>
              {areJokersEnabled && (
                <Col md>
                  <h5>
                    {capitalize(jokerWording.participle)}e {jokerWording.plural}
                  </h5>
                  {jokers.length == 0 ? (
                    `Noch keine ${jokerWording.plural} ${jokerWording.participle}`
                  ) : (
                    <UsedJokersTable
                      jokers={jokers}
                      cancelJoker={cancelJoker}
                      selectedJokerForCancellation={
                        selectedJokerForCancellation
                      }
                      weekdayLimit={weekdayLimit}
                      requestLoading={requestLoading}
                      deliveriesLoading={deliveriesLoading}
                      jokerWording={jokerWording}
                    />
                  )}
                </Col>
              )}
              {areDonationsEnabled && (
                <Col md>
                  <h5>Spenden</h5>
                  {donations.length == 0 ? (
                    "Keine Lieferung gespendet"
                  ) : (
                    <UsedDonationsTable
                      donations={donations}
                      selectedDonationForCancellation={
                        selectedDonationForCancellation
                      }
                      requestLoading={requestLoading}
                      weekdayLimit={weekdayLimit}
                      cancelDonation={cancelDonation}
                      deliveriesLoading={deliveriesLoading}
                    />
                  )}
                </Col>
              )}
            </Row>
          </ListGroup.Item>
          <ListGroup.Item>
            <h5>Kommende Lieferungen</h5>
            <Table striped hover responsive size={"sm"}>
              <thead>
                <tr>
                  <th>Lieferdatum</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {deliveriesLoading
                  ? loadingPlaceholder()
                  : (showAllDeliveries
                      ? deliveries
                      : deliveries.slice(0, NB_DELIVERIES_SHOWN_BY_DEFAULT)
                    ).map((delivery) => {
                      return (
                        <tr key={formatDateNumeric(delivery.deliveryDate)}>
                          <td>
                            {formatDateText(delivery.deliveryDate)}
                            <br />
                            <small>
                              KW{dayjs(delivery.deliveryDate).week()}
                            </small>
                          </td>
                          <td className={"text-wrap"}>
                            {getDeliveryStatus(delivery)}
                          </td>
                        </tr>
                      );
                    })}
              </tbody>
            </Table>
            {!showAllDeliveries &&
              deliveries.length > NB_DELIVERIES_SHOWN_BY_DEFAULT && (
                <TapirButton
                  variant={"outline-secondary"}
                  icon={"expand_more"}
                  text={"Mehr anzeigen"}
                  onClick={() => setShowAllDeliveries(true)}
                />
              )}
          </ListGroup.Item>
        </ListGroup>
      )}
    </Modal>
  );
};

export default ManageJokersAndDonationsModal;
