import React, { useEffect, useState } from "react";
import { Badge, Form, ListGroup, Modal, Spinner } from "react-bootstrap";
import { MailingList, MemberMailingListDataResponse } from "../../api-client";
import TapirButton from "../../components/TapirButton.tsx";
import { ToastData } from "../../types/ToastData.ts";
import { handleRequestError } from "../../utils/handleRequestError.ts";
import {
  getDomain,
  getLocalPart,
  groupMailingLists,
  MailingListGroup,
} from "./groupMailingLists.ts";

const LONG_DESCRIPTION_LENGTH = 100;

interface MailingListsModalProps {
  show: boolean;
  onHide: (changed: boolean) => void;
  loadAllLists: () => Promise<MemberMailingListDataResponse>;
  subscribe: (listName: string) => Promise<unknown>;
  unsubscribe: (listName: string) => Promise<unknown>;
  acceptInvitation: (listName: string) => Promise<unknown>;
  rejectInvitation: (listName: string) => Promise<unknown>;
  setToastDatas: React.Dispatch<React.SetStateAction<ToastData[]>>;
}

const MailingListsModal: React.FC<MailingListsModalProps> = ({
  show,
  onHide,
  loadAllLists,
  subscribe,
  unsubscribe,
  acceptInvitation,
  rejectInvitation,
  setToastDatas,
}) => {
  const [data, setData] = useState<MemberMailingListDataResponse>();
  const [subscribedLists, setSubscribedLists] = useState<string[]>([]);
  const [invitedLists, setInvitedLists] = useState<string[]>([]);
  const [search, setSearch] = useState("");
  const [expandedGroups, setExpandedGroups] = useState<string[]>([]);
  const [listLoading, setListLoading] = useState<string>();
  const [changed, setChanged] = useState(false);

  useEffect(() => {
    if (!show) {
      return;
    }

    setData(undefined);
    setSearch("");
    setExpandedGroups([]);
    setChanged(false);
    loadAllLists()
      .then((response) => {
        setData(response);
        setSubscribedLists(response.subscribedLists);
        setInvitedLists(response.waitingForConfirmationLists);
      })
      .catch((error) =>
        handleRequestError(
          error,
          "Fehler beim Laden der Mailing-Listen",
          setToastDatas,
        ),
      );
  }, [show]);

  function runAction(
    list: MailingList,
    action: (listName: string) => Promise<unknown>,
    onSuccess: () => void,
    errorMessage: string,
  ) {
    setListLoading(list.name);
    action(list.name)
      .then(() => {
        onSuccess();
        setChanged(true);
      })
      .catch((error) => handleRequestError(error, errorMessage, setToastDatas))
      .finally(() => setListLoading(undefined));
  }

  function onToggle(list: MailingList) {
    if (subscribedLists.includes(list.name)) {
      runAction(
        list,
        unsubscribe,
        () =>
          setSubscribedLists(
            subscribedLists.filter((name) => name !== list.name),
          ),
        "Fehler bei der Abmeldung von einer Liste",
      );
      return;
    }

    runAction(
      list,
      subscribe,
      () => setSubscribedLists([...subscribedLists, list.name]),
      "Fehler bei der Anmeldung bei einer Liste",
    );
  }

  function onAcceptInvitation(list: MailingList) {
    runAction(
      list,
      acceptInvitation,
      () => {
        setInvitedLists(invitedLists.filter((name) => name !== list.name));
        setSubscribedLists([...subscribedLists, list.name]);
      },
      "Fehler bei der Bestätigung der Einladung zu einer Liste",
    );
  }

  function onRejectInvitation(list: MailingList) {
    runAction(
      list,
      rejectInvitation,
      () => setInvitedLists(invitedLists.filter((name) => name !== list.name)),
      "Fehler beim Ablehnen der Einladung zu einer Liste",
    );
  }

  function toggleGroup(group: MailingListGroup) {
    setExpandedGroups(
      expandedGroups.includes(group.label)
        ? expandedGroups.filter((label) => label !== group.label)
        : [...expandedGroups, group.label],
    );
  }

  function buildDescription(list: MailingList) {
    if (!list.description) {
      return null;
    }

    if (list.description.length <= LONG_DESCRIPTION_LENGTH) {
      return <div className={"small"}>{list.description}</div>;
    }

    return (
      <details className={"small"}>
        <summary>Beschreibung</summary>
        {list.description}
      </details>
    );
  }

  function buildModerationWarning(list: MailingList) {
    if (!list.moderated) {
      return null;
    }

    return (
      <div className={"d-flex gap-1 align-items-center small"}>
        <span className={"material-icons text-warning"}>warning</span>
        E-Mails an diese Liste werden erst nach Freigabe durch Admins
        weitergeleitet.
      </div>
    );
  }

  function buildControl(list: MailingList) {
    if (listLoading === list.name) {
      return <Spinner size={"sm"} />;
    }

    if (invitedLists.includes(list.name)) {
      return (
        <span className={"d-flex flex-wrap gap-2 align-items-center"}>
          <Badge bg={"warning"} text={"dark"}>
            Eingeladen
          </Badge>
          {!data?.belongsToFormerMember && (
            <TapirButton
              size={"sm"}
              variant={"primary"}
              text={"Annehmen"}
              onClick={() => onAcceptInvitation(list)}
            />
          )}
          <TapirButton
            size={"sm"}
            variant={"outline-primary"}
            text={"Ablehnen"}
            onClick={() => onRejectInvitation(list)}
          />
        </span>
      );
    }

    const isSubscribed = subscribedLists.includes(list.name);
    return (
      <Form.Check
        type={"switch"}
        id={`mailing-list-switch-${list.name}`}
        aria-label={isSubscribed ? "Abmelden" : "Anmelden"}
        checked={isSubscribed}
        disabled={
          !isSubscribed && (data?.belongsToFormerMember || !list.advertised)
        }
        onChange={() => onToggle(list)}
      />
    );
  }

  function buildListItem(list: MailingList, group: MailingListGroup) {
    return (
      <ListGroup.Item
        key={list.name}
        className={"d-flex justify-content-between align-items-center gap-3"}
      >
        <div className={"text-break"}>
          <div title={list.name}>
            {getLocalPart(list.name).slice(group.prefix.length)}
          </div>
          {buildDescription(list)}
          {buildModerationWarning(list)}
        </div>
        {buildControl(list)}
      </ListGroup.Item>
    );
  }

  function buildGroup(
    group: MailingListGroup,
    visibleLists: MailingList[],
    showHeader: boolean,
  ) {
    const expanded =
      !showHeader || search !== "" || expandedGroups.includes(group.label);
    const nbSubscribed = group.lists.filter((list) =>
      subscribedLists.includes(list.name),
    ).length;

    return (
      <div key={group.label}>
        {showHeader && (
          <button
            type={"button"}
            className={
              "btn btn-light w-100 d-flex align-items-center gap-2 text-start"
            }
            onClick={() => toggleGroup(group)}
            aria-expanded={expanded}
          >
            <span className={"material-icons"}>
              {expanded ? "expand_more" : "chevron_right"}
            </span>
            <span className={"fw-bold"}>{group.label}</span>
            <span className={"text-muted small"}>
              ({group.lists.length} Listen
              {nbSubscribed > 0 && ` · ${nbSubscribed} angemeldet`})
            </span>
          </button>
        )}
        {expanded && (
          <ListGroup variant={"flush"}>
            {visibleLists.map((list) => buildListItem(list, group))}
          </ListGroup>
        )}
      </div>
    );
  }

  function buildBody() {
    if (data === undefined) {
      return <Spinner />;
    }

    const groups = groupMailingLists(data.availableLists);
    const normalizedSearch = search.trim().toLowerCase();
    const visibleGroups = groups
      .map((group) => ({
        group: group,
        visibleLists: group.lists.filter((list) =>
          getLocalPart(list.name).toLowerCase().includes(normalizedSearch),
        ),
      }))
      .filter(({ visibleLists }) => visibleLists.length > 0);
    const domain = getDomain(data.availableLists.map((list) => list.name));

    return (
      <div className={"d-flex flex-column gap-2"}>
        {data.belongsToFormerMember && (
          <div className={"alert alert-warning mb-0"}>
            Diese Adresse gehört zu einem ehemaligen Mitglied. Sie kann sich von
            Listen abmelden, aber keiner Liste mehr beitreten.
          </div>
        )}
        <Form.Control
          type={"search"}
          placeholder={"Liste suchen …"}
          value={search}
          onChange={(event) => setSearch(event.target.value)}
        />
        {domain && (
          <div className={"text-muted small"}>
            Alle Adressen enden auf @{domain}
          </div>
        )}
        {visibleGroups.length === 0 && <div>Keine Liste gefunden.</div>}
        {visibleGroups.map(({ group, visibleLists }) =>
          buildGroup(group, visibleLists, groups.length > 1),
        )}
      </div>
    );
  }

  return (
    <Modal show={show} onHide={() => onHide(changed)} centered scrollable>
      <Modal.Header closeButton>
        <h5 className={"mb-0"}>Listen verwalten</h5>
      </Modal.Header>
      <Modal.Body>{buildBody()}</Modal.Body>
    </Modal>
  );
};

export default MailingListsModal;
