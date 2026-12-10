import { MailingList } from "../../api-client";

const MIN_LISTS_PER_GROUP = 3;

export interface MailingListGroup {
  label: string;
  prefix: string;
  lists: MailingList[];
}

export function getLocalPart(listName: string) {
  return listName.split("@")[0];
}

export function getDomain(listNames: string[]) {
  return listNames.length > 0 ? listNames[0].split("@")[1] : undefined;
}

function getPrefix(listName: string) {
  const localPart = getLocalPart(listName);
  const separatorIndex = localPart.indexOf("_");
  return separatorIndex > 0
    ? localPart.slice(0, separatorIndex + 1)
    : undefined;
}

export function groupMailingLists(lists: MailingList[]): MailingListGroup[] {
  const listsByPrefix = new Map<string, MailingList[]>();
  for (const list of lists) {
    const prefix = getPrefix(list.name);
    if (prefix === undefined) {
      continue;
    }
    listsByPrefix.set(prefix, [...(listsByPrefix.get(prefix) ?? []), list]);
  }

  const groups: MailingListGroup[] = [];
  const groupedListNames = new Set<string>();
  for (const [prefix, prefixLists] of [...listsByPrefix.entries()].sort()) {
    if (prefixLists.length < MIN_LISTS_PER_GROUP) {
      continue;
    }
    groups.push({
      label: prefix.slice(0, -1),
      prefix: prefix,
      lists: prefixLists,
    });
    prefixLists.forEach((list) => groupedListNames.add(list.name));
  }

  const otherLists = lists.filter((list) => !groupedListNames.has(list.name));
  if (otherLists.length > 0) {
    groups.push({ label: "Weitere Listen", prefix: "", lists: otherLists });
  }

  return groups;
}
