import type {
  BreadContent,
  BreadLabel,
  BreadList,
} from "../../api-client/models";

export type LabelsById = Record<string, BreadLabel>;
export type ContentsByBreadId = Record<string, BreadContent[]>;

export const indexLabelsById = (labels: BreadLabel[]): LabelsById =>
  Object.fromEntries(labels.map((label) => [label.id!, label]));

export const getBreadLabels = (
  bread: BreadList,
  labelsById: LabelsById,
): BreadLabel[] =>
  (bread.labels ?? []).map((labelId) => labelsById[labelId]).filter(Boolean);

// The main ingredients first.
export const indexContentsByBreadId = (
  breads: BreadList[],
): ContentsByBreadId =>
  Object.fromEntries(
    breads.map((bread) => [
      bread.id!,
      [...(bread.contents ?? [])].sort(
        (a, b) => Number(b.amount) - Number(a.amount),
      ),
    ]),
  );
