import dayjs from "dayjs";
import LocaleData from "dayjs/plugin/localeData";
import React, { useEffect, useState } from "react";
import { Card, Col, Form, ListGroup, Row } from "react-bootstrap";
import { ExtendedMemberCredit, PaymentsApi } from "../api-client";
import TapirButton from "../components/TapirButton.tsx";
import TapirHelpButton from "../components/TapirHelpButton.tsx";
import TapirToastContainer from "../components/TapirToastContainer.tsx";
import { useApi } from "../hooks/useApi.ts";
import { ToastData } from "../types/ToastData.ts";
import { formatCurrency } from "../utils/formatCurrency.ts";
import { handleRequestError } from "../utils/handleRequestError.ts";
import CreateMemberCreditModal from "./CreateMemberCreditModal.tsx";
import CreditListTable from "./CreditListTable.tsx";

const CreditList: React.FC = () => {
  const api = useApi(PaymentsApi);
  const [toastDatas, setToastDatas] = useState<ToastData[]>([]);
  const [loading, setLoading] = useState(true);
  const [extendedMemberCredits, setExtendedMemberCredits] = useState<
    ExtendedMemberCredit[]
  >([]);
  const [monthFilter, setMonthFilter] = useState<number>(-1);
  const [yearFilter, setYearFilter] = useState<number | undefined>();
  const [showAll, setShowAll] = useState(false);
  const [selectedIds, setSelectedIds] = useState<Set<string>>(new Set());
  const [showCreateModal, setShowCreateModal] = useState(false);

  dayjs.locale("de");
  dayjs.extend(LocaleData);

  useEffect(() => {
    loadCredits();
  }, [monthFilter, yearFilter, showAll]);

  function loadCredits() {
    setLoading(true);

    api
      .paymentsApiCreditListFilteredList({
        monthFilter: monthFilter,
        yearFilter: yearFilter,
        showAll: showAll,
      })
      .then(setExtendedMemberCredits)
      .catch((error) =>
        handleRequestError(
          error,
          "Fehler beim Laden der Gutschriften",
          setToastDatas,
        ),
      )
      .finally(() => setLoading(false));
  }

  function handleSelectionChange(id: string, checked: boolean) {
    const newSelected = new Set(selectedIds);
    if (checked) {
      newSelected.add(id);
    } else {
      newSelected.delete(id);
    }
    setSelectedIds(newSelected);
  }

  function markSelectedCreditsAsSettled() {
    if (selectedIds.size === 0) return;

    api
      .paymentsApiMemberCreditSettleCreate({
        memberCreditSettleRequest: { creditIds: Array.from(selectedIds) },
      })
      .then(() => {
        setSelectedIds(new Set());
        loadCredits();
      })
      .catch((error) =>
        handleRequestError(
          error,
          "Fehler beim Buchen der Gutschriften",
          setToastDatas,
        ),
      );
  }

  const totalAmount = extendedMemberCredits.reduce(
    (sum, credit) => sum + credit.credit.amount,
    0,
  );

  return (
    <>
      <Row className={"mt-4"}>
        <Col>
          <Card>
            <Card.Header>
              <div
                className={
                  "d-flex justify-content-between align-items-center mb-0"
                }
              >
                <div className={"d-flex gap-2 align-items-center"}>
                  <h5 className={"mb-0"}>Gutschriften</h5>
                  <TapirHelpButton
                    title={"Gutschriften"}
                    width={"600px"}
                    text={
                      <>
                        <p>
                          <strong>Wie entstehen Gutschriften?</strong> Tapir
                          erzeugt Gutschriften automatisch, wenn ein Mitglied
                          durch eine Änderung zu viel im Voraus bezahlt hat. Das
                          passiert zum Beispiel, wenn ein Vertrag reduziert oder
                          vorzeitig beendet wird, wenn der Solidarbeitrag sinkt
                          oder wenn bei einem Wechsel der Verteilstation ein
                          schon bezahlter Lieferzuschlag wegfällt. Für Joker
                          entsteht eine Gutschrift, sobald der Joker nicht mehr
                          zurückgenommen werden kann. Das gilt nur, wenn in der
                          Konfiguration „Gutschriften für Joker erzeugen“
                          eingeschaltet ist. Über „Gutschrift erzeugen“ kannst
                          du auch selbst eine Gutschrift anlegen, etwa wenn ein
                          Anteil gefehlt hat. Als Datum steht immer der letzte
                          Tag des Monats.
                        </p>
                        <p>
                          <strong>Auszahlen:</strong> Tapir zahlt Gutschriften
                          nicht selbst aus. Überweise den Betrag an die
                          angezeigte IBAN und nutze den Verwendungszweck aus der
                          Liste. Danach hakst du die Gutschriften an und klickst
                          auf „als beglichen markieren“. Beglichene Gutschriften
                          verschwinden aus der Liste. Mit „Bereits beglichene
                          Gutschriften anzeigen“ siehst du sie wieder.
                        </p>
                        <p>
                          <strong>Keine Verrechnung mit Lastschriften:</strong>{" "}
                          Gutschriften werden nicht mit den nächsten
                          Lastschriften verrechnet und dürfen auch nicht damit
                          verrechnet werden. Die Lastschriften laufen
                          unverändert weiter, die Gutschrift wird immer separat
                          überwiesen.
                        </p>
                        <p className={"mb-0"}>
                          <strong>Export:</strong> Die Gutschriften-Liste kann
                          derzeit nicht als CSV exportiert werden.
                          Perspektivisch wird es mit dem Rechnungsstellungs-Tool
                          eine XML-Datei für Gutschriften geben. Diese kann ins
                          Online-Banking eingespielt werden, das daraus
                          automatisch die Überweisungen für die Gutschriften
                          anlegt.
                        </p>
                      </>
                    }
                  />
                </div>
                <div className="d-flex gap-2">
                  {selectedIds.size > 0 && (
                    <TapirButton
                      variant="primary"
                      text={`${selectedIds.size} als ausgezahlt markieren`}
                      icon="check_circle"
                      onClick={markSelectedCreditsAsSettled}
                    />
                  )}
                  <TapirButton
                    variant={"outline-primary"}
                    text={"Gutschrift erzeugen"}
                    icon={"add_circle"}
                    onClick={() => setShowCreateModal(true)}
                  />
                </div>
              </div>
              <div className={"mt-2 text-muted"}>
                Offene Gutschriften gesamt: {formatCurrency(totalAmount)}
              </div>
            </Card.Header>
            <ListGroup>
              <ListGroup.Item>
                <Row>
                  <Col>
                    <Form.Group>
                      <Form.Label>Filter: Monat</Form.Label>
                      <Form.Select
                        value={monthFilter}
                        onChange={(event) =>
                          setMonthFilter(Number.parseInt(event.target.value))
                        }
                      >
                        <option key={-1} value={-1}>
                          Kein Filter
                        </option>
                        {dayjs.months().map((name, index) => {
                          return (
                            <option key={name} value={index + 1}>
                              {name}
                            </option>
                          );
                        })}
                      </Form.Select>
                    </Form.Group>
                  </Col>
                  <Col>
                    <Form.Group>
                      <Form.Label>Filter: Jahr</Form.Label>
                      <Form.Control
                        type={"number"}
                        value={yearFilter}
                        onChange={(event) =>
                          event.target.value === ""
                            ? setYearFilter(undefined)
                            : setYearFilter(Number.parseInt(event.target.value))
                        }
                      ></Form.Control>
                    </Form.Group>
                  </Col>
                </Row>
                <Row className={"mt-2"}>
                  <Col>
                    <Form.Group>
                      <Form.Check
                        type="checkbox"
                        id="showAllCredits"
                        label="Bereits ausgezahlte Gutschriften anzeigen"
                        checked={showAll}
                        onChange={(e) => setShowAll(e.target.checked)}
                      />
                    </Form.Group>
                  </Col>
                </Row>
              </ListGroup.Item>
              <ListGroup.Item>
                <CreditListTable
                  extendedMemberCredits={extendedMemberCredits}
                  loading={loading}
                  selectedIds={selectedIds}
                  onSelectionChange={handleSelectionChange}
                />
              </ListGroup.Item>
            </ListGroup>
          </Card>
        </Col>
      </Row>
      <TapirToastContainer
        toastDatas={toastDatas}
        setToastDatas={setToastDatas}
      />
      {showCreateModal && (
        <CreateMemberCreditModal
          setToastDatas={setToastDatas}
          onHide={() => setShowCreateModal(false)}
          show={showCreateModal}
          onCreditCreated={() => loadCredits()}
        />
      )}
    </>
  );
};

export default CreditList;
