import React, { useEffect, useRef, useState } from "react";
import { ButtonGroup, Card } from "react-bootstrap";
import {
  CoreApi,
  CoreApiMemberListRetrieveContractStatusEnum,
  CoreApiMemberListRetrieveDepositStatusEnum,
  CoreApiMemberListRetrieveOEnum,
  CoreApiMemberListRetrieveRequest,
  MemberListConfig,
  MemberListPage,
  MemberListRow,
} from "../api-client";
import TapirButton from "../components/TapirButton.tsx";
import TapirToastContainer from "../components/TapirToastContainer.tsx";
import BootstrapPagination from "../components/pagination/BootstrapPagination.tsx";
import { useApi } from "../hooks/useApi.ts";
import { useDjangoFormModal } from "../hooks/useDjangoFormModal.ts";
import { useFittingPageSize } from "../hooks/useFittingPageSize.ts";
import {
  UrlQueryParamChanges,
  useUrlQueryParams,
} from "../hooks/useUrlQueryParams.ts";
import { ToastData } from "../types/ToastData.ts";
import { handleRequestError } from "../utils/handleRequestError.ts";
import AssociationMembershipCancelButton from "./AssociationMembershipCancelButton.tsx";
import AssociationMembershipUpdateButton from "./AssociationMembershipUpdateButton.tsx";
import DeliveriesButton from "./DeliveriesButton.tsx";
import MemberDeleteButton from "./MemberDeleteButton.tsx";
import MemberListFilterCard from "./MemberListFilterCard.tsx";
import MemberListTable from "./MemberListTable.tsx";
import PaymentsButton from "./PaymentsButton.tsx";
import ResendVerificationEmailButton from "./ResendVerificationEmailButton.tsx";
import SendVerificationEmailsButton from "./SendVerificationEmailsButton.tsx";
import SubscriptionCancellationButton from "./SubscriptionCancellationButton.tsx";

const EXPORT_URL = "/tapir/members/exportoverview";
const MEMBER_REGISTER_EXPORT_URL = "/tapir/members/exportcoopmemberlist";
const NON_FILTER_PARAMS = ["page", "member"];

function buildListRequest(
  query: URLSearchParams,
  pageSize: number,
): CoreApiMemberListRetrieveRequest {
  const getText = (name: string) => query.get(name) ?? undefined;
  const emailVerified = query.get("email_verified");

  return {
    limit: pageSize,
    offset: (Number(query.get("page") ?? "1") - 1) * pageSize,
    o: getText("o") as CoreApiMemberListRetrieveOEnum,
    search: getText("search"),
    pickupLocation: getText("pickup_location"),
    contractStatus: getText(
      "contract_status",
    ) as CoreApiMemberListRetrieveContractStatusEnum,
    emailVerified: emailVerified ? emailVerified === "true" : undefined,
    membershipType: getText("membership_type"),
    depositStatus: getText(
      "deposit_status",
    ) as CoreApiMemberListRetrieveDepositStatusEnum,
  };
}

const MemberList: React.FC = () => {
  const api = useApi(CoreApi);
  const [params, updateParams] = useUrlQueryParams();
  const [config, setConfig] = useState<MemberListConfig>();
  const [listPage, setListPage] = useState<MemberListPage>();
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
  const selectedMemberId = params.get("member") ?? undefined;
  const listQuery = buildListQuery();
  const openDjangoFormModal = useDjangoFormModal(reloadList);

  useEffect(() => {
    api
      .coreApiMemberListConfigRetrieve()
      .then(setConfig)
      .catch((error) =>
        handleRequestError(
          error,
          "Fehler beim Laden der Einstellungen",
          setToastDatas,
        ),
      );
  }, [api]);

  useEffect(() => {
    if (pageSize === undefined) return;

    const localController = new AbortController();

    setLoading(true);
    api
      .coreApiMemberListRetrieve(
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
          "Fehler beim Laden der Mitglieder",
          setToastDatas,
        );
        setLoading(false);
      });

    return () => localController.abort();
  }, [api, listQuery, reloadCount, pageSize]);

  function buildListQuery() {
    const query = new URLSearchParams(params);
    query.delete("member");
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

  function buildMemberPageUrl(memberId: string) {
    return `/tapir/members/${memberId}`;
  }

  function onRowClicked(row: MemberListRow) {
    updateParams({ member: row.id });
  }

  function onRowDoubleClicked(row: MemberListRow) {
    window.location.href = buildMemberPageUrl(row.id);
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
              {listPage ? `${listPage.count} Mitglieder` : "Mitglieder"}
            </h4>
            <div
              className={"d-flex flex-wrap justify-content-end gap-3 ms-auto"}
            >
              <ButtonGroup>
                <TapirButton
                  variant={"outline-success"}
                  icon={"person_add"}
                  onClick={() =>
                    openDjangoFormModal(
                      "/tapir/members/create",
                      "Neues Mitglied anlegen",
                    )
                  }
                  tooltip={"Mitglied anlegen"}
                  tootlipPosition={"bottom"}
                />
                <TapirButton
                  variant={"outline-success"}
                  icon={"download"}
                  href={buildExportUrl()}
                  tooltip={"Gefilterte Liste exportieren"}
                  tootlipPosition={"bottom"}
                />
                {(config?.isCooperative || config?.isAssociation) && (
                  <TapirButton
                    variant={"outline-success"}
                    icon={"receipt_long"}
                    href={MEMBER_REGISTER_EXPORT_URL}
                    tooltip={
                      config.isCooperative
                        ? "Mitgliederliste nach GenG exportieren"
                        : "Mitgliederliste exportieren"
                    }
                    tootlipPosition={"bottom"}
                  />
                )}
              </ButtonGroup>
              <ButtonGroup>
                <TapirButton
                  variant={"outline-secondary"}
                  icon={"info"}
                  href={
                    selectedMemberId && buildMemberPageUrl(selectedMemberId)
                  }
                  disabled={!selectedMemberId}
                  tooltip={"Mitgliederbereich anzeigen"}
                  tootlipPosition={"bottom"}
                />
                <TapirButton
                  variant={"outline-secondary"}
                  icon={"history_edu"}
                  href={
                    selectedMemberId &&
                    `/tapir/contracts?member=${selectedMemberId}`
                  }
                  disabled={!selectedMemberId}
                  tooltip={"Verträge anzeigen"}
                  tootlipPosition={"bottom"}
                />
                {config && (
                  <PaymentsButton
                    memberId={selectedMemberId}
                    deliveryChargeEnabled={config.deliveryChargeEnabled}
                    setToastDatas={setToastDatas}
                  />
                )}
                <DeliveriesButton memberId={selectedMemberId} />
              </ButtonGroup>
              <ButtonGroup>
                {config?.isCooperative && (
                  <>
                    <TapirButton
                      variant={"outline-primary"}
                      icon={"move_down"}
                      onClick={() =>
                        openDjangoFormModal(
                          `/tapir/members/${selectedMemberId}/coopsharestransfer`,
                          "Genossenschaftsanteile übertragen",
                        )
                      }
                      disabled={!selectedMemberId}
                      tooltip={"Genossenschaftsanteile übertragen"}
                      tootlipPosition={"bottom"}
                    />
                    <TapirButton
                      variant={"outline-primary"}
                      icon={"free_cancellation"}
                      onClick={() =>
                        openDjangoFormModal(
                          `/tapir/members/${selectedMemberId}/coopsharescancel`,
                          "Genossenschaftsanteile kündigen",
                        )
                      }
                      disabled={!selectedMemberId}
                      tooltip={"Genossenschaftsanteile kündigen"}
                      tootlipPosition={"bottom"}
                    />
                  </>
                )}
                {config?.isAssociation && (
                  <>
                    <AssociationMembershipCancelButton
                      memberId={selectedMemberId}
                      onChanged={reloadList}
                      setToastDatas={setToastDatas}
                    />
                    <AssociationMembershipUpdateButton
                      memberId={selectedMemberId}
                      onChanged={reloadList}
                      setToastDatas={setToastDatas}
                    />
                  </>
                )}
                <ResendVerificationEmailButton
                  memberId={selectedMemberId}
                  setToastDatas={setToastDatas}
                />
                <SendVerificationEmailsButton setToastDatas={setToastDatas} />
              </ButtonGroup>
              <ButtonGroup>
                <SubscriptionCancellationButton
                  memberId={selectedMemberId}
                  setToastDatas={setToastDatas}
                />
                <MemberDeleteButton
                  memberId={selectedMemberId}
                  onDeleted={() => {
                    updateParams({ member: undefined });
                    reloadList();
                  }}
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
            <MemberListTable
              rows={listPage?.results ?? []}
              loading={loading}
              nbPlaceholderRows={listPage?.results.length || pageSize || 0}
              showCoopShares={config?.isCooperative ?? false}
              showDeposits={config?.showDeposits ?? false}
              ordering={ordering}
              setOrdering={(newOrdering) => updateFilters({ o: newOrdering })}
              selectedMemberId={selectedMemberId}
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
          <MemberListFilterCard
            config={config}
            params={params}
            updateFilters={updateFilters}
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

export default MemberList;
