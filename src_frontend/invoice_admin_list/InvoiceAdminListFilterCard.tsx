import React from "react";
import { Form } from "react-bootstrap";
import { InvoiceAdminListConfig, SelectOption } from "../api-client";
import FilterCard from "../components/FilterCard.tsx";
import TapirHelpButton from "../components/TapirHelpButton.tsx";
import { UrlQueryParamChanges } from "../hooks/useUrlQueryParams.ts";
import { STATUS_HELP } from "./helpTexts.ts";

const FILTER_NAMES = ["member", "period", "month", "year", "status"];

interface InvoiceAdminListFilterCardProps {
  config: InvoiceAdminListConfig;
  params: URLSearchParams;
  updateFilters: (changes: UrlQueryParamChanges) => void;
}

const InvoiceAdminListFilterCard: React.FC<InvoiceAdminListFilterCardProps> = ({
  config,
  params,
  updateFilters,
}) => {
  function resetFilters() {
    updateFilters(
      Object.fromEntries(FILTER_NAMES.map((name) => [name, undefined])),
    );
  }

  function buildSelect(
    name: string,
    label: React.ReactNode,
    options: SelectOption[],
  ) {
    return (
      <Form.Group className={"mb-3"} controlId={`filter_${name}`}>
        <Form.Label>
          <span className={"d-inline-flex align-items-center gap-1"}>
            {label}
          </span>
        </Form.Label>
        <Form.Select
          value={params.get(name) ?? ""}
          onChange={(event) => updateFilters({ [name]: event.target.value })}
        >
          <option value={""}>Alle</option>
          {options.map((option) => (
            <option key={option.id} value={option.id}>
              {option.label}
            </option>
          ))}
        </Form.Select>
      </Form.Group>
    );
  }

  return (
    <FilterCard
      filtersActive={FILTER_NAMES.some((name) => params.get(name))}
      onReset={resetFilters}
    >
      {buildSelect("member", "Mitglied", config.members)}
      {buildSelect("period", "Vertragsperiode", config.periods)}
      {buildSelect("month", "Monat", config.months)}
      {buildSelect("year", "Jahr", config.years)}
      {buildSelect(
        "status",
        <>
          Status{" "}
          <TapirHelpButton
            text={STATUS_HELP}
            buttonSize={"sm"}
            icon={"help_outline"}
          />
        </>,
        config.statuses,
      )}
    </FilterCard>
  );
};

export default InvoiceAdminListFilterCard;
