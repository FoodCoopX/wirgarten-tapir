import React, { useEffect, useRef, useState } from "react";
import { ButtonGroup, Card } from "react-bootstrap";
import {
  SubscriptionListConfig,
  SubscriptionListPage,
  SubscriptionListRow,
  SubscriptionsApi,
  SubscriptionsApiSubscriptionListRetrieveMembershipTypeEnum,
  SubscriptionsApiSubscriptionListRetrieveOEnum,
  SubscriptionsApiSubscriptionListRetrieveRequest,
} from "../api-client";
import TapirButton from "../components/TapirButton.tsx";
import TapirToastContainer from "../components/TapirToastContainer.tsx";
import BootstrapPagination from "../components/pagination/BootstrapPagination.tsx";
import { useApi } from "../hooks/useApi.ts";
import { useFittingPageSize } from "../hooks/useFittingPageSize.ts";
import {
  UrlQueryParamChanges,
  useUrlQueryParams,
} from "../hooks/useUrlQueryParams.ts";
import { ToastData } from "../types/ToastData.ts";
import { handleRequestError } from "../utils/handleRequestError.ts";
import AdminSubscriptionAdditionButton from "./AdminSubscriptionAdditionButton.tsx";
import AdminSubscriptionChangeButton from "./AdminSubscriptionChangeButton.tsx";
import SubscriptionChangeDatesButton from "./SubscriptionChangeDatesButton.tsx";
import SubscriptionChangePriceButton from "./SubscriptionChangePriceButton.tsx";
import SubscriptionListFilterCard from "./SubscriptionListFilterCard.tsx";
import SubscriptionListTable from "./SubscriptionListTable.tsx";
import SubscriptionTrialPeriodButton from "./SubscriptionTrialPeriodButton.tsx";

const EXPORT_URL = "/tapir/contracts/exportoverview";
const NON_FILTER_PARAMS = ["page", "contract"];

function buildListRequest(
  query: URLSearchParams,
  pageSize: number,
): SubscriptionsApiSubscriptionListRetrieveRequest {
  const getText = (name: string) => query.get(name) ?? undefined;
  const getBoolean = (name: string) =>
    query.get(name) === "true" ? true : undefined;

  return {
    limit: pageSize,
    offset: (Number(query.get("page") ?? "1") - 1) * pageSize,
    o: getText("o") as SubscriptionsApiSubscriptionListRetrieveOEnum,
    period: getText("period"),
    search: getText("search"),
    member: getText("member"),
    pickupLocation: getText("pickup_location"),
    productType: getText("product__type"),
    product: getText("product"),
    membershipType: getText(
      "membership_type",
    ) as SubscriptionsApiSubscriptionListRetrieveMembershipTypeEnum,
    showOnlyTrialPeriod: getBoolean("show_only_trial_period"),
    showOnlyPriceOverrideZero: getBoolean("show_only_price_override_zero"),
    showOnlyEndedContracts: getBoolean("show_only_ended_contracts"),
    showOnlyManualTrialPeriod: getBoolean("show_only_manual_trial_period"),
  };
}

const SubscriptionList: React.FC = () => {
  const api = useApi(SubscriptionsApi);
  const [params, updateParams] = useUrlQueryParams();
  const [config, setConfig] = useState<SubscriptionListConfig>();
  const [listPage, setListPage] = useState<SubscriptionListPage>();
  const [loading, setLoading] = useState(true);
  const [toastDatas, setToastDatas] = useState<ToastData[]>([]);
  const [reloadCount, setReloadCount] = useState(0);

  const pageIndex = Number(params.get("page") ?? "1") - 1;
  const tableContainerRef = useRef<HTMLDivElement>(null);
  const pageSize = useFittingPageSize({
    containerRef: tableContainerRef,
    pageIndex: pageIndex,
    goToPage: goToPage,
  });
  const ordering = params.get("o") ?? undefined;
  const selectedSubscriptionId = params.get("contract") ?? undefined;
  const listQuery = buildListQuery();
  const selectedMemberId = listPage?.results.find(
    (row) => row.id === selectedSubscriptionId,
  )?.memberId;

  useEffect(() => {
    api
      .subscriptionsApiSubscriptionListConfigRetrieve()
      .then(setConfig)
      .catch((error) =>
        handleRequestError(
          error,
          "Fehler beim Laden der Filter-Optionen",
          setToastDatas,
        ),
      );
  }, [api]);

  useEffect(() => {
    if (pageSize === undefined) return;

    const localController = new AbortController();

    setLoading(true);
    api
      .subscriptionsApiSubscriptionListRetrieve(
        buildListRequest(new URLSearchParams(listQuery), pageSize),
        { signal: localController.signal },
      )
      .then((page) => {
        setListPage(page);
        setLoading(false);
      })
      .catch((error) => {
        if (error.cause?.name === "AbortError") return;
        handleRequestError(
          error,
          "Fehler beim Laden der Verträge",
          setToastDatas,
        );
        setLoading(false);
      });

    return () => localController.abort();
  }, [api, listQuery, reloadCount, pageSize]);

  function buildListQuery() {
    const query = new URLSearchParams(params);
    query.delete("contract");
    return query.toString();
  }

  function buildExportUrl() {
    const exportParams = new URLSearchParams(params);
    for (const param of NON_FILTER_PARAMS) {
      exportParams.delete(param);
    }
    return `${EXPORT_URL}?${exportParams.toString()}`;
  }

  function goToPage(newPageIndex: number) {
    updateParams({
      page: newPageIndex > 0 ? String(newPageIndex + 1) : undefined,
    });
  }

  function reloadList() {
    setReloadCount((count) => count + 1);
  }

  function updateFilters(changes: UrlQueryParamChanges) {
    updateParams({ ...changes, page: undefined });
  }

  function onRowClicked(row: SubscriptionListRow) {
    updateParams({ contract: row.id });
  }

  function onRowDoubleClicked(row: SubscriptionListRow) {
    window.location.href = `/tapir/members/${row.memberId}`;
  }

  return (
    <>
      <div
        style={{
          display: "grid",
          gridTemplateColumns: "5fr 1fr",
          gap: "1em",
        }}
      >
        <Card className={"mt-3"}>
          <Card.Header
            className={
              "d-flex flex-wrap justify-content-between align-items-center gap-2"
            }
          >
            <h4 className={"mb-0"}>
              {listPage
                ? `${listPage.count} Verträge, ${listPage.quantitySum} Anteile`
                : "Verträge"}
            </h4>
            <div
              className={"d-flex flex-wrap justify-content-end gap-3 ms-auto"}
            >
              <ButtonGroup>
                <AdminSubscriptionAdditionButton
                  memberId={selectedMemberId}
                  onChanged={reloadList}
                  setToastDatas={setToastDatas}
                />
                <TapirButton
                  variant={"outline-success"}
                  icon={"download"}
                  href={buildExportUrl()}
                  tooltip={"Gefilterte Liste exportieren"}
                  tootlipPosition={"bottom"}
                />
              </ButtonGroup>
              <ButtonGroup>
                <AdminSubscriptionChangeButton
                  memberId={selectedMemberId}
                  onChanged={reloadList}
                  setToastDatas={setToastDatas}
                />
                <SubscriptionChangeDatesButton
                  subscriptionId={selectedSubscriptionId}
                  onChanged={reloadList}
                  setToastDatas={setToastDatas}
                />
                {config?.trialPeriodEnabled && (
                  <SubscriptionTrialPeriodButton
                    subscriptionId={selectedSubscriptionId}
                    onChanged={reloadList}
                    setToastDatas={setToastDatas}
                  />
                )}
                <SubscriptionChangePriceButton
                  subscriptionId={selectedSubscriptionId}
                  onChanged={reloadList}
                  setToastDatas={setToastDatas}
                />
              </ButtonGroup>
            </div>
          </Card.Header>
          <Card.Body
            ref={tableContainerRef}
            className={"p-0"}
            style={{ height: "calc(100vh - 14em)", overflowY: "scroll" }}
          >
            <SubscriptionListTable
              rows={listPage?.results ?? []}
              loading={loading}
              nbPlaceholderRows={listPage?.results.length || pageSize || 0}
              trialPeriodEnabled={config?.trialPeriodEnabled ?? false}
              ordering={ordering}
              setOrdering={(newOrdering) => updateFilters({ o: newOrdering })}
              selectedSubscriptionId={selectedSubscriptionId}
              onRowClicked={onRowClicked}
              onRowDoubleClicked={onRowDoubleClicked}
            />
          </Card.Body>
          {listPage && pageSize && listPage.count > pageSize && (
            <Card.Footer className={"d-flex justify-content-center"}>
              <BootstrapPagination
                pageSize={pageSize}
                itemCount={listPage.count}
                currentPage={pageIndex}
                goToPage={goToPage}
              />
            </Card.Footer>
          )}
        </Card>
        {config && (
          <SubscriptionListFilterCard
            config={config}
            params={params}
            updateFilters={updateFilters}
            filteredMember={listPage?.filteredMember}
          />
        )}
      </div>
      <TapirToastContainer
        toastDatas={toastDatas}
        setToastDatas={setToastDatas}
      />
    </>
  );
};

export default SubscriptionList;
