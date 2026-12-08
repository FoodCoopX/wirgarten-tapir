export interface JokerTerms {
  singular: string;
  plural: string;
}

export const DEFAULT_JOKER_TERMS: JokerTerms = {
  singular: "Joker",
  plural: "Joker",
};

export function getJokerTermForCount(
  jokerTerms: JokerTerms,
  count: number,
): string {
  return count === 1 ? jokerTerms.singular : jokerTerms.plural;
}
