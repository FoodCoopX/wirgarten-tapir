import React from "react";
import { Alert, Form, Modal, Spinner, Table } from "react-bootstrap";

import type { BiddableProduct } from "../../api-client/models/BiddableProduct.ts";
import TapirButton from "../../components/TapirButton.tsx";
import { formatEuro, formatNumber } from "../../utils/resultsFormat.ts";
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
              <div className="fw-bold mb-1">
                {"Hinweis: Preis der Vertragsperiode und Durchschnittsgebot"}
              </div>
              <ul className="mb-0">
                {biddableProduct?.products.map((product) => {
                  const size = Number(product.size ?? 1);
                  return (
                    <li key={product.id}>
                      <strong>{product.name}</strong>:{" "}
                      <strong>Preis der Vertragsperiode</strong>{" "}
                      <strong>
                        {formatEuro(Number(product.standardPrice ?? 0))} / Monat
                      </strong>{" "}
                      (= <strong>Richtwert je Anteil</strong>{" "}
                      <strong>
                        {formatEuro(Number(product.referenceValue ?? 0))}
                      </strong>{" "}
                      × <strong>Produktgröße</strong>{" "}
                      <strong>{formatNumber(product.size)}</strong>),{" "}
                      <strong>Durchschnittsgebot</strong>{" "}
                      <strong>
                        {formatEuro(biddersAveragePerMonth * size)} / Monat
                      </strong>
                      .
                    </li>
                  );
                })}
              </ul>
              <div className="d-flex flex-wrap align-items-center gap-2 mt-2">
                <TapirButton
                  variant="primary"
                  size="sm"
                  icon="price_change"
                  text="Standardpreis angleichen"
                  loading={standardPriceSaving}
                  onClick={onAlignStandardPrices}
                  disabled={standardPriceSaving}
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
                  "Alle ausgewählten Gebote müssen bestätigt sein, bevor Verträge erzeugt werden. Prüfen Sie die Liste unten."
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
            <Form.Check
              type="switch"
              id="create-auto-renewed-switch"
              label={
                <>
                  Auch automatisch verlängerte Verträge vor Ablauf der
                  Kündigungsfrist anlegen{" "}
                  <strong>(überschreibt bereits vorhandene Verträge)</strong>
                </>
              }
              checked={createAutoRenewed}
              onChange={(event) =>
                onCreateAutoRenewedChange(event.target.checked)
              }
            />
            <Form.Text className={"text-danger"}>
              Bitte prüfen Sie vorher, ob die Vertragsbedingungen das erlauben.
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
