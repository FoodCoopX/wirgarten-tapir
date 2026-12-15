import React from "react";
import { Table } from "react-bootstrap";
import { MemberListRow } from "../api-client";
import PlaceholderTableRows from "../components/PlaceholderTableRows.tsx";
import SortableTableHeader from "../components/SortableTableHeader.tsx";
import { FITTING_ROW_HEIGHT_PX } from "../hooks/useFittingPageSize.ts";
import { useStickyColumns } from "../hooks/useStickyColumns.ts";
import { formatCurrency } from "../utils/formatCurrency.ts";
import { formatDateNumeric } from "../utils/formatDateNumeric.ts";

const CENTERED: React.CSSProperties = { textAlign: "center" };
const RIGHT: React.CSSProperties = { textAlign: "right" };

interface MemberListTableProps {
  rows: MemberListRow[];
  loading: boolean;
  nbPlaceholderRows: number;
  showCoopShares: boolean;
  showDeposits: boolean;
  ordering: string | undefined;
  setOrdering: (ordering: string) => void;
  selectedMemberId: string | undefined;
  onRowClicked: (row: MemberListRow) => void;
  onRowDoubleClicked: (row: MemberListRow) => void;
}

const MemberListTable: React.FC<MemberListTableProps> = ({
  rows,
  loading,
  nbPlaceholderRows,
  showCoopShares,
  showDeposits,
  ordering,
  setOrdering,
  selectedMemberId,
  onRowClicked,
  onRowDoubleClicked,
}) => {
  const { headerRowRef, getStickyStyle } = useStickyColumns(3);
  const nbColumns = 10 + (showCoopShares ? 1 : 0) + (showDeposits ? 1 : 0);

  function buildSortableHeader(
    field: string,
    label: string,
    style?: React.CSSProperties,
  ) {
    return (
      <SortableTableHeader
        field={field}
        ordering={ordering}
        setOrdering={setOrdering}
        style={style}
      >
        {label}
      </SortableTableHeader>
    );
  }

  function buildWarningIcon(title: string) {
    return (
      <span
        className={"material-icons align-middle me-1"}
        style={{ color: "var(--bs-warning)", fontSize: "1.25em" }}
        title={title}
      >
        warning
      </span>
    );
  }

  function buildContribution(row: MemberListRow) {
    if (!row.currentContribution && !row.futureContributionAmount) {
      return "-";
    }
    return (
      <>
        {row.currentContribution ? (
          <div>
            {row.futureContributionAmount ? <small>Aktuell: </small> : null}
            {formatCurrency(row.currentContribution)}
          </div>
        ) : null}
        {row.futureContributionAmount ? (
          <div>
            <small>
              Ab {formatDateNumeric(row.futureContributionStartDate)}:{" "}
            </small>
            {formatCurrency(row.futureContributionAmount)}
          </div>
        ) : null}
      </>
    );
  }

  return (
    <Table striped hover className={"text-nowrap mb-0"}>
      <thead className={"sticky-top"} style={{ zIndex: 2 }}>
        <tr ref={headerRowRef}>
          {buildSortableHeader("member_no", "#", getStickyStyle(0, CENTERED))}
          {buildSortableHeader(
            "first_name_sort_key",
            "Vorname",
            getStickyStyle(1),
          )}
          {buildSortableHeader(
            "last_name_sort_key",
            "Nachname",
            getStickyStyle(2),
          )}
          {buildSortableHeader("email", "E-Mail-Adresse")}
          <th>Telefon</th>
          {showCoopShares &&
            buildSortableHeader(
              "coop_shares_total_value",
              "Geschäftsguthaben",
              RIGHT,
            )}
          {showDeposits && <th style={RIGHT}>Vereinseinlage</th>}
          {buildSortableHeader("monthly_payment", "Umsatz/Monat", RIGHT)}
          {buildSortableHeader(
            "current_member_contribution",
            "Solidarbeitrag",
            RIGHT,
          )}
          <th>Abholort</th>
          {buildSortableHeader("organisation_entry_date", "Eintritt", CENTERED)}
          {buildSortableHeader("organisation_exit_date", "Ausstieg", CENTERED)}
        </tr>
      </thead>
      <tbody>
        {loading ? (
          <PlaceholderTableRows
            nbRows={nbPlaceholderRows}
            nbColumns={nbColumns}
            size={"lg"}
          />
        ) : (
          rows.map((row) => (
            <tr
              key={row.id}
              className={
                row.id === selectedMemberId ? "table-primary" : undefined
              }
              style={{ cursor: "pointer", height: FITTING_ROW_HEIGHT_PX }}
              onClick={() => onRowClicked(row)}
              onDoubleClick={() => onRowDoubleClicked(row)}
            >
              <td style={getStickyStyle(0, CENTERED)}>
                {row.memberNumber ?? "-"}
              </td>
              <td style={getStickyStyle(1)}>{row.firstName}</td>
              <td style={getStickyStyle(2)}>{row.lastName}</td>
              <td>
                {!row.emailVerified && buildWarningIcon("Nicht verifiziert!")}
                {row.email}
              </td>
              <td>{row.phoneNumber}</td>
              {showCoopShares && (
                <td style={RIGHT}>
                  {formatCurrency(row.coopSharesTotalValue ?? 0)}
                </td>
              )}
              {showDeposits && (
                <td style={RIGHT}>
                  <span title={"Vereinbart"}>
                    {formatCurrency(row.depositAgreed ?? 0)}
                  </span>{" "}
                  <small
                    className={"text-muted"}
                    title={"Exportiert oder erhalten"}
                  >
                    ({formatCurrency(row.depositExported ?? 0)})
                  </small>
                  {row.depositAgreementRequested && (
                    <span
                      className={"material-icons align-middle fs-6 ms-1"}
                      title={"Individuelle Vereinbarung angefragt"}
                      aria-label={"Individuelle Vereinbarung angefragt"}
                    >
                      pending_actions
                    </span>
                  )}
                </td>
              )}
              <td style={RIGHT}>{formatCurrency(row.monthlyPayment)}</td>
              <td style={RIGHT}>{buildContribution(row)}</td>
              <td>
                {row.pickupLocationName}
                {row.hasPickupLocationWithoutSubscription &&
                  buildWarningIcon(
                    "Mitglied hat Verteilstation zugewiesen, aber keinen Erntevertrag",
                  )}
              </td>
              <td style={CENTERED}>
                {formatDateNumeric(row.entryDate) || "-"}
              </td>
              <td style={CENTERED}>{formatDateNumeric(row.exitDate) || "-"}</td>
            </tr>
          ))
        )}
      </tbody>
    </Table>
  );
};

export default MemberListTable;
