import React from "react";
import { Form } from "react-bootstrap";

import TapirButton from "../../components/TapirButton.tsx";
import { formatEuro } from "../../utils/resultsFormat.ts";
import type { BidMemberSelection, BiddingRoundMemberRow } from "../types.ts";
import {
  bidAmountAtPosition,
  bidAmountForLevel,
  renderContractItems,
  renderMemberItems,
} from "../utils/bidFormatting.ts";
import { roundUpToStep } from "../utils/financingProjection.ts";

export interface BidsTableRowContext {
  isBidRange: boolean;
  bidLevels: number;
  bidRangePosition: number;
  surchargeOnBids: boolean;
  surchargeFactor: number;
  averageBidRounding: number;
  selectedBidIds: string[];
  selectedAutoRenewedMemberIds: string[];
  onToggleBid: (bidId: string | null) => void;
  onToggleAutoRenewedMember: (memberId: string) => void;
  onCreateBid: (member?: BidMemberSelection) => void;
  onEditBid: (entry: BiddingRoundMemberRow) => void;
  onDeleteBid: (entry: BiddingRoundMemberRow) => void;
}

function getEffectiveMonthly(
  entry: BiddingRoundMemberRow,
  context: BidsTableRowContext,
): number | null {
  if (!entry.bid) {
    return null;
  }
  return roundUpToStep(
    bidAmountAtPosition(
      entry.bid,
      context.bidRangePosition,
      context.surchargeOnBids,
      context.surchargeFactor,
      context.isBidRange,
    ) ?? 0,
    context.averageBidRounding,
  );
}

function renderStatusBadge(entry: BiddingRoundMemberRow): React.ReactNode {
  if (entry.hasBid) {
    return <span className="badge bg-success">{"Gebot"}</span>;
  }
  if (entry.isAutoRenewed) {
    return <span className="badge bg-info text-dark">{"Auto-verlängert"}</span>;
  }
  return <span className="badge bg-secondary">{"Kein Gebot"}</span>;
}

function renderItems(entry: BiddingRoundMemberRow): string {
  if (entry.hasBid) {
    return renderMemberItems(entry.bid);
  }
  if (entry.isAutoRenewed) {
    return renderContractItems(entry.autoRenewedItems ?? []);
  }
  return "–";
}

function renderBidAmounts(
  bid: NonNullable<BiddingRoundMemberRow["bid"]>,
  isBidRange: boolean,
  bidLevels: number,
): string {
  const levels: readonly (1 | 2 | 3)[] = isBidRange
    ? [1, 2]
    : Array.from({ length: bidLevels }, (_, index) => (index + 1) as 1 | 2 | 3);
  return levels
    .map((level) => formatEuro(bidAmountForLevel(bid, level, isBidRange)))
    .join(" / ");
}

function renderAmounts(
  entry: BiddingRoundMemberRow,
  context: BidsTableRowContext,
) {
  if (entry.bid) {
    return renderBidAmounts(entry.bid, context.isBidRange, context.bidLevels);
  }
  if (entry.isAutoRenewed) {
    return formatEuro(entry.autoRenewedAmountPerMonth);
  }
  return "–";
}

function renderAmountPerMonth(
  entry: BiddingRoundMemberRow,
  effectiveMonthly: number | null,
): React.ReactNode {
  if (effectiveMonthly !== null) {
    return (
      <>
        <div>
          {formatEuro(effectiveMonthly)} {"/ Monat"}
        </div>
        <div>
          {formatEuro(effectiveMonthly * 12)} {"/ Jahr"}
        </div>
      </>
    );
  }
  if (entry.isAutoRenewed) {
    return (
      <>
        <div>
          {formatEuro(entry.autoRenewedAmountPerMonth)} {"/ Monat"}
        </div>
        <div>
          {formatEuro(entry.autoRenewedAmountPerYear)} {"/ Jahr"}
        </div>
      </>
    );
  }
  return "–";
}

function renderPickupLocation(entry: BiddingRoundMemberRow): string {
  if (entry.bid) {
    return entry.bid.pickupLocationName || "–";
  }
  if (entry.isAutoRenewed) {
    return entry.autoRenewedPickupLocationName || "–";
  }
  return "–";
}

function renderUpdatedAt(entry: BiddingRoundMemberRow): string {
  if (!entry.bid?.updatedAt) {
    return "–";
  }
  return new Date(entry.bid.updatedAt).toLocaleDateString("de-DE");
}

function renderConfirmation(entry: BiddingRoundMemberRow): React.ReactNode {
  if (!entry.bid) {
    return null;
  }
  if (entry.bid.adminConfirmed) {
    return (
      <span className="text-success" title={"Admin-bestätigt"}>
        {"✓"}
      </span>
    );
  }
  return <span className="badge bg-warning text-dark">{"unbestätigt"}</span>;
}

function renderStatus(entry: BiddingRoundMemberRow): React.ReactNode {
  return (
    <>
      {entry.bid?.enteredByAdmin && (
        <span className="badge bg-secondary me-1">{"von Admin erfasst"}</span>
      )}
      {renderConfirmation(entry)}
    </>
  );
}

function renderActions(
  entry: BiddingRoundMemberRow,
  context: BidsTableRowContext,
): React.ReactNode {
  if (!entry.bid) {
    return (
      <TapirButton
        variant="outline-primary"
        size="sm"
        icon="add"
        text="Gebot erfassen"
        onClick={() =>
          context.onCreateBid({
            memberId: entry.memberId,
            memberName: entry.memberName,
          })
        }
      />
    );
  }
  return (
    <div className="d-flex flex-row gap-1">
      <TapirButton
        variant="outline-primary"
        size="sm"
        icon="edit"
        text="Bearbeiten"
        onClick={() => context.onEditBid(entry)}
      />
      <TapirButton
        variant="outline-danger"
        size="sm"
        icon="delete"
        text="Löschen"
        onClick={() => context.onDeleteBid(entry)}
      />
    </div>
  );
}

const BidsTableRow: React.FC<{
  entry: BiddingRoundMemberRow;
  context: BidsTableRowContext;
}> = ({ entry, context }) => {
  const effectiveMonthly = getEffectiveMonthly(entry, context);

  return (
    <tr>
      <td>
        {entry.bid && (
          <Form.Check
            checked={context.selectedBidIds.includes(entry.bid.id)}
            onChange={() => context.onToggleBid(entry.bid?.id ?? null)}
          />
        )}
        {!entry.hasBid && entry.isAutoRenewed && (
          <Form.Check
            checked={context.selectedAutoRenewedMemberIds.includes(
              entry.memberId,
            )}
            onChange={() => context.onToggleAutoRenewedMember(entry.memberId)}
          />
        )}
      </td>
      <td>
        <a href={`/tapir/members/${entry.memberId}`}>{entry.memberName}</a>
      </td>
      <td>{renderStatusBadge(entry)}</td>
      <td>{renderItems(entry)}</td>
      <td>{renderAmounts(entry, context)}</td>
      <td>{renderAmountPerMonth(entry, effectiveMonthly)}</td>
      <td>{renderPickupLocation(entry)}</td>
      <td>{renderUpdatedAt(entry)}</td>
      <td>{renderStatus(entry)}</td>
      <td>{renderActions(entry, context)}</td>
    </tr>
  );
};

export default BidsTableRow;
