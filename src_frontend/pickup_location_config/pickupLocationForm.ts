import {
  DayOfWeekEnum,
  PickupLocation,
  PickupLocationSaveRequestRequest,
} from "../api-client";
import { fromApiDate } from "../utils/apiDate.ts";

export const WEEKDAYS = [
  "Montag",
  "Dienstag",
  "Mittwoch",
  "Donnerstag",
  "Freitag",
  "Samstag",
  "Sonntag",
];

export interface FormState {
  name: string;
  latitude: string;
  longitude: string;
  street: string;
  street2: string;
  postcode: string;
  city: string;
  locationRouteId: string;
  accessCode: string;
  messengerGroupLink: string;
  contactName: string;
  photoLink: string;
  showDetailsInBasketTotalsExport: boolean;
  isHomeDelivery: boolean;
  hiddenInBestellWizard: boolean;
  info: string;
  routeInfo: string;
  startDate: string;
  endDate: string;
}

export interface OpeningTimeRow {
  dayOfWeek: DayOfWeekEnum;
  openTime: string;
  closeTime: string;
}

export const API_KEYS: Record<keyof FormState, string> = {
  name: "name",
  latitude: "latitude",
  longitude: "longitude",
  street: "street",
  street2: "street_2",
  postcode: "postcode",
  city: "city",
  locationRouteId: "location_route_id",
  accessCode: "access_code",
  messengerGroupLink: "messenger_group_link",
  contactName: "contact_name",
  photoLink: "photo_link",
  showDetailsInBasketTotalsExport: "show_details_in_basket_totals_export",
  isHomeDelivery: "is_home_delivery",
  hiddenInBestellWizard: "hidden_in_bestell_wizard",
  info: "info",
  routeInfo: "route_info",
  startDate: "start_date",
  endDate: "end_date",
};
export const OPENING_TIMES_API_KEY = "opening_times";

export const EMPTY_FORM: FormState = {
  name: "",
  latitude: "",
  longitude: "",
  street: "",
  street2: "",
  postcode: "",
  city: "",
  locationRouteId: "",
  accessCode: "",
  messengerGroupLink: "",
  contactName: "",
  photoLink: "",
  showDetailsInBasketTotalsExport: false,
  isHomeDelivery: false,
  hiddenInBestellWizard: false,
  info: "",
  routeInfo: "",
  startDate: "",
  endDate: "",
};

function dateToInputValue(date: string | null | undefined) {
  return date ?? "";
}

export function buildFormState(pickupLocation: PickupLocation): FormState {
  return {
    name: pickupLocation.name,
    latitude: pickupLocation.latitude ?? "",
    longitude: pickupLocation.longitude ?? "",
    street: pickupLocation.street,
    street2: pickupLocation.street2 ?? "",
    postcode: pickupLocation.postcode,
    city: pickupLocation.city,
    locationRouteId: pickupLocation.locationRoute ?? "",
    accessCode: pickupLocation.accessCode ?? "",
    messengerGroupLink: pickupLocation.messengerGroupLink ?? "",
    contactName: pickupLocation.contactName ?? "",
    photoLink: pickupLocation.photoLink ?? "",
    showDetailsInBasketTotalsExport:
      pickupLocation.showDetailsInBasketTotalsExport ?? false,
    isHomeDelivery: pickupLocation.isHomeDelivery ?? false,
    hiddenInBestellWizard: pickupLocation.hiddenInBestellWizard ?? false,
    info: pickupLocation.info ?? "",
    routeInfo: pickupLocation.routeInfo ?? "",
    startDate: dateToInputValue(pickupLocation.startDate),
    endDate: dateToInputValue(pickupLocation.endDate),
  };
}

export function buildRequest(
  form: FormState,
  openingTimes: OpeningTimeRow[],
): PickupLocationSaveRequestRequest {
  return {
    ...form,
    latitude: form.isHomeDelivery ? null : form.latitude || null,
    longitude: form.isHomeDelivery ? null : form.longitude || null,
    accessCode: form.isHomeDelivery ? "" : form.accessCode,
    messengerGroupLink: form.isHomeDelivery ? "" : form.messengerGroupLink,
    locationRouteId: form.locationRouteId || null,
    startDate: form.startDate || null,
    endDate: form.endDate || null,
    openingTimes: sortOpeningTimes(openingTimes),
  };
}

export function sortOpeningTimes(openingTimes: OpeningTimeRow[]) {
  return [...openingTimes].sort(
    (a, b) =>
      a.dayOfWeek - b.dayOfWeek ||
      a.openTime.localeCompare(b.openTime) ||
      a.closeTime.localeCompare(b.closeTime),
  );
}

// Same choice as JasminSynchronisationService.synchronise_delivery_station_days
export function getPickingOpeningTime(
  openingTimes: OpeningTimeRow[],
): OpeningTimeRow | undefined {
  return sortOpeningTimes(openingTimes)[0];
}

export function getWeekdayIndex(date: string) {
  return (fromApiDate(date).getDay() + 6) % 7;
}

export function getDateErrors(form: FormState): Record<string, string> {
  const errors: Record<string, string> = {};
  if (form.startDate && getWeekdayIndex(form.startDate) !== 0) {
    errors["start_date"] =
      `${WEEKDAYS[getWeekdayIndex(form.startDate)]} gewählt: Verteilstationen können nur an einem Montag geöffnet werden.`;
  }
  if (form.endDate && getWeekdayIndex(form.endDate) !== 6) {
    errors["end_date"] =
      `${WEEKDAYS[getWeekdayIndex(form.endDate)]} gewählt: Verteilstationen können nur an einem Sonntag geschlossen werden.`;
  } else if (form.startDate && form.endDate && form.endDate < form.startDate) {
    errors["end_date"] = "Ende darf nicht vor Beginn liegen.";
  }
  return errors;
}
