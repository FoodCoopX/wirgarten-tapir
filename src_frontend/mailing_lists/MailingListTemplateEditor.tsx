import React, { useEffect, useState } from "react";
import { Form, Spinner } from "react-bootstrap";
import { CoreApi, MailingListTemplate } from "../api-client";
import TapirButton from "../components/TapirButton.tsx";
import { useApi } from "../hooks/useApi.ts";
import { ToastData } from "../types/ToastData.ts";
import { handleRequestError } from "../utils/handleRequestError.ts";

interface MailingListTemplateEditorProps {
  // Without a list name, the editor edits the instance-wide texts.
  listName?: string;
  setToastDatas: React.Dispatch<React.SetStateAction<ToastData[]>>;
}

function getOwnText(
  template: MailingListTemplate,
  listName: string | undefined,
): string | null {
  return listName === undefined ? template.instanceText : template.listText;
}

function getFallbackText(
  template: MailingListTemplate,
  listName: string | undefined,
): string {
  if (listName === undefined) {
    return template.defaultText;
  }
  return template.instanceText ?? template.defaultText;
}

const MailingListTemplateEditor: React.FC<MailingListTemplateEditorProps> = ({
  listName,
  setToastDatas,
}) => {
  const api = useApi(CoreApi);
  const [templates, setTemplates] = useState<MailingListTemplate[]>([]);
  const [loading, setLoading] = useState(true);
  const [selectedTemplateName, setSelectedTemplateName] = useState("");
  const [text, setText] = useState("");
  const [saving, setSaving] = useState(false);
  const [resetting, setResetting] = useState(false);

  const selectedTemplate = templates.find(
    (template) => template.templateName === selectedTemplateName,
  );

  useEffect(() => {
    setLoading(true);
    api
      .coreApiMailingListTemplatesList({ listName: listName })
      .then((loadedTemplates) => {
        setTemplates(loadedTemplates);
        selectTemplate(loadedTemplates[0]);
      })
      .catch((error) =>
        handleRequestError(
          error,
          "Fehler beim Laden der Vorlagen",
          setToastDatas,
        ),
      )
      .finally(() => setLoading(false));
  }, [listName]);

  function getInitialText(template: MailingListTemplate): string {
    return (
      getOwnText(template, listName) ?? getFallbackText(template, listName)
    );
  }

  function selectTemplate(template: MailingListTemplate) {
    setSelectedTemplateName(template.templateName);
    setText(getInitialText(template));
  }

  function onTemplatesUpdated(updatedTemplates: MailingListTemplate[]) {
    setTemplates(updatedTemplates);
    const updatedTemplate = updatedTemplates.find(
      (template) => template.templateName === selectedTemplateName,
    );
    if (updatedTemplate) {
      selectTemplate(updatedTemplate);
    }
  }

  function onSave() {
    setSaving(true);
    api
      .coreApiMailingListTemplateUpdate({
        mailingListTemplateUpdateRequestRequest: {
          templateName: selectedTemplateName,
          listName: listName,
          text: text,
        },
      })
      .then(onTemplatesUpdated)
      .catch((error) =>
        handleRequestError(
          error,
          "Fehler beim Speichern der Vorlage",
          setToastDatas,
        ),
      )
      .finally(() => setSaving(false));
  }

  function onReset() {
    setResetting(true);
    api
      .coreApiMailingListTemplateDestroy({
        templateName: selectedTemplateName,
        listName: listName,
      })
      .then(onTemplatesUpdated)
      .catch((error) =>
        handleRequestError(
          error,
          "Fehler beim Zurücksetzen der Vorlage",
          setToastDatas,
        ),
      )
      .finally(() => setResetting(false));
  }

  if (loading) {
    return <Spinner />;
  }

  if (!selectedTemplate) {
    return null;
  }

  const hasOwnText = getOwnText(selectedTemplate, listName) !== null;
  const fallbackLabel =
    listName === undefined ? "Standardtext" : "Text, der für alle Listen gilt";

  return (
    <Form
      onSubmit={(event) => {
        event.preventDefault();
        onSave();
      }}
    >
      <Form.Group>
        <Form.Label>Vorlage</Form.Label>
        <Form.Select
          value={selectedTemplateName}
          disabled={saving || resetting}
          onChange={(event) => {
            const template = templates.find(
              (candidate) => candidate.templateName === event.target.value,
            );
            if (!template) {
              return;
            }
            if (
              text !== getInitialText(selectedTemplate) &&
              !window.confirm("Ungespeicherte Änderungen verwerfen?")
            ) {
              return;
            }
            selectTemplate(template);
          }}
        >
          {templates.map((template) => (
            <option key={template.templateName} value={template.templateName}>
              {template.label}
            </option>
          ))}
        </Form.Select>
      </Form.Group>
      <Form.Group className={"mt-2"}>
        <Form.Label>
          {hasOwnText
            ? "Eigener Text"
            : `Eigener Text (noch nicht gespeichert, es gilt der ${fallbackLabel})`}
        </Form.Label>
        <Form.Control
          as={"textarea"}
          rows={10}
          className={"font-monospace"}
          value={text}
          onChange={(event) => setText(event.target.value)}
        />
        <Form.Text>
          Platzhalter:{" "}
          {selectedTemplate.placeholders
            .map((placeholder) => `$${placeholder}`)
            .join(", ")}
        </Form.Text>
      </Form.Group>
      <Form.Group className={"mt-2"}>
        <Form.Label>{fallbackLabel}</Form.Label>
        <Form.Control
          as={"textarea"}
          rows={6}
          className={"font-monospace"}
          value={getFallbackText(selectedTemplate, listName)}
          disabled={true}
        />
      </Form.Group>
      <div className={"d-flex justify-content-end gap-2 mt-2"}>
        <TapirButton
          variant={"outline-secondary"}
          icon={"undo"}
          text={
            listName === undefined
              ? "Auf Standard zurücksetzen"
              : "Auf Text für alle Listen zurücksetzen"
          }
          onClick={onReset}
          loading={resetting}
          disabled={!hasOwnText}
        />
        <TapirButton
          variant={"primary"}
          icon={"save"}
          text={"Speichern"}
          type={"submit"}
          loading={saving}
        />
      </div>
    </Form>
  );
};

export default MailingListTemplateEditor;
