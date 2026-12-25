import React from "react";
import { Table } from "react-bootstrap";
import type {
  PickupListForLocation,
  PickupLocation,
} from "../../../api-client/models";
import "../../styles/bakery_styles.css";
import { BakerySpinner } from "../BakerySpinner";
import { ActionButtons } from "./ActionButtons";
import { LoadFailedAlert } from "./LoadFailedAlert";
import { SectionToggle } from "./SectionToggle";

interface PickupListSectionProps {
  isOpen: boolean;
  onToggle: () => void;
  isLoading: boolean;
  loadFailed: boolean;
  hasPreview: boolean;
  dayPickupLocations: PickupLocation[];
  selectedLocation: string;
  onPickupLocationChange: (id: string) => void;
  pickupListData: PickupListForLocation | null;
  checkedMembers: Record<string, boolean>;
  onCheckToggle: (memberId: string) => void;
  pdfUrl: string | null;
  allPdfUrl: string;
  onEmail: () => void;
}

export const PickupListSection: React.FC<PickupListSectionProps> = ({
  isOpen,
  onToggle,
  isLoading,
  loadFailed,
  hasPreview,
  dayPickupLocations,
  selectedLocation,
  onPickupLocationChange,
  pickupListData,
  checkedMembers,
  onCheckToggle,
  pdfUrl,
  allPdfUrl,
  onEmail,
}) => (
  <div>
    <SectionToggle
      isOpen={isOpen}
      onToggle={onToggle}
      title="Abholliste"
      icon="local_shipping"
    />
    <p className="text-muted small mb-2">Brote pro Mitglied am Abholort</p>

    {isOpen && (
      <>
        <div className="mb-3">
          <select
            className="form-select form-select-sm"
            value={selectedLocation}
            onChange={(e) => onPickupLocationChange(e.target.value)}
          >
            <option value="">Abholort auswählen...</option>
            {dayPickupLocations.map((pl) => (
              <option key={pl.id ?? ""} value={pl.id ?? ""}>
                {pl.name}
              </option>
            ))}
          </select>
        </div>
        <ActionButtons
          pdfUrl={pdfUrl}
          label="Abholliste"
          hasPreview={hasPreview}
          onEmail={onEmail}
        />
        <div className="mt-2">
          <a
            href={allPdfUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="btn btn-sm dark-brown-button w-100 text-decoration-none"
          >
            <span
              className="material-icons me-2"
              style={{ fontSize: "16px", verticalAlign: "middle" }}
            >
              picture_as_pdf
            </span>
            <span>Alle Abhollisten als ein PDF</span>
          </a>
        </div>

        {isLoading ? (
          <div className="text-center py-3">
            <BakerySpinner className="spinner-border-sm spinner-bakery-primary" />
            <p className="mt-1 text-muted small">Lade Abholliste...</p>
          </div>
        ) : loadFailed ? (
          <LoadFailedAlert name="Abhollisten" />
        ) : selectedLocation && pickupListData?.entries?.length ? (
          <>
            <Table
              responsive
              size="sm"
              bordered
              className="mb-3 mt-3"
              style={{ fontSize: "0.8rem" }}
            >
              <thead className="table-header-bakery">
                <tr>
                  <th className="text-center" style={{ width: "30px" }}>
                    #
                  </th>
                  <th>Name</th>
                  <th className="text-center" style={{ width: "40px" }}>
                    Σ
                  </th>
                  <th className="text-center" style={{ width: "30px" }}>
                    <span
                      className="material-icons"
                      style={{ fontSize: "14px" }}
                    >
                      check
                    </span>
                  </th>
                  {pickupListData.breadNames.map((name) => (
                    <th key={name} className="text-center th-vertical">
                      {name}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {pickupListData.entries.map((entry, index) => {
                  const {
                    memberId,
                    memberName,
                    total,
                    breadCounts,
                    breadPreferred,
                  } = entry;
                  const isChecked = checkedMembers[memberId] || false;

                  return (
                    <tr
                      key={memberId}
                      className={isChecked ? "checked-row" : ""}
                    >
                      <td className="text-center text-muted">{index + 1}</td>
                      <td style={{ fontSize: "0.8rem", whiteSpace: "nowrap" }}>
                        {memberName}
                      </td>
                      <td className="text-center">
                        <strong className="text-bakery-primary-darker">
                          {total}
                        </strong>
                      </td>
                      <td className="text-center">
                        <input
                          type="checkbox"
                          className="form-check-input"
                          checked={isChecked}
                          onChange={() => onCheckToggle(memberId)}
                          style={{ cursor: "pointer" }}
                        />
                      </td>
                      {pickupListData.breadNames.map((name) => {
                        const count = breadCounts[name] || 0;
                        const preferred = breadPreferred[name] || false;
                        return (
                          <td
                            key={name}
                            className={`text-center ${preferred ? "bg-bakery-checked" : ""} ${count > 0 ? "" : "text-bakery-light"}`}
                          >
                            {count > 0 ? count : preferred ? "" : "—"}
                          </td>
                        );
                      })}
                    </tr>
                  );
                })}
                <tr className="total-row-brown fw-bold">
                  <td />
                  <td>Gesamt</td>
                  <td className="text-center">{pickupListData.grandTotal}</td>
                  <td />
                  {pickupListData.breadNames.map((name) => (
                    <td key={name} className="text-center">
                      {pickupListData.breadTotals[name] || 0}
                    </td>
                  ))}
                </tr>
              </tbody>
            </Table>
            <div
              className="d-flex align-items-center gap-2 mb-2"
              style={{ fontSize: "0.75rem" }}
            >
              <span
                className="bg-bakery-checked border border-bakery-checked"
                style={{
                  display: "inline-block",
                  width: "14px",
                  height: "14px",
                }}
              />
              <span className="text-muted">
                = Lieblingsbrot, noch ein Brot frei wählbar
              </span>
            </div>
          </>
        ) : selectedLocation ? (
          <p className="text-muted small text-center py-2">
            Keine Brotbestellungen für diesen Abholort.
          </p>
        ) : null}
      </>
    )}
  </div>
);
