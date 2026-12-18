import React from "react";
import { Form, Table } from "react-bootstrap";

import TapirButton from "../../components/TapirButton.tsx";
import { interpolate } from "../../utils/interpolate.ts";
import { levelFromPosition } from "../../utils/resultsFormat.ts";
import type { BidMemberSelection, BiddingRoundMemberRow } from "../types.ts";
import type { BidsTableRowContext } from "./BidsTableRow.tsx";
import BidsTableRow from "./BidsTableRow.tsx";
import CollapsibleCard from "./CollapsibleCard.tsx";
import MemberSearchField from "./MemberSearchField.tsx";

interface BidsTableCardProps {
  open: boolean;
  onToggle: () => void;
  roundId: string;
  members: BiddingRoundMemberRow[];
  contractsCreatedAt: string | null;
  onResetAll: () => void;
  memberSearch: string;
  onMemberSearchChange: (value: string) => void;
  autoRenewedEnabled: boolean;
  includeAutoRenewed: boolean;
  unconfirmedBidCount: number;
  isBidRange: boolean;
  bidLevels: number;
  bidRangePosition: number;
  surchargeOnBids: boolean;
  surchargePercent: number;
  surchargeFactor: number;
  averageBidRounding: number;
  filter: string;
  onFilterChange: (filter: string) => void;
  sort: string;
  onSortChange: (sort: string) => void;
  selectedBidIds: string[];
  selectedAutoRenewedMemberIds: string[];
  allDisplayedSelected: boolean;
  onToggleBid: (bidId: string | null) => void;
  onToggleAutoRenewedMember: (memberId: string) => void;
  onToggleAll: () => void;
  onConfirmBids: () => void;
  onConfirmAllBids: () => void;
  averageBidLocked: boolean;
  hasContractSelection: boolean;
  canOpenContractsModal: boolean;
  onOpenContractsModal: () => void;
  onLockAverageBid: () => void;
  onCreateBid: (member?: BidMemberSelection) => void;
  onEditBid: (entry: BiddingRoundMemberRow) => void;
  onDeleteBid: (entry: BiddingRoundMemberRow) => void;
}

interface ContractsBlockState {
  includeAutoRenewed: boolean;
  averageBidLocked: boolean;
  hasContractSelection: boolean;
}

function getContractsBlockReason(
  state: ContractsBlockState,
): string | undefined {
  if (!state.includeAutoRenewed) {
    return "Aktiviere „Automatisch verlängerte Verträge berücksichtigen“, bevor du Verträge erzeugst.";
  }
  if (!state.averageBidLocked) {
    return "Sperre das Durchschnittsgebot, bevor du Verträge erzeugst.";
  }
  if (!state.hasContractSelection) {
    return "Wähle zuerst mindestens ein Gebot oder einen automatisch verlängerten Vertrag aus.";
  }
  return undefined;
}

const ContractsBlockHint: React.FC<{
  state: ContractsBlockState;
  onLockAverageBid: () => void;
}> = ({ state, onLockAverageBid }) => {
  if (state.includeAutoRenewed && !state.averageBidLocked) {
    return (
      <TapirButton
        variant="link"
        size="sm"
        className="p-0 align-baseline"
        icon="lock"
        text="Sperre das Durchschnittsgebot, bevor du Verträge erzeugst."
        onClick={onLockAverageBid}
      />
    );
  }
  const reason = getContractsBlockReason(state);
  if (reason === undefined) {
    return null;
  }
  return <span className="text-danger small">{reason}</span>;
};

const BidsTableCard: React.FC<BidsTableCardProps> = ({
  open,
  onToggle,
  roundId,
  members,
  contractsCreatedAt,
  onResetAll,
  memberSearch,
  onMemberSearchChange,
  autoRenewedEnabled,
  includeAutoRenewed,
  unconfirmedBidCount,
  isBidRange,
  bidLevels,
  bidRangePosition,
  surchargeOnBids,
  surchargePercent,
  surchargeFactor,
  averageBidRounding,
  filter,
  onFilterChange,
  sort,
  onSortChange,
  selectedBidIds,
  selectedAutoRenewedMemberIds,
  allDisplayedSelected,
  onToggleBid,
  onToggleAutoRenewedMember,
  onToggleAll,
  onConfirmBids,
  onConfirmAllBids,
  averageBidLocked,
  hasContractSelection,
  canOpenContractsModal,
  onOpenContractsModal,
  onLockAverageBid,
  onCreateBid,
  onEditBid,
  onDeleteBid,
}) => {
  const rowContext: BidsTableRowContext = {
    isBidRange,
    bidLevels,
    bidRangePosition,
    surchargeOnBids,
    surchargeFactor,
    averageBidRounding,
    selectedBidIds,
    selectedAutoRenewedMemberIds,
    onToggleBid,
    onToggleAutoRenewedMember,
    onCreateBid,
    onEditBid,
    onDeleteBid,
  };
  const contractsBlockState: ContractsBlockState = {
    includeAutoRenewed,
    averageBidLocked,
    hasContractSelection,
  };

  return (
    <CollapsibleCard title={"Gebote"} open={open} onToggle={onToggle}>
      <div className="d-flex flex-row justify-content-end align-items-center">
        <div className="d-flex gap-2">
          <MemberSearchField
            value={memberSearch}
            onChange={onMemberSearchChange}
          />
          <Form.Select
            size="sm"
            value={filter}
            onChange={(event) => onFilterChange(event.target.value)}
          >
            <option value="active_in_contract_period">
              {"Aktive Mitglieder (Vertragsperiode)"}
            </option>
            <option value="all">{"Alle Mitglieder"}</option>
            <option value="has_bid">{"Hat geboten"}</option>
            <option value="no_bid">{"Hat nicht geboten"}</option>
            {autoRenewedEnabled && (
              <option value="auto_renewed">{"Automatisch verlängert"}</option>
            )}
          </Form.Select>
          <Form.Select
            size="sm"
            value={sort}
            onChange={(event) => onSortChange(event.target.value)}
          >
            <option value="name">{"Sortierung: Name"}</option>
            <option value="date">{"Sortierung: Datum"}</option>
          </Form.Select>
          <TapirButton
            variant="primary"
            size="sm"
            icon="done_all"
            text="Alle bestätigen"
            onClick={onConfirmAllBids}
            disabled={!unconfirmedBidCount}
          />
          <TapirButton
            variant="outline-primary"
            size="sm"
            icon="add"
            text="Gebot erfassen"
            onClick={() => onCreateBid()}
          />
        </div>
      </div>
      {members.length > 0 ? (
        <Table
          striped
          hover
          size="sm"
          className="mt-2"
          responsive
          style={{ fontSize: "0.8rem" }}
        >
          <thead>
            <tr>
              <th>
                <Form.Check
                  checked={allDisplayedSelected}
                  onChange={onToggleAll}
                />
              </th>
              <th>{"Mitglied"}</th>
              <th>{"Gebot"}</th>
              <th>{"Positionen"}</th>
              {isBidRange ? (
                <th className="text-nowrap">{"Grün/Rot (€/Monat)"}</th>
              ) : bidLevels > 1 ? (
                <th className="text-nowrap">
                  {interpolate("Gebot 1 – {count} (€/Monat)", {
                    count: bidLevels,
                  })}
                </th>
              ) : (
                <th className="text-nowrap">{"Betrag (€/Monat)"}</th>
              )}
              <th className="text-nowrap">
                {surchargeOnBids && surchargePercent > 0
                  ? isBidRange
                    ? interpolate("Effektiv (Pos. {position}, +{percent} %)", {
                        position: bidRangePosition,
                        percent: surchargePercent,
                      })
                    : interpolate("Effektiv (Stufe {level}, +{percent} %)", {
                        level: levelFromPosition(bidRangePosition, bidLevels),
                        percent: surchargePercent,
                      })
                  : isBidRange
                    ? interpolate("Effektiv (Pos. {position})", {
                        position: bidRangePosition,
                      })
                    : interpolate("Effektiv (Stufe {level})", {
                        level: levelFromPosition(bidRangePosition, bidLevels),
                      })}
              </th>
              <th className="text-nowrap">{"Abholort"}</th>
              <th>{"Aktualisiert"}</th>
              <th>{"Status"}</th>
              <th>{"Aktionen"}</th>
            </tr>
          </thead>
          <tbody>
            {members.map((entry) => (
              <BidsTableRow
                key={entry.memberId}
                entry={entry}
                context={rowContext}
              />
            ))}
          </tbody>
        </Table>
      ) : (
        <p>
          {memberSearch
            ? "Keine Mitglieder gefunden."
            : "Keine Mitglieder vorhanden."}
        </p>
      )}
      <TapirButton
        variant="primary"
        icon="done_all"
        text="Ausgewählte bestätigen"
        onClick={onConfirmBids}
        disabled={selectedBidIds.length === 0}
      />{" "}
      <TapirButton
        variant="primary"
        icon="handshake"
        text="Verträge aus ausgewählten Geboten"
        onClick={onOpenContractsModal}
        disabled={!canOpenContractsModal}
        tooltip={getContractsBlockReason(contractsBlockState)}
      />{" "}
      {!canOpenContractsModal && (
        <ContractsBlockHint
          state={contractsBlockState}
          onLockAverageBid={onLockAverageBid}
        />
      )}
      <TapirButton
        variant="outline-secondary"
        icon="download"
        text="CSV"
        href={`/bidding_rounds/api/${roundId}/export.csv`}
      />
      {contractsCreatedAt != null && (
        <TapirButton
          variant="outline-danger"
          icon="restart_alt"
          text="Alle zurücksetzen"
          onClick={onResetAll}
        />
      )}
    </CollapsibleCard>
  );
};

export default BidsTableCard;
