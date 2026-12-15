import React from "react";
import { Table } from "react-bootstrap";
import { SubscriptionListRow } from "../api-client";
import PlaceholderTableRows from "../components/PlaceholderTableRows.tsx";
import SortableTableHeader from "../components/SortableTableHeader.tsx";
import { FITTING_ROW_HEIGHT_PX } from "../hooks/useFittingPageSize.ts";
import { useStickyColumns } from "../hooks/useStickyColumns.ts";
import { formatCurrency } from "../utils/formatCurrency.ts";
import { formatDateNumeric } from "../utils/formatDateNumeric.ts";
import SubscriptionStatusIcon from "./SubscriptionStatusIcon.tsx";

const NB_COLUMNS = 11;
const CENTERED: React.CSSProperties = { textAlign: "center" };

interface SubscriptionListTableProps {
  rows: SubscriptionListRow[];
  loading: boolean;
  nbPlaceholderRows: number;
  trialPeriodEnabled: boolean;
  ordering: string | undefined;
  setOrdering: (ordering: string) => void;
  selectedSubscriptionId: string | undefined;
  onRowClicked: (row: SubscriptionListRow) => void;
  onRowDoubleClicked: (row: SubscriptionListRow) => void;
}

const SubscriptionListTable: React.FC<SubscriptionListTableProps> = ({
  rows,
  loading,
  nbPlaceholderRows,
  trialPeriodEnabled,
  ordering,
  setOrdering,
  selectedSubscriptionId,
  onRowClicked,
  onRowDoubleClicked,
}) => {
  const { headerRowRef, getStickyStyle } = useStickyColumns(3);

  return (
    <Table striped hover className={"text-nowrap mb-0"}>
      <thead className={"sticky-top"} style={{ zIndex: 2 }}>
        <tr ref={headerRowRef}>
          <th style={getStickyStyle(0)}></th>
          <SortableTableHeader
            field={"member__member_no"}
            ordering={ordering}
            setOrdering={setOrdering}
            style={getStickyStyle(1, CENTERED)}
          >
            #
          </SortableTableHeader>
          <SortableTableHeader
            field={"member__first_name"}
            ordering={ordering}
            setOrdering={setOrdering}
            style={getStickyStyle(2)}
          >
            Mitglied
          </SortableTableHeader>
          <SortableTableHeader
            field={"member__email"}
            ordering={ordering}
            setOrdering={setOrdering}
          >
            E-Mail-Adresse
          </SortableTableHeader>
          <SortableTableHeader
            field={"created_at"}
            ordering={ordering}
            setOrdering={setOrdering}
            style={CENTERED}
          >
            Abgeschlossen am
          </SortableTableHeader>
          <th style={CENTERED}>Vertragslaufzeit</th>
          <th style={CENTERED}>Vertrag</th>
          <th style={CENTERED}>Variante</th>
          <th style={CENTERED}>Menge</th>
          <th style={CENTERED}>Betrag</th>
          <th style={CENTERED}>Abholort</th>
        </tr>
      </thead>
      <tbody>
        {loading ? (
          <PlaceholderTableRows
            nbRows={nbPlaceholderRows}
            nbColumns={NB_COLUMNS}
            size={"lg"}
          />
        ) : (
          rows.map((row) => (
            <tr
              key={row.id}
              className={
                row.id === selectedSubscriptionId ? "table-primary" : undefined
              }
              style={{ cursor: "pointer", height: FITTING_ROW_HEIGHT_PX }}
              onClick={() => onRowClicked(row)}
              onDoubleClick={() => onRowDoubleClicked(row)}
            >
              <td style={getStickyStyle(0)}>
                <SubscriptionStatusIcon
                  row={row}
                  trialPeriodEnabled={trialPeriodEnabled}
                />
              </td>
              <td style={getStickyStyle(1, CENTERED)}>
                {row.memberNumber ?? "-"}
              </td>
              <td style={getStickyStyle(2)}>{row.memberName}</td>
              <td>{row.memberEmail}</td>
              <td style={CENTERED}>{formatDateNumeric(row.createdAt)}</td>
              <td style={CENTERED}>
                {formatDateNumeric(row.startDate)} -{" "}
                {formatDateNumeric(row.endDate)}
              </td>
              <td style={CENTERED}>{row.productTypeName}</td>
              <td style={CENTERED}>{row.productName}</td>
              <td style={CENTERED}>{row.quantity}</td>
              <td style={{ textAlign: "right" }}>
                {row.priceOverridden && (
                  <span
                    className={"material-icons align-middle me-1"}
                    style={{ color: "var(--bs-warning)", fontSize: "1.25em" }}
                    title={"Manuell editiert!"}
                  >
                    warning
                  </span>
                )}
                {formatCurrency(row.monthlyPrice)}
              </td>
              <td style={CENTERED}>{row.pickupLocationName}</td>
            </tr>
          ))
        )}
      </tbody>
    </Table>
  );
};

export default SubscriptionListTable;
