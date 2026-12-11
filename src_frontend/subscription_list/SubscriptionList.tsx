import React, { useEffect, useState } from "react";
import { Card } from "react-bootstrap";
import {
  SubscriptionListConfig,
  SubscriptionListPage,
  SubscriptionListRow,
  SubscriptionsApi,
  SubscriptionsApiSubscriptionListRetrieveOEnum,
} from "../api-client";
import TapirButton from "../components/TapirButton.tsx";
import TapirToastContainer from "../components/TapirToastContainer.tsx";
import BootstrapPagination from "../components/pagination/BootstrapPagination.tsx";
import { useApi } from "../hooks/useApi.ts";
import { useUrlQueryParams } from "../hooks/useUrlQueryParams.ts";
import { ToastData } from "../types/ToastData.ts";
import { handleRequestError } from "../utils/handleRequestError.ts";
import SubscriptionListTable from "./SubscriptionListTable.tsx";

const PAGE_SIZE = 20;
const EXPORT_URL = "/tapir/contracts/exportoverview";
const NON_FILTER_PARAMS = ["page", "contract"];

const SubscriptionList: React.FC = () => {
  const api = useApi(SubscriptionsApi);
  const [params, updateParams] = useUrlQueryParams();
  const [config, setConfig] = useState<SubscriptionListConfig>();
  const [listPage, setListPage] = useState<SubscriptionListPage>();
  const [loading, setLoading] = useState(true);
  const [toastDatas, setToastDatas] = useState<ToastData[]>([]);

  const pageIndex = Number(params.get("page") ?? "1") - 1;
  const ordering = params.get("o") ?? undefined;
  const period = params.get("period") ?? undefined;
  const member = params.get("member") ?? undefined;
  const selectedSubscriptionId = params.get("contract") ?? undefined;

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
    const localController = new AbortController();

    setLoading(true);
    api
      .subscriptionsApiSubscriptionListRetrieve(
        {
          limit: PAGE_SIZE,
          offset: pageIndex * PAGE_SIZE,
          o: ordering as SubscriptionsApiSubscriptionListRetrieveOEnum,
          period: period,
          member: member,
        },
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
  }, [api, pageIndex, ordering, period, member]);

  function buildExportUrl() {
    const exportParams = new URLSearchParams(params);
    for (const param of NON_FILTER_PARAMS) {
      exportParams.delete(param);
    }
    return `${EXPORT_URL}?${exportParams.toString()}`;
  }

  function onRowClicked(row: SubscriptionListRow) {
    if (row.id === selectedSubscriptionId) {
      window.location.href = `/tapir/members/${row.memberId}`;
      return;
    }
    updateParams({ contract: row.id });
  }

  return (
    <>
      <Card className={"mt-3"}>
        <Card.Header
          className={"d-flex justify-content-between align-items-center"}
        >
          <h4 className={"mb-0"}>
            {listPage
              ? `${listPage.count} Verträge, ${listPage.quantitySum} Anteile`
              : "Verträge"}
          </h4>
          <TapirButton
            variant={"outline-secondary"}
            icon={"download"}
            href={buildExportUrl()}
            tooltip={"Gefilterte Liste exportieren"}
          />
        </Card.Header>
        <Card.Body
          className={"p-0"}
          style={{ height: "calc(100vh - 14em)", overflowY: "scroll" }}
        >
          <SubscriptionListTable
            rows={listPage?.results ?? []}
            loading={loading}
            nbPlaceholderRows={listPage?.results.length || PAGE_SIZE}
            trialPeriodEnabled={config?.trialPeriodEnabled ?? false}
            ordering={ordering}
            setOrdering={(newOrdering) =>
              updateParams({ o: newOrdering, page: undefined })
            }
            selectedSubscriptionId={selectedSubscriptionId}
            onRowClicked={onRowClicked}
          />
        </Card.Body>
        {listPage && listPage.count > PAGE_SIZE && (
          <Card.Footer className={"d-flex justify-content-center"}>
            <BootstrapPagination
              pageSize={PAGE_SIZE}
              itemCount={listPage.count}
              currentPage={pageIndex}
              goToPage={(newPageIndex) =>
                updateParams({ page: String(newPageIndex + 1) })
              }
            />
          </Card.Footer>
        )}
      </Card>
      <TapirToastContainer
        toastDatas={toastDatas}
        setToastDatas={setToastDatas}
      />
    </>
  );
};

export default SubscriptionList;
