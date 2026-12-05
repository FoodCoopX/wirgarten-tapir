import React from "react";
import { Alert, Form, Modal, Spinner, Table } from "react-bootstrap";

import type { BiddableProduct } from "../../api-client/models/BiddableProduct.ts";
import TapirButton from "../../components/TapirButton.tsx";
import TapirHelpButton from "../../components/TapirHelpButton.tsx";
import { formatEuro } from "../../utils/resultsFormat.ts";
import type {
  BiddingRoundContractRow,
  ContractCreationError,
} from "../types.ts";
import { renderContractItems } from "../utils/bidFormatting.ts";
import CollapsibleCard from "./CollapsibleCard.tsx";
import MemberSearchField from "./MemberSearchField.tsx";

interface ContractsCardProps {
  open: boolean;
  onToggle: () => void;
  contracts: BiddingRoundContractRow[];
  memberSearch: string;
  onMemberSearchChange: (value: string) => void;
  growingPeriodId: string | null;
  rollbackUntracked: boolean;
  onRollback: (memberIds: string[], memberNames: string[]) => void;
}

const isSolidarityRound = true;

const ALIGN_STANDARD_PRICES_HELP =
  "Setzt den Preis jeder Anteilsgröße in der Produktkonfiguration der Vertragsperiode auf das gesperrte Durchschnittsgebot je Anteil × Anteilsgröße. Der Preis gilt ab dem nächsten Preisänderungsdatum; bereits erzeugte Verträge behalten ihren festgeschriebenen Preis. Mit aktivierter Rundung wird der Preis auf den nächsten 0,50 € aufgerundet.";
const AUTO_RENEWED_HELP =
  "Existierende Verträge bekommen das Durchschnittsgebot im Preis der Anteilsgröße aus der Vertragsperiode gesetzt. Außerdem werden noch nicht existierende automatisch verlängerte Verträge angelegt, auch wenn die Kündigungsfrist der Verträge noch nicht abgelaufen ist.";

const ContractsCard: React.FC<ContractsCardProps> = ({
  open,
  onToggle,
  contracts,
  memberSearch,
  onMemberSearchChange,
  growingPeriodId,
  rollbackUntracked,
  onRollback,
}) => {
  return (
    <CollapsibleCard
      title={"Erzeugte Verträge"}
      open={open}
      onToggle={onToggle}
    >
      <div className="d-flex justify-content-end mb-2">
        <MemberSearchField
          value={memberSearch}
          onChange={onMemberSearchChange}
        />
      </div>
      <Table size="sm" responsive>
        <thead>
          <tr>
            <th>{"Mitglied"}</th>
            <th>{"Status"}</th>
            <th>{"Positionen"}</th>
            <th className="text-end">{"Gebote (Stufen)"}</th>
            <th className="text-end">{"Gebot (berechnet, pro Anteil)"}</th>
            <th className="text-end">{"Vorher / Monat"}</th>
            {isSolidarityRound && (
              <th className="text-end">{"Vertragspreis / Monat"}</th>
            )}
            {isSolidarityRound && (
              <th className="text-end">{"Non-Bidder-Floor / Monat"}</th>
            )}
            {isSolidarityRound && (
              <th className="text-end">{"Solidaritätsbeitrag / Monat"}</th>
            )}
            <th className="text-end">{"Gesamt / Monat"}</th>
            <th className="text-end">{"Gesamt / Jahr"}</th>
            <th>{"Verteilstation"}</th>
            <th>{"Vertrag"}</th>
            <th>{"Aktion"}</th>
          </tr>
        </thead>
        <tbody>
          {contracts.length === 0 && (
            <tr>
              <td colSpan={14} className="text-muted">
                {memberSearch
                  ? "Keine Verträge gefunden."
                  : "Keine Verträge vorhanden."}
              </td>
            </tr>
          )}
          {contracts.map((contract) => (
            <tr key={contract.memberId}>
              <td>
                <a
                  href={`/tapir/members/${contract.memberId}`}
                  target="_blank"
                  rel="noreferrer"
                >
                  {contract.memberName}
                </a>
              </td>
              <td>
                {contract.type === "auto_renewed" ? (
                  <span className="badge bg-secondary">
                    {"Bietrunde: Auto-Verlängert"}
                  </span>
                ) : (
                  <span className="badge bg-success">{"Bietrunde: Gebot"}</span>
                )}
              </td>
              <td>{renderContractItems(contract.items)}</td>
              <td className="text-end">
                {contract.bidAmounts && contract.bidAmounts.length > 0
                  ? contract.bidAmounts
                      .map((amount) => formatEuro(Number(amount)))
                      .join(" / ")
                  : "–"}
              </td>
              <td className="text-end">
                {contract.bidEffectiveAmount != null
                  ? formatEuro(Number(contract.bidEffectiveAmount))
                  : "–"}
              </td>
              <td className="text-end">
                {contract.type === "auto_renewed" &&
                contract.previousAmountPerMonth != null
                  ? formatEuro(Number(contract.previousAmountPerMonth))
                  : "–"}
              </td>
              {isSolidarityRound && (
                <td className="text-end">
                  {formatEuro(Number(contract.standardAmountPerMonth))}
                </td>
              )}
              {isSolidarityRound && (
                <td className="text-end">
                  {contract.nonBidderFloorPerMonth != null
                    ? formatEuro(Number(contract.nonBidderFloorPerMonth))
                    : "–"}
                </td>
              )}
              {isSolidarityRound && (
                <td className="text-end">
                  {formatEuro(Number(contract.contributionAmountPerMonth))}
                </td>
              )}
              <td className="text-end">
                {formatEuro(Number(contract.amountPerMonth))}
              </td>
              <td className="text-end">
                {formatEuro(Number(contract.amountPerYear))}
              </td>
              <td>{contract.pickupLocationName || "–"}</td>
              <td>
                <a
                  href={`/tapir/contracts?period=${growingPeriodId}&member=${contract.memberId}`}
                  target="_blank"
                  rel="noreferrer"
                >
                  {"Vertrag"}
                </a>
              </td>
              <td>
                {contract.rollbackState === "applied" && (
                  <TapirButton
                    variant="outline-danger"
                    size="sm"
                    icon="undo"
                    text="Zurücknehmen"
                    onClick={() =>
                      onRollback([contract.memberId], [contract.memberName])
                    }
                  />
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </Table>
      {rollbackUntracked && (
        <p className="text-muted small mt-2 mb-0">
          {
            "Diese Runde wurde vor der Effekt-Aufzeichnung erzeugt. Eine automatische Rücknahme ist nicht möglich; bitte manuell prüfen."
          }
        </p>
      )}
    </CollapsibleCard>
  );
};

interface CreateContractsModalProps {
  show: boolean;
  onHide: () => void;
  growingPeriodId: string | null;
  biddableProduct: BiddableProduct | null;
  biddersAveragePerMonth: number | null;
  checkLoading: boolean;
  checkMessage: string | null;
  checkErrors: ContractCreationError[];
  selectedBidsConfirmed: boolean;
  createAutoRenewed: boolean;
  onCreateAutoRenewedChange: (value: boolean) => void;
  roundPricesToHalfEuro: boolean;
  onRoundPricesChange: (value: boolean) => void;
  createLoading: boolean;
  onRunCheck: () => void;
  onCreateContracts: () => void;
  standardPriceSaving: boolean;
  onAlignStandardPrices: () => void;
}

export const CreateContractsModal: React.FC<CreateContractsModalProps> = ({
  show,
  onHide,
  growingPeriodId,
  biddableProduct,
  biddersAveragePerMonth,
  checkLoading,
  checkMessage,
  checkErrors,
  selectedBidsConfirmed,
  createAutoRenewed,
  onCreateAutoRenewedChange,
  roundPricesToHalfEuro,
  onRoundPricesChange,
  createLoading,
  onRunCheck,
  onCreateContracts,
  standardPriceSaving,
  onAlignStandardPrices,
}) => {
  return (
    <Modal show={show} onHide={onHide} centered={true} size="lg">
      <Modal.Header closeButton>
        <h5 className="mb-0">{"Verträge erzeugen"}</h5>
      </Modal.Header>
      <Modal.Body>
        {(biddableProduct?.products?.length ?? 0) > 0 &&
          biddersAveragePerMonth != null && (
            <Alert variant="info" className="border border-info">
              <div className="fw-bold mb-1">{"Preise je Anteilsgröße"}</div>
              <Table size="sm" className="mb-2">
                <thead>
                  <tr>
                    <th>{"Anteilsgröße"}</th>
                    <th className="text-end">
                      {"Preis der Vertragsperiode (€/Monat)"}
                    </th>
                    <th className="text-end">
                      {"Durchschnittsgebot (€/Monat)"}
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {biddableProduct?.products.map((product) => {
                    const size = Number(product.size ?? 1);
                    return (
                      <tr key={product.id}>
                        <td>{product.name}</td>
                        <td className="text-end">
                          {formatEuro(Number(product.standardPrice ?? 0))}
                        </td>
                        <td className="text-end">
                          {formatEuro(biddersAveragePerMonth * size)}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </Table>
              <div className="d-flex flex-wrap align-items-center gap-2">
                <TapirButton
                  variant="primary"
                  size="sm"
                  icon="price_change"
                  text="Preise der Anteilsgrößen aus der Vertragsperiode angleichen"
                  loading={standardPriceSaving}
                  onClick={onAlignStandardPrices}
                  disabled={standardPriceSaving}
                />
                <TapirHelpButton
                  buttonSize="sm"
                  text={ALIGN_STANDARD_PRICES_HELP}
                />
                {growingPeriodId && (
                  <a
                    href={`/tapir/product?periodId=${growingPeriodId}`}
                    target="_blank"
                    rel="noreferrer"
                  >
                    {"Vertragsperiode öffnen"}
                  </a>
                )}
              </div>
            </Alert>
          )}
        {checkLoading ? (
          <div className="d-flex align-items-center gap-2">
            <Spinner animation="border" size="sm" />
            <span>{"Verträge werden geprüft…"}</span>
          </div>
        ) : (
          <>
            {!selectedBidsConfirmed && (
              <p className="text-danger small mb-2">
                {
                  "Alle ausgewählten Gebote müssen bestätigt sein, bevor Verträge erzeugt werden. Prüfe die Liste unten."
                }
              </p>
            )}
            {checkMessage && <p className="mb-2">{checkMessage}</p>}
            {checkErrors.length > 0 && (
              <Table size="sm" responsive>
                <thead>
                  <tr>
                    <th>{"Mitglied"}</th>
                    <th>{"Produkt"}</th>
                    <th>{"Grund"}</th>
                  </tr>
                </thead>
                <tbody>
                  {checkErrors.map((error, index) => (
                    <tr key={index}>
                      <td>{error.memberName ?? error.memberId}</td>
                      <td>{error.productName ?? "–"}</td>
                      <td>{error.error ?? "–"}</td>
                    </tr>
                  ))}
                </tbody>
              </Table>
            )}
            <hr />
            <div className="d-flex align-items-start gap-2">
              <Form.Check
                type="switch"
                id="create-auto-renewed-switch"
                label="Existierende Verträge für Vertragsperiode auf Durchschnittsgebot aktualisieren"
                checked={createAutoRenewed}
                onChange={(event) =>
                  onCreateAutoRenewedChange(event.target.checked)
                }
              />
              <TapirHelpButton buttonSize="sm" text={AUTO_RENEWED_HELP} />
            </div>
            <Form.Text className={"text-danger"}>
              Bitte prüfe vorher, ob die Vertragsbedingungen das erlauben.
            </Form.Text>
            <div className="d-flex align-items-start gap-2 mt-2">
              <Form.Check
                type="switch"
                id="round-prices-to-half-euro-switch"
                label="Preise auf 0,50 € aufrunden"
                checked={roundPricesToHalfEuro}
                onChange={(event) => onRoundPricesChange(event.target.checked)}
              />
            </div>
            <Form.Text>
              Rundet alle Preise und Beiträge, die beim Erzeugen der Verträge
              gesetzt werden, auf den nächsten 0,50 € auf.
            </Form.Text>
          </>
        )}
      </Modal.Body>
      <Modal.Footer>
        <TapirButton
          variant="outline-primary"
          icon="fact_check"
          text="Verträge prüfen"
          loading={checkLoading}
          onClick={onRunCheck}
          disabled={checkLoading || createLoading}
        />
        <TapirButton
          variant="primary"
          icon="handshake"
          text="Verträge erzeugen"
          loading={createLoading}
          onClick={onCreateContracts}
          disabled={checkLoading || createLoading || !selectedBidsConfirmed}
        />
        <TapirButton
          variant="outline-secondary"
          icon="close"
          text="Abbrechen"
          onClick={onHide}
          disabled={createLoading}
        />
      </Modal.Footer>
    </Modal>
  );
};

export default ContractsCard;
