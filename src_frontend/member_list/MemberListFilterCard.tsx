import React, { ReactNode, useEffect, useState } from "react";
import { Form } from "react-bootstrap";
import {
  ContractStatusFilterStateEnum,
  MemberListConfig,
  SelectOption,
} from "../api-client";
import FilterCard from "../components/FilterCard.tsx";
import MemberSearchHelpButton from "../components/MemberSearchHelpButton.tsx";
import MembershipTypeFilterHelpButton from "../components/MembershipTypeFilterHelpButton.tsx";
import { UrlQueryParamChanges } from "../hooks/useUrlQueryParams.ts";

const SEARCH_DELAY_MS = 300;
const EMAIL_VERIFIED_OPTIONS: SelectOption[] = [
  { id: "true", label: "Ja" },
  { id: "false", label: "Nein" },
];
const FILTER_NAMES = [
  "search",
  "pickup_location",
  "contract_status",
  "email_verified",
  "membership_type",
  "deposit_status",
];

interface MemberListFilterCardProps {
  config: MemberListConfig;
  params: URLSearchParams;
  updateFilters: (changes: UrlQueryParamChanges) => void;
}

const MemberListFilterCard: React.FC<MemberListFilterCardProps> = ({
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
    label: string,
    options: SelectOption[],
    disabledReason?: string,
    helpButton?: ReactNode,
  ) {
    return (
      <Form.Group className={"mb-3"} controlId={`filter_${name}`}>
        <div className={"d-flex align-items-center gap-2 mb-2"}>
          <Form.Label className={"mb-0"}>{label}</Form.Label>
          {helpButton}
        </div>
        <Form.Select
          value={params.get(name) ?? ""}
          onChange={(event) => updateFilters({ [name]: event.target.value })}
          disabled={disabledReason !== undefined}
          title={disabledReason}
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
        <div className={"d-flex align-items-center gap-2 mb-2"}>
          <Form.Label className={"mb-0"}>Suche</Form.Label>
          <MemberSearchHelpButton />
        </div>
        <Form.Control
          type={"search"}
          placeholder={"Name, E-Mail, Mitgliedsnr."}
          value={search}
          onChange={(event) => setSearch(event.target.value)}
        />
      </Form.Group>
      {buildSelect("pickup_location", "Abholort", config.pickupLocations)}
      {config.contractStatusFilterState !==
        ContractStatusFilterStateEnum.Hidden &&
        buildSelect(
          "contract_status",
          "Verträge verlängert",
          config.contractStatuses,
          config.contractStatusFilterState ===
            ContractStatusFilterStateEnum.Disabled
            ? "Es gibt noch keine neue Vertragsperiode!"
            : undefined,
        )}
      {buildSelect(
        "email_verified",
        "Email verifiziert",
        EMAIL_VERIFIED_OPTIONS,
      )}
      {config.membershipTypes.length > 0 &&
        buildSelect(
          "membership_type",
          "Mitgliedschafts-Typ",
          config.membershipTypes,
          undefined,
          <MembershipTypeFilterHelpButton options={config.membershipTypes} />,
        )}
      {config.showDeposits &&
        buildSelect("deposit_status", "Einlagenstatus", config.depositStatuses)}
    </FilterCard>
  );
};

export default MemberListFilterCard;
