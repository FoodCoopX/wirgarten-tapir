import { useEffect } from "react";

declare const FormModal: { load: (url: string, title: string) => void };

export function useDjangoFormModal(onSaved: () => void) {
  useEffect(() => {
    function onMessage(event: MessageEvent) {
      if (
        event.origin === window.location.origin &&
        event.data?.type === "modal-save-successful"
      ) {
        onSaved();
      }
    }

    window.addEventListener("message", onMessage);
    return () => window.removeEventListener("message", onMessage);
  }, [onSaved]);

  return (url: string, title: string) => FormModal.load(url, title);
}
