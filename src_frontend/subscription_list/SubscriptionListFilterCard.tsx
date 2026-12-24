import React, { ReactNode, useEffect, useState } from "react";
import { Alert, Form } from "react-bootstrap";
import {
  AdminSubscriptionChangeMemberSummary,
  SelectOption,
  SubscriptionListConfig,
} from "../api-client";
import FilterCard from "../components/FilterCard.tsx";
import MemberSearchHelpButton from "../components/MemberSearchHelpButton.tsx";
import MembershipTypeFilterHelpButton from "../components/MembershipTypeFilterHelpButton.tsx";
import { UrlQueryParamChanges } from "../hooks/useUrlQueryParams.ts";

const SEARCH_DELAY_MS = 300;

const CHECKBOX_FILTERS = [
  {
    name: "show_only_trial_period",
    label: "Nur Verträge in der Probezeit anzeigen",
  },
  {
    name: "show_only_price_override_zero",
    label: "Nur Beitragsbefreite Verträge anzeigen",
  },
  {
    name: "show_only_ended_contracts",
    label: "Innerhalb der Vertragsperiode beendete Verträge anzeigen",
  },
  {
    name: "show_only_manual_trial_period",
    label:
      "Nur Verträge mit manuell deaktivierter Probezeit oder manuell festgelegter Probezeit-Dauer anzeigen",
  },
];
const FILTER_NAMES = [
  "search",
  "member",
  "pickup_location",
  "product__type",
  "price_mode",
  "product",
  "membership_type",
  ...CHECKBOX_FILTERS.map((filter) => filter.name),
];

interface SubscriptionListFilterCardProps {
  config: SubscriptionListConfig;
  params: URLSearchParams;
  updateFilters: (changes: UrlQueryParamChanges) => void;
  filteredMember: AdminSubscriptionChangeMemberSummary | null | undefined;
}

const SubscriptionListFilterCard: React.FC<SubscriptionListFilterCardProps> = ({
  config,
  params,
  updateFilters,
  filteredMember,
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
    buildChanges = (value: string): UrlQueryParamChanges => ({ [name]: value }),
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
          onChange={(event) => updateFilters(buildChanges(event.target.value))}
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
      <Form.Group className={"mb-3"} controlId={"filter_period"}>
        <Form.Label>Vertragsperiode</Form.Label>
        <Form.Select
          value={params.get("period") ?? config.defaultPeriodId ?? ""}
          onChange={(event) => updateFilters({ period: event.target.value })}
        >
          {config.periods.map((period) => (
            <option key={period.id} value={period.id}>
              {period.label}
            </option>
          ))}
        </Form.Select>
      </Form.Group>
      {params.get("member") && (
        <Alert
          variant={"info"}
          dismissible
          onClose={() => updateFilters({ member: undefined })}
        >
          Nur Verträge von {filteredMember?.displayName ?? "…"}
        </Alert>
      )}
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
      {buildSelect(
        "product__type",
        "Produktanteil",
        config.productTypes,
        (productTypeId) => ({
          product__type: productTypeId,
          product: undefined,
        }),
      )}
      {buildSelect("price_mode", "Vertragsart", config.priceModes)}
      {buildSelect(
        "product",
        "Variante",
        config.products.filter(
          (product) =>
            !params.get("product__type") ||
            product.productTypeId === params.get("product__type"),
        ),
      )}
      {buildSelect(
        "membership_type",
        "Mitgliedschafts-Typ",
        config.membershipTypes,
        undefined,
        <MembershipTypeFilterHelpButton options={config.membershipTypes} />,
      )}
      {CHECKBOX_FILTERS.map((filter) => (
        <Form.Check
          key={filter.name}
          id={`filter_${filter.name}`}
          className={"mb-2"}
          type={"checkbox"}
          label={filter.label}
          checked={params.get(filter.name) === "true"}
          onChange={(event) =>
            updateFilters({
              [filter.name]: event.target.checked ? "true" : undefined,
            })
          }
        />
      ))}
    </FilterCard>
  );
};

export default SubscriptionListFilterCard;
