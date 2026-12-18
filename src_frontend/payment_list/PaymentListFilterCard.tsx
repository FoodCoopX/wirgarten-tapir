import React, { useEffect, useState } from "react";
import { Form } from "react-bootstrap";
import { PaymentListConfig, SelectOption } from "../api-client";
import FilterCard from "../components/FilterCard.tsx";
import TapirHelpButton from "../components/TapirHelpButton.tsx";
import { UrlQueryParamChanges } from "../hooks/useUrlQueryParams.ts";
import { STATUS_HELP } from "./helpTexts.ts";

const SEARCH_DELAY_MS = 300;
const FILTER_NAMES = ["member", "period", "month", "year", "status", "type"];

interface PaymentListFilterCardProps {
  config: PaymentListConfig;
  params: URLSearchParams;
  updateFilters: (changes: UrlQueryParamChanges) => void;
}

const PaymentListFilterCard: React.FC<PaymentListFilterCardProps> = ({
  config,
  params,
  updateFilters,
}) => {
  const [search, setSearch] = useState(params.get("search") ?? "");

  useEffect(() => {
    if (search === (params.get("search") ?? "")) return;

    const timeout = setTimeout(
      () => updateFilters({ search: search }),
      SEARCH_DELAY_MS,
    );
    return () => clearTimeout(timeout);
  }, [search]);

  function resetFilters() {
    setSearch("");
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
      filtersActive={
        search !== "" || FILTER_NAMES.some((name) => params.get(name))
      }
      onReset={resetFilters}
    >
      <Form.Group className={"mb-3"} controlId={"filter_search"}>
        <Form.Label>Suche</Form.Label>
        <Form.Control
          type={"search"}
          placeholder={"Name, E-Mail, IBAN, Verwendungszweck"}
          value={search}
          onChange={(event) => setSearch(event.target.value)}
        />
      </Form.Group>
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
      {buildSelect("type", "Zahlungstyp", config.types)}
    </FilterCard>
  );
};

export default PaymentListFilterCard;
