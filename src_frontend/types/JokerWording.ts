export interface JokerWording {
  singular: string;
  plural: string;
  infinitive: string;
  participle: string;
}

export const DEFAULT_JOKER_WORDING: JokerWording = {
  singular: "Joker",
  plural: "Joker",
  infinitive: "einsetzen",
  participle: "eingesetzt",
};

export function getJokerTermForCount(
  jokerWording: JokerWording,
  count: number,
): string {
  return count === 1 ? jokerWording.singular : jokerWording.plural;
}

export function capitalize(word: string): string {
  return word.charAt(0).toUpperCase() + word.slice(1);
}
