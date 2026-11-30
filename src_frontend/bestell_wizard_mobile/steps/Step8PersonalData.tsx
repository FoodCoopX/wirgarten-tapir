import React, { useEffect, useState } from "react";
import { BestellWizardApi } from "../../api-client";
import { BestellWizardSettings } from "../../bestell_wizard/types/BestellWizardSettings.ts";
import { PersonalData } from "../../bestell_wizard/types/PersonalData.ts";
import {
  emailsMatch,
  shouldShowEmailMismatchWarning,
} from "../../bestell_wizard/utils/emailsMatch.ts";
import { isEmailValid } from "../../bestell_wizard/utils/isEmailValid.ts";
import { isPhoneNumberValid } from "../../bestell_wizard/utils/isPhoneNumberValid.ts";
import TapirHelpButton from "../../components/TapirHelpButton.tsx";
import { useApi } from "../../hooks/useApi.ts";
import { ToastData } from "../../types/ToastData.ts";
import { handleRequestError } from "../../utils/handleRequestError.ts";
import NextStepButton from "../components/NextStepButton.tsx";
import PersonalDataFormControl from "../components/PersonalDataFormControl.tsx";
import TapirCheckbox from "../components/TapirCheckbox.tsx";
import { isPersonalDataValidShort } from "../utils/isPersonalDataValidShort.ts";
import "./Step8PersonalData.css";

interface Step8PersonalDataProps {
  readonly memberAreaUrl: string;
  settings: BestellWizardSettings;
  goToNextStep: () => void;
  personalData: PersonalData;
  setPersonalData: (personalData: PersonalData) => void;
  stepActive: boolean;
  emailAddressAlreadyInUse: boolean;
  setEmailAddressAlreadyInUse: (emailAddressAlreadyInUse: boolean) => void;
  emailAddressAlreadyInUseLoading: boolean;
  setEmailAddressAlreadyInUseLoading: (
    emailAddressAlreadyInUseLoading: boolean,
  ) => void;
  setToastDatas: React.Dispatch<React.SetStateAction<ToastData[]>>;
  changesDisabled: boolean;
}

const FIELDS: (keyof PersonalData)[] = [
  "firstName",
  "lastName",
  "email",
  "emailConfirm",
  "street",
  "street2",
  "postcode",
  "city",
  "phoneNumber",
];

const PSEUDONYM_MAX_LENGTH = 150;

const PSEUDONYM_HELP_TEXT =
  "Wenn du ein Pseudonym angibst, steht es auf der Abholliste für die Brote " +
  "an deiner Verteilstation anstelle deines Namens. Überall sonst wird " +
  "weiterhin dein echter Name verwendet. Du kannst das Pseudonym auch später " +
  "im Mitgliederbereich eintragen, ändern oder entfernen.";

function getType(key: keyof PersonalData) {
  switch (key) {
    case "phoneNumber":
      return "tel";
    case "email":
    case "emailConfirm":
      return "email";
    default:
      return "text";
  }
}

const Step8PersonalData: React.FC<Step8PersonalDataProps> = ({
  memberAreaUrl,
  settings,
  goToNextStep,
  personalData,
  setPersonalData,
  stepActive,
  emailAddressAlreadyInUse,
  setEmailAddressAlreadyInUse,
  emailAddressAlreadyInUseLoading,
  setEmailAddressAlreadyInUseLoading,
  setToastDatas,
  changesDisabled,
}) => {
  const [isOver18, setIsOver18] = useState(false);
  const [showValidation, setShowValidation] = useState(false);
  const bestellWizardApi = useApi(BestellWizardApi);

  useEffect(() => {
    if (!stepActive) {
      setTimeout(() => setShowValidation(false), 200);
    }
  }, [stepActive]);

  useEffect(() => {
    setIsOver18(changesDisabled);
  }, [changesDisabled]);

  useEffect(() => {
    setEmailAddressAlreadyInUse(false);
    if (changesDisabled || !isEmailValid(personalData.email)) {
      setEmailAddressAlreadyInUseLoading(false);
      return;
    }

    setEmailAddressAlreadyInUseLoading(true);
    const controller = new AbortController();

    void bestellWizardApi
      .bestellWizardApiIsEmailAddressValidRetrieve(
        { email: personalData.email },
        { signal: controller.signal },
      )
      .then((valid) => {
        if (!controller.signal.aborted) setEmailAddressAlreadyInUse(!valid);
      })
      .catch((error) => {
        if (controller.signal.aborted) return;
        handleRequestError(
          error,
          "Fehler beim Prüfen der Mail-Gültigkeit",
          setToastDatas,
        );
      })
      .finally(() => {
        if (!controller.signal.aborted)
          setEmailAddressAlreadyInUseLoading(false);
      });

    return () => controller.abort();
  }, [
    bestellWizardApi,
    changesDisabled,
    personalData.email,
    setEmailAddressAlreadyInUse,
    setEmailAddressAlreadyInUseLoading,
    setToastDatas,
  ]);

  function validate() {
    setShowValidation(true);

    if (
      isPersonalDataValidShort(
        personalData,
        emailAddressAlreadyInUse,
        settings.phoneNumberRequired,
      ) &&
      !emailAddressAlreadyInUseLoading &&
      isOver18
    ) {
      goToNextStep();
    }
  }

  function getPlaceholder(key: keyof PersonalData) {
    switch (key) {
      case "firstName":
        return "Vorname";
      case "lastName":
        return "Nachname";
      case "street":
        return "Straße & Hausnummer";
      case "street2":
        return "Adresszusatz (optional)";
      case "postcode":
        return "Postleitzahl";
      case "city":
        return "Stadt";
      case "email":
        return emailAddressAlreadyInUseLoading
          ? "Wird geprüft..."
          : "E-Mail-Adresse";
      case "emailConfirm":
        return "E-Mail-Adresse wiederholen";
      case "phoneNumber":
        return settings.phoneNumberRequired
          ? "Telefon-Nr"
          : "Telefon-Nr (optional)";
      case "pseudonym":
        return "Pseudonym (optional)";
      default:
        return key;
    }
  }

  function isValid(key: keyof PersonalData) {
    switch (key) {
      case "phoneNumber":
        if (personalData.phoneNumber.length === 0) {
          return !settings.phoneNumberRequired;
        }
        return isPhoneNumberValid(personalData.phoneNumber);
      case "email":
        return (
          isEmailValid(personalData.email) &&
          !emailAddressAlreadyInUse &&
          !emailAddressAlreadyInUseLoading
        );
      case "emailConfirm":
        return (
          personalData.emailConfirm.trim().length > 0 &&
          emailsMatch(personalData.email, personalData.emailConfirm)
        );
      case "street2":
      case "pseudonym":
        return true;
      default:
        return personalData[key].length > 0;
    }
  }

  function getExtraText(key: keyof PersonalData) {
    switch (key) {
      case "email":
        return stepActive &&
          emailAddressAlreadyInUse &&
          !emailAddressAlreadyInUseLoading ? (
          <>
            Diese E-Mail-Adresse ist schon vergeben. Falls du bereits ein Konto
            hast, kannst du dich im Mitgliederbereich anmelden.{" "}
            <a href={memberAreaUrl}>Zum Mitgliederbereich</a>
          </>
        ) : null;
      case "emailConfirm":
        return shouldShowEmailMismatchWarning(
          personalData.email,
          personalData.emailConfirm,
        )
          ? "Die E-Mail-Adressen stimmen nicht überein"
          : "";
      case "phoneNumber":
        return showValidation &&
          settings.phoneNumberRequired &&
          personalData.phoneNumber.length === 0
          ? "Bitte gib eine Telefonnummer an."
          : "";
      case "pseudonym":
        return (personalData.pseudonym ?? "").length >= PSEUDONYM_MAX_LENGTH
          ? `Maximal ${PSEUDONYM_MAX_LENGTH} Zeichen.`
          : "";
      default:
        return "";
    }
  }

  return (
    <div className={"d-flex flex-column gap-2 align-items-center"}>
      {settings.strings.step8Text && (
        <div
          className={"text-center"}
          dangerouslySetInnerHTML={{
            __html: settings.strings.step8Text.replace(
              "{vorname}",
              personalData.firstName,
            ),
          }}
        />
      )}
      <div
        id={"personal_data_flex"}
        className={"d-flex gap-2 flex-wrap align-items-start"}
        style={{ maxWidth: "540px" }}
      >
        {FIELDS.map((field) => (
          <PersonalDataFormControl
            personalData={personalData}
            setPersonalData={setPersonalData}
            key={field}
            field={field}
            placeholder={getPlaceholder(field)}
            type={getType(field)}
            showValidation={showValidation}
            isValid={isValid(field)}
            extraText={getExtraText(field)}
            style={{ width: "264px" }}
            disabled={changesDisabled}
          />
        ))}
        {settings.pseudonymEnabled && (
          <div
            className={"d-flex flex-row gap-2 align-items-start"}
            style={{ width: "264px" }}
          >
            <PersonalDataFormControl
              personalData={personalData}
              setPersonalData={setPersonalData}
              field={"pseudonym"}
              placeholder={getPlaceholder("pseudonym")}
              type={getType("pseudonym")}
              showValidation={showValidation}
              isValid={isValid("pseudonym")}
              extraText={getExtraText("pseudonym")}
              style={{ flexGrow: 1 }}
              disabled={changesDisabled}
              maxLength={PSEUDONYM_MAX_LENGTH}
            />
            <div
              className={"d-flex align-items-center"}
              style={{ height: "calc(3.5rem + 2px)" }}
            >
              <TapirHelpButton
                title={"Wofür ist das Pseudonym?"}
                text={PSEUDONYM_HELP_TEXT}
                width={"300px"}
              />
            </div>
          </div>
        )}
      </div>
      <TapirCheckbox
        onChange={setIsOver18}
        checked={isOver18}
        label={"Ich bin über 18 Jahre alt"}
        controlId={"over18"}
        showError={showValidation && !isOver18}
        disabled={changesDisabled}
      />
      <NextStepButton onClick={validate} stepActive={stepActive} />
    </div>
  );
};

export default Step8PersonalData;
