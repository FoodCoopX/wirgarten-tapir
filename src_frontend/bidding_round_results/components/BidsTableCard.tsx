import React from "react";
import { Form, Table } from "react-bootstrap";

import TapirButton from "../../components/TapirButton.tsx";
import { interpolate } from "../../utils/interpolate.ts";
import { formatEuro, levelFromPosition } from "../../utils/resultsFormat.ts";
import type { BidMemberSelection, BiddingRoundMemberRow } from "../types.ts";
import {
  bidAmountAtPosition,
  bidAmountForLevel,
  renderContractItems,
  renderMemberItems,
} from "../utils/bidFormatting.ts";
import { roundUpToStep } from "../utils/financingProjection.ts";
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
            {members.map((entry) => {
              const effectiveMonthly = entry.bid
                ? roundUpToStep(
                    bidAmountAtPosition(
                      entry.bid,
                      bidRangePosition,
                      surchargeOnBids,
                      surchargeFactor,
                      isBidRange,
                    ) ?? 0,
                    averageBidRounding,
                  )
                : null;
              return (
                <tr key={entry.memberId}>
                  <td>
                    {entry.bid && (
                      <Form.Check
                        checked={selectedBidIds.includes(entry.bid.id)}
                        onChange={() => onToggleBid(entry.bid?.id ?? null)}
                      />
                    )}
                    {!entry.hasBid && entry.isAutoRenewed && (
                      <Form.Check
                        checked={selectedAutoRenewedMemberIds.includes(
                          entry.memberId,
                        )}
                        onChange={() =>
                          onToggleAutoRenewedMember(entry.memberId)
                        }
                      />
                    )}
                  </td>
                  <td>
                    <a href={`/tapir/members/${entry.memberId}`}>
                      {entry.memberName}
                    </a>
                  </td>
                  <td>
                    {entry.hasBid ? (
                      <span className="badge bg-success">{"Gebot"}</span>
                    ) : entry.isAutoRenewed ? (
                      <span className="badge bg-info text-dark">
                        {"Auto-verlängert"}
                      </span>
                    ) : (
                      <span className="badge bg-secondary">{"Kein Gebot"}</span>
                    )}
                  </td>
                  <td>
                    {entry.hasBid
                      ? renderMemberItems(entry.bid)
                      : entry.isAutoRenewed
                        ? renderContractItems(entry.autoRenewedItems ?? [])
                        : "–"}
                  </td>
                  <td>
                    {entry.bid
                      ? (isBidRange
                          ? ([1, 2] as const)
                          : Array.from(
                              { length: bidLevels },
                              (_, i) => (i + 1) as 1 | 2 | 3,
                            )
                        )
                          .map((level) =>
                            formatEuro(
                              bidAmountForLevel(entry.bid, level, isBidRange),
                            ),
                          )
                          .join(" / ")
                      : entry.isAutoRenewed
                        ? formatEuro(entry.autoRenewedAmountPerMonth)
                        : "–"}
                  </td>
                  <td>
                    {effectiveMonthly !== null ? (
                      <>
                        <div>
                          {formatEuro(effectiveMonthly)} {"/ Monat"}
                        </div>
                        <div>
                          {formatEuro(effectiveMonthly * 12)} {"/ Jahr"}
                        </div>
                      </>
                    ) : entry.isAutoRenewed ? (
                      <>
                        <div>
                          {formatEuro(entry.autoRenewedAmountPerMonth)}{" "}
                          {"/ Monat"}
                        </div>
                        <div>
                          {formatEuro(entry.autoRenewedAmountPerYear)}{" "}
                          {"/ Jahr"}
                        </div>
                      </>
                    ) : (
                      "–"
                    )}
                  </td>
                  <td>
                    {entry.bid ? (
                      <>
                        <div>{entry.bid.pickupLocationName || "–"}</div>
                      </>
                    ) : entry.isAutoRenewed ? (
                      entry.autoRenewedPickupLocationName || "–"
                    ) : (
                      "–"
                    )}
                  </td>
                  <td>
                    {entry.bid?.updatedAt
                      ? new Date(entry.bid.updatedAt).toLocaleDateString(
                          "de-DE",
                        )
                      : "–"}
                  </td>
                  <td>
                    {entry.bid?.enteredByAdmin && (
                      <span className="badge bg-secondary me-1">
                        {"von Admin erfasst"}
                      </span>
                    )}
                    {entry.bid?.adminConfirmed ? (
                      <span className="text-success" title={"Admin-bestätigt"}>
                        {"✓"}
                      </span>
                    ) : (
                      entry.bid && (
                        <span className="badge bg-warning text-dark">
                          {"unbestätigt"}
                        </span>
                      )
                    )}
                  </td>
                  <td>
                    {entry.bid ? (
                      <div className="d-flex flex-row gap-1">
                        <TapirButton
                          variant="outline-primary"
                          size="sm"
                          icon="edit"
                          text="Bearbeiten"
                          onClick={() => onEditBid(entry)}
                        />
                        <TapirButton
                          variant="outline-danger"
                          size="sm"
                          icon="delete"
                          text="Löschen"
                          onClick={() => onDeleteBid(entry)}
                        />
                      </div>
                    ) : (
                      <TapirButton
                        variant="outline-primary"
                        size="sm"
                        icon="add"
                        text="Gebot erfassen"
                        onClick={() =>
                          onCreateBid({
                            memberId: entry.memberId,
                            memberName: entry.memberName,
                          })
                        }
                      />
                    )}
                  </td>
                </tr>
              );
            })}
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
        tooltip={
          !includeAutoRenewed
            ? "Aktiviere „Automatisch verlängerte Verträge berücksichtigen“, bevor du Verträge erzeugst."
            : !averageBidLocked
              ? "Sperre das Durchschnittsgebot, bevor du Verträge erzeugst."
              : !hasContractSelection
                ? "Wähle zuerst mindestens ein Gebot oder einen automatisch verlängerten Vertrag aus."
                : undefined
        }
      />{" "}
      {!canOpenContractsModal &&
        (!includeAutoRenewed ? (
          <span className="text-danger small">
            {
              "Aktiviere „Automatisch verlängerte Verträge berücksichtigen“, bevor du Verträge erzeugst."
            }
          </span>
        ) : !averageBidLocked ? (
          <TapirButton
            variant="link"
            size="sm"
            className="p-0 align-baseline"
            icon="lock"
            text="Sperre das Durchschnittsgebot, bevor du Verträge erzeugst."
            onClick={onLockAverageBid}
          />
        ) : (
          <span className="text-danger small">
            {
              "Wähle zuerst mindestens ein Gebot oder einen automatisch verlängerten Vertrag aus."
            }
          </span>
        ))}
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
