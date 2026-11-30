export function matchesMemberSearch(
  memberName: string,
  search: string,
): boolean {
  const tokens = search.trim().toLowerCase().split(/\s+/).filter(Boolean);
  if (tokens.length === 0) return true;
  const name = memberName.toLowerCase();
  return tokens.every((token) => name.includes(token));
}
